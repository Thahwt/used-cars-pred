# Thu thập và xử lý dữ liệu giá ô tô

Đồ án thu thập thông tin ô tô từ Bonbanh và làm sạch dữ liệu để phục vụ bài toán dự đoán giá xe. Hiện tại dự án gồm crawler và notebook xử lý dữ liệu.

## Cấu trúc thư mục

```text
do_an/
├── data/
│   └── bonbanh_new.csv          # Dữ liệu xe thu thập được
├── src/
│   ├── crawler/
│   │   └── bonbanhcrawler.py    # Thu thập dữ liệu từ Bonbanh
│   └── processing/
│       └── clean.ipynb         # Kiểm tra và làm sạch dữ liệu
├── requirements.txt
└── README.md
```

## Cài đặt

Cần có Python và pip. Chạy các lệnh sau tại thư mục gốc của dự án:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Chạy crawler

```powershell
python src/crawler/bonbanhcrawler.py
```

Crawler cần kết nối Internet và được cấu hình thu thập tối đa 7.000 URL tin đăng. Dữ liệu được lưu vào `data/bonbanh_new.csv`, với đường dẫn xác định theo vị trí file crawler.

Khi chạy lại, crawler bỏ qua các URL đã có trong CSV và ghi thêm những tin chưa lưu. Số dòng thực tế có thể ít hơn 7.000 nếu một số tin gặp lỗi khi thu thập.

Dữ liệu gồm URL, hãng xe, mẫu xe, phiên bản, ngày đăng, giá, địa chỉ, năm sản xuất, tình trạng xe, số km đã đi, xuất xứ, kiểu dáng, hộp số, động cơ, dung tích, màu sắc, số ghế, số cửa và hệ dẫn động.

## Chạy notebook xử lý dữ liệu

Mở `src/processing/clean.ipynb` bằng VS Code có hỗ trợ Jupyter, chọn môi trường Python đã cài thư viện và chạy các cell theo thứ tự.

Notebook hiện đọc CSV bằng đường dẫn tương đối `../../data/bonbanh_new.csv`. Cần đặt thư mục làm việc của kernel là `src/processing` để đường dẫn này hoạt động.

Notebook kiểm tra giá trị thiếu, chuẩn hóa một số trường, bổ sung dữ liệu theo nhóm xe và loại bỏ các dòng còn thiếu thông tin cần thiết. Kết quả hiện nằm trong DataFrame `df`; notebook chưa xuất dữ liệu đã làm sạch ra file.
