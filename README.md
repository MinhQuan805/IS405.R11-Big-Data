# Ước lượng xác suất trúng tuyển đại học dựa trên phân vị (Apache Spark)

Đồ án Dữ liệu lớn IS405.R11. Hệ thống chỉ dùng dữ liệu công khai: phổ điểm thi THPT toàn quốc 2016–2025, điểm chuẩn và
Google Trends. Hệ thống:
1. quy đổi điểm thi của thí sinh thành phân vị toàn quốc;
2. dự báo phân phối của phân vị điểm chuẩn $\text{cutoff\_rank}$ cho từng chương trình;
3. tính xác suất trúng tuyển $\text{probability} = \mathbb{P}(\text{cutoff\_rank} \ge \text{student\_rank})$;
4. kiểm chứng mọi kết quả trên những năm mô hình chưa từng thấy.

Hệ thống gồm ba module dữ liệu: **Fetcher** (thu thập, `data-raw/`), **Cleaner** (Spark, làm sạch thành `lakehouse/silver/`)
và **Modeler** (Spark cho phổ điểm, nhãn, đặc trưng ở `lakehouse/gold/`; LightGBM cho huấn luyện, đánh giá, phát hành).
Sau đó là BE (API) và FE (web).

## Kết quả chính (holdout 2024–2025, n = 10.022 chương trình-năm)

| | LightGBM | Mốc lag-1 |
| --- | --- | --- |
| RMSE của $\text{cutoff\_rank}$ | **0,1606** | 0,1763 |
| R² | **0,793** | 0,750 |
| Log loss của xác suất | **0,258** | 0,346 |
| ECE của xác suất | **0,011** | 0,050 |
| Độ bao phủ khoảng 80% | 0,787 | 0,776 |

- Chênh lệch RMSE: +0,0157, CI 95% [0,0102; 0,0210] (bootstrap theo trường). Cổng chất lượng đạt.
- 8 đặc trưng được chọn từ bể 43 ứng viên; đặc trưng, siêu tham số và phân phối (logit-normal) đều chọn chỉ trên các năm
  2019–2023. Mỗi mô hình là trung bình 5 seed.
- Đối chiếu với điểm chuẩn thật năm 2026 (708 chương trình): mô hình sai trung bình 1,40 điểm, kém mốc giữ nguyên điểm chuẩn
  2025 (1,23 điểm); phân tích và các điểm nghi vấn khác ở mục 6.6 và 9 của đặc tả.

Nguồn số liệu: `reports/evaluation.json` (pipeline) và `reports/model_training.json` (notebook), hai bản trùng nhau.

## Tài liệu

| Tài liệu | Nội dung |
| --- | --- |
| [docs/problem-specification.md](docs/problem-specification.md) | Bài toán; Fetcher, Cleaner, Modeler; đặc điểm dữ liệu, kiểm nghiệm từng đặc trưng, kết quả hiệu chỉnh; quyết định và điểm nghi vấn |
| [docs/big-data-pipeline-specification.md](docs/big-data-pipeline-specification.md) | Kiến trúc Spark, các phép biến đổi, phục vụ |
| [docs/data-contract.md](docs/data-contract.md) | Schema Silver, Gold, báo cáo, bản phát hành, API |
| [docs/huong-dan-van-hanh.md](docs/huong-dan-van-hanh.md) | Cài đặt, chạy pipeline, notebook, giao diện, xử lý sự cố |
| [docs/cau-truc-du-an.md](docs/cau-truc-du-an.md) | Bản đồ thư mục, vai trò từng tệp mã nguồn, luồng chạy |
| [docs/decuong-KLTN.md](docs/decuong-KLTN.md) | Đề cương khóa luận (văn bản gốc, không chỉnh sửa) |

## Chạy nhanh

```powershell
.venv\Scripts\activate
pip install -r requirements.txt; pip install -e .
powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1   # chỉ Windows
python -m admission_core run                 # Cleaner + Modeler (dữ liệu, huấn luyện, phát hành)
python -m admission_core serve --port 8000   # API
cd frontend; npm install; npm run dev        # giao diện tại http://localhost:3000
```

## Cấu trúc

```text
config/pipeline.yaml              cấu hình duy nhất (đường dẫn data-raw, quy tắc làm sạch, phạm vi, đặc trưng ứng viên, mô hình)
src/admission_core/
  cleaner/                        Cleaner: điểm thi, điểm chuẩn, danh mục, Google Trends -> lakehouse/silver
  modeler/                        Modeler: phổ điểm, phạm vi + nhãn, Trends, 43 đặc trưng -> lakehouse/gold;
                                  huấn luyện, chọn đặc trưng, CQR, cổng chất lượng
  probability.py, release.py      xác suất, phát hành bất biến
  inference.py, api.py, cli.py    BE và dòng lệnh
test/                             kiểm thử Cleaner, Spark, toán, API
scripts-processing/notebooks/     prototype.py (bản tham chiếu), feature-analysis.ipynb, model-training.ipynb
scripts-fetching/                 Fetcher: thu thập Google Trends
frontend/                         giao diện Next.js gọi API
lakehouse/, models/releases/, reports/   đầu ra sinh ra khi chạy
```
