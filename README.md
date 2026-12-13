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

## Kết quả chính (bản 5.2, holdout 2024–2025, n = 6.954 chương trình-năm trong phạm vi mô hình)

Tại thời điểm dự báo chỉ dùng điểm chuẩn các năm trước, phổ điểm năm nay (hoặc gần nhất) và Google Trends; không dùng dữ liệu
đề án năm nay. Chỉ dự báo chương trình có điểm chuẩn năm trước và ít nhất 2 năm lịch sử. Mô hình học phần thay đổi so với
lag-1 (điểm chuẩn năm trước tính theo phân vị).

| | LightGBM | Mốc lag-1 |
| --- | --- | --- |
| RMSE của $	ext{cutoff\_rank}$ | **0,1534** | 0,1617 |
| MAE của $	ext{cutoff\_rank}$ | 0,0980 | **0,0972** |
| R² | **0,811** | 0,790 |
| Log loss của xác suất | **0,251** | 0,406 |
| ECE của xác suất | **0,022** | 0,055 |
| Độ bao phủ khoảng 80% | 0,765 | 0,727 |

- Chênh lệch RMSE: +0,0082, CI 95% [0,0059; 0,0104] (bootstrap theo trường). Trên năm phát triển 2020–2023 mô hình vẫn kém
  lag-1 (RMSE 0,1728 so với 0,1694), nên kết luận chưa chắc chắn (`docs/draft/problem-specification.md`, mục 6.5).
- Không có cổng chất lượng: LightGBM luôn được phát hành. Mỗi dự báo kèm lịch sử điểm chuẩn và **lịch sử dự báo ngoài mẫu**
  (mô hình đã dự báo các năm 2020–2025 thế nào, đặt cạnh điểm chuẩn thật).
- Đặc trưng: `prog_prior`, `cutoff_floor_lag1` (chọn tiến dần từ bể 38 ứng viên).
- Đối chiếu với điểm chuẩn thật năm 2026 (596 chương trình): LightGBM sai trung bình 1,46 điểm, kém mốc giữ nguyên điểm chuẩn
  2025 (1,19 điểm).

Nguồn số liệu: `reports/evaluation.json` (pipeline) và `reports/model_training.json` (notebook), hai bản trùng nhau.

## Tài liệu

| Tài liệu | Nội dung |
| --- | --- |
| [docs/draft/problem-specification.md](docs/draft/problem-specification.md) | Bài toán; Fetcher, Cleaner, Modeler; đặc điểm dữ liệu, kiểm nghiệm từng đặc trưng, kết quả hiệu chỉnh; quyết định và điểm nghi vấn |
| [docs/draft/big-data-pipeline-specification.md](docs/draft/big-data-pipeline-specification.md) | Kiến trúc Spark, các phép biến đổi, phục vụ |
| [docs/draft/data-contract.md](docs/draft/data-contract.md) | Schema Silver, Gold, báo cáo, bản phát hành, API |
| [docs/draft/huong-dan-van-hanh.md](docs/draft/huong-dan-van-hanh.md) | Cài đặt, chạy pipeline, notebook, giao diện, xử lý sự cố |
| [docs/draft/cau-truc-du-an.md](docs/draft/cau-truc-du-an.md) | Bản đồ thư mục, vai trò từng tệp mã nguồn, luồng chạy |
| [docs/draft/side-problem-plan.md](docs/draft/side-problem-plan.md) | Đề xuất xử lý các điểm nghi vấn của đặc tả |
| [docs/draft/statistics-cheatsheet.md](docs/draft/statistics-cheatsheet.md) | Thuật ngữ và công thức thống kê |
| [docs/report/main-report/main.tex](docs/report/main-report/main.tex) | Báo cáo dạng bài báo (IEEEtran, tiếng Anh) |
| [docs/report/slide/main.tex](docs/report/slide/main.tex) | Slide thuyết trình (Beamer, tiếng Việt) |
| [docs/report/references.bib](docs/report/references.bib) | Tài liệu tham khảo (BibTeX) dùng chung cho báo cáo và slide |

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
  modeler/                        Modeler: phổ điểm, phạm vi + nhãn, Trends, 38 đặc trưng -> lakehouse/gold;
                                  huấn luyện, chọn đặc trưng, CQR, phát hành
  probability.py, release.py      xác suất, phát hành bất biến
  inference.py, api.py, cli.py    BE và dòng lệnh
test/                             kiểm thử Cleaner, Spark, toán, API
scripts-processing/notebooks/     prototype.py (bản tham chiếu), feature-analysis.ipynb, model-training.ipynb
scripts-fetching/                 Fetcher: thu thập Google Trends
frontend/                         giao diện Next.js gọi API
lakehouse/, models/releases/, reports/   đầu ra sinh ra khi chạy
```
