import csv
import logging
import re
import time
from itertools import count
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from tqdm import tqdm


SCRIPT_DIR = Path(__file__).resolve().parent
DATA_DIR = SCRIPT_DIR.parent.parent / 'data'
CARS_DATA_FILE = DATA_DIR / 'bonbanh_new.csv'
BASE_URL = 'https://bonbanh.com/'
LISTING_URL = urljoin(BASE_URL, 'oto')
MAX_LISTINGS = 7000
REQUEST_TIMEOUT = 30
LOG = logging.getLogger(__name__)
CSV_FIELDS = (
    'url', 'brand', 'model', 'trim', 'date', 'price', 'location', 'year',
    'status', 'odo', 'origin', 'style', 'transmission', 'engine', 'volume',
    'exterior_color', 'interior_color', 'seats', 'doors', 'drive',
)


def fetch_html(session, url):
    response = session.get(url, timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    return BeautifulSoup(response.content, 'html.parser')


class BonBanhScraper:
    def __init__(self, url, session):
        self.url = url
        self.soup = fetch_html(session, url)

    # ── Helpers ──────────────────────────────────────────────

    def _car_name_normalizer(self, brand, model, name):
        name = name.lower().replace(brand.lower(), '').replace(model.lower(), '')
        return " ".join(name.split()[1:-1]) or None

    def _get_date(self, date_str):
        date = re.search(r'\d{1,2}/\d{1,2}/\d{4}', date_str)
        return date.group() if date else date_str

    def _extract_price(self, car_title):
        price_part = car_title.split('-')[-1].strip()
        normalized = price_part.lower().strip().split()
        price_pairs = [(int(normalized[i - 1]), normalized[i]) for i in range(1, len(normalized), 2)]

        total = 0
        for value, unit in price_pairs:
            if unit == 'triệu':
                total += value * 1_000_000
            elif unit in ('tỷ', 'tỉ'):
                total += value * 1_000_000_000
            else:
                return None
        return total

    def _extract_origin(self, text):
        t = text.lower()
        if 'nhập khẩu' in t:
            return 'imported'
        elif 'trong nước' in t:
            return 'domestic'
        return text

    def _extract_status(self, text):
        t = text.lower()
        if 'xe đã dùng' in t:
            return 'used'
        elif 'mới' in t:
            return 'new'
        return text

    def _extract_transmission(self, text):
        t = text.lower()
        if 'số tự động' in t:
            return 'automatic'
        elif 'số sàn' in t:
            return 'manual'
        return text

    def _extract_fuel(self, fuel_str):
        fuel, _, volume_text = fuel_str.lower().strip().partition(' ')
        fuel_map = {'xăng': 'gasoline', 'dầu': 'diesel', 'điện': 'electric', 'hybrid': 'hybrid'}
        volume = re.search(r'\d+(?:[.,]\d+)?', volume_text)
        return fuel_map.get(fuel, fuel or None), float(volume[0].replace(',', '.')) if volume else None

    def _extract_color(self, color):
        if not color:
            return 'other'
        color_map = {
            'đen': 'black', 'trắng': 'white', 'kem': 'cream', 'đỏ': 'red',
            'xanh': 'blue', 'vàng': 'yellow', 'cam': 'orange', 'hồng': 'pink',
            'tím': 'purple', 'nâu': 'brown', 'xám': 'gray', 'ghi': 'silver_gray',
            'bạc': 'silver', 'cát': 'beige', 'đồng': 'copper', 'nhiều màu': 'multicolor'
        }
        return color_map.get(color.strip().lower(), 'other')

    def _extract_integer(self, text):
        match = re.search(r'\d+', text)
        return int(match.group()) if match else None

    def _extract_odo(self, text):
        match = re.search(r'[\d,.]+', text)
        if match:
            return int(match.group().replace(',', '').replace('.', ''))
        return None

    def _extract_drive(self, text):
        return text.lower().strip().split()[0]

    def _extract_location(self):
        contact_container = self.soup.select('div.contact-txt')
        if contact_container:
            for text_line in contact_container[0].stripped_strings:
                if 'Địa chỉ' in text_line:
                    return text_line.replace('Địa chỉ:','').strip()
        return 'Unknown'

    # ── Extractors ───────────────────────────────────────────

    def _extract_header_info(self):
        model_tags = self.soup.select('div.breadcrum span [itemprop="name"]')
        name_tags = self.soup.select('div.breadcrum span b')
        date_tags = self.soup.select('div.notes')
        title_tags = self.soup.select('div.title h1')

        brand = model_tags[2].text.strip()
        model = model_tags[3].text.strip()
        name = self._car_name_normalizer(brand, model, name_tags[0].text.strip())
        price = self._extract_price(title_tags[0].text.strip())
        date = self._get_date(date_tags[0].text.strip())

        return name, brand.lower(), model.lower(), date, price

    def _extract_detail_info(self):
        info = [tag.get_text(strip=True) for tag in self.soup.select('div#car_detail div.txt_input span')]
        seats, doors = self.soup.select('div#mail_parent div.inputbox span')[:2]
        year, status_text = info[:2]
        status = self._extract_status(status_text)
        used = status == 'used'
        origin, style, transmission, engine, exterior, interior, drive = info[3 if used else 2:][:7]
        fuel, volume = self._extract_fuel(engine)
        return {
            'year': int(year),
            'status': status,
            'odo': self._extract_odo(info[2]) if used else None,
            'origin': self._extract_origin(origin),
            'style': style.lower(),
            'transmission': self._extract_transmission(transmission),
            'engine': fuel,
            'volume': volume,
            'exterior_color': self._extract_color(exterior),
            'interior_color': self._extract_color(interior),
            'seats': self._extract_integer(seats.get_text(strip=True)),
            'doors': self._extract_integer(doors.get_text(strip=True)),
            'drive': self._extract_drive(drive),
        }

    def extract(self):
        trim, brand, model, date, price = self._extract_header_info()
        detail_info = self._extract_detail_info()
        location = self._extract_location()
        return {
            'url': self.url,
            'brand': brand,
            'model': model,
            'trim': trim,
            'date': date,
            'price': price,
            'location': location,
            **detail_info
        }



def collect_listing_urls(session):
    urls = {}
    selector = '#s-list-car li[itemtype="http://schema.org/Car"] a[href]'

    with tqdm(total=MAX_LISTINGS, desc='Collecting URLs', unit='listing') as progress:
        for page in count(1):
            page_url = LISTING_URL if page == 1 else f'{LISTING_URL}/page,{page}'
            if page > 1:
                time.sleep(1)
            soup = fetch_html(session, page_url)
            previous_count = len(urls)

            for anchor in soup.select(selector):
                url = urljoin(BASE_URL, anchor['href'])
                if url.startswith(f'{BASE_URL}xe-'):
                    urls[url] = None
                if len(urls) == MAX_LISTINGS:
                    break

            added = len(urls) - previous_count
            if not added:
                raise RuntimeError(f'No new listing URLs on {page_url}')
            progress.update(added)
            if len(urls) == MAX_LISTINGS:
                return urls


def load_saved_urls(output_path):
    if not output_path.exists() or output_path.stat().st_size == 0:
        return set()
    with output_path.open(encoding='utf-8-sig', newline='') as source:
        reader = csv.DictReader(source)
        if reader.fieldnames != list(CSV_FIELDS):
            raise ValueError(f'Unexpected CSV header in {output_path}')
        return {row['url'] for row in reader}


def crawl(session, output_path):
    saved_urls = load_saved_urls(output_path)
    pending = [url for url in collect_listing_urls(session) if url not in saved_urls]
    if not pending:
        LOG.info('All %d listings already saved in %s', MAX_LISTINGS, output_path)
        return

    output_path.parent.mkdir(parents=True, exist_ok=True)
    saved_count = 0
    with output_path.open('a', encoding='utf-8-sig', newline='') as output:
        writer = csv.DictWriter(output, fieldnames=CSV_FIELDS)
        if output.tell() == 0:
            writer.writeheader()

        for url in tqdm(pending, desc='Scraping', unit='listing'):
            time.sleep(0.5)
            try:
                row = BonBanhScraper(url, session).extract()
            except (requests.RequestException, IndexError, ValueError) as error:
                tqdm.write(f'Skipped {url}: {error}')
                continue
            writer.writerow(row)
            output.flush()
            saved_count += 1

    LOG.info('Added %d/%d missing listings to %s', saved_count, len(pending), output_path)


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, format='%(message)s')
    with requests.Session() as session:
        crawl(session, CARS_DATA_FILE)
