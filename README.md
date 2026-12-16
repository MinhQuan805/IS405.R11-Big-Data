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

## Kết quả chính (bản 5.5, holdout 2024–2025, n = 6.954 chương trình-năm trong phạm vi mô hình)

Tại thời điểm dự báo chỉ dùng điểm chuẩn các năm trước, phổ điểm năm nay (hoặc gần nhất) và Google Trends; không dùng dữ liệu
đề án năm nay. Chỉ dự báo chương trình có điểm chuẩn năm trước và ít nhất 2 năm lịch sử. Mô hình học phần thay đổi so với
lag-1 (điểm chuẩn năm trước tính theo phân vị).

| Holdout 2024–2025 | Bản phát hành (lag-1 + logit/residual) | Phân phối của mốc lag-1 (raw/interval) |
| --- | --- | --- |
| RMSE của $\text{cutoff\_rank}$ | 0,1617 | 0,1617 |
| MAE của $\text{cutoff\_rank}$ | 0,0972 | 0,0972 |
| Brier của xác suất | **0,0742** | 0,0778 |
| Log loss của xác suất | **0,261** | 0,348 |
| ECE của xác suất | **0,033** | 0,050 |
| Độ bao phủ khoảng 80% | 0,699 | **0,754** |

- **Một quy tắc cho mọi quyết định** (đặc tả D21): xuất phát từ lag-1; đặc trưng, siêu tham số và phân phối chỉ được đổi khi
  tốt hơn trạng thái hiện tại một cách chắc chắn trên năm phát triển 2019–2023 (cận dưới CI 95% bootstrap hai chiều theo
  trường và năm > 0, D23). Kết quả: **không đặc trưng nào được nhận**, nên dự báo điểm là lag-1; nhận phân phối logit/residual.
- Bản 5.4 (bootstrap chỉ theo trường) đã nhận `block_population_ratio` và kém lag-1 trên holdout (RMSE 0,1930 so với 0,1617,
  số lịch sử); lấy mẫu cả năm đưa rủi ro đổi dấu giữa các năm vào CI (`docs/draft/problem-specification.md`, mục 6, 8.3).
- Phân tầng: An toàn ≥ 0,91, Cạnh tranh [0,31; 0,91), Rủi ro cao < 0,31, chọn theo tỷ lệ đỗ trên nhãn thay thế (D24).
- Mỗi dự báo kèm lịch sử điểm chuẩn và **lịch sử dự báo ngoài mẫu** (mô hình đã dự báo các năm 2020–2025 thế nào, đặt cạnh
  điểm chuẩn thật).
- Đối chiếu với điểm chuẩn thật 2026 (596 chương trình): MAE 1,21 điểm, mốc giữ nguyên điểm 2025 là 1,19; phần chênh là sai số quy đổi qua phổ điểm 2025.

Nguồn số liệu: `reports/evaluation.json` (pipeline, `python -m admission_core train`) và `reports/spec_verification.json`
(`scripts-processing/verify_spec_numbers.py --with-model`: K-fold, đối chiếu năm dự báo và các số kiểm chứng khác).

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
| [docs/report/main-report/references.bib](docs/report/main-report/references.bib), [docs/report/slide/references.bib](docs/report/slide/references.bib) | Tài liệu tham khảo (BibTeX) của báo cáo và slide, hai bản giống hệt nhau |
| [docs/references/CLAUDE.md](docs/references/CLAUDE.md) | Tóm tắt các tài liệu tham khảo và ánh xạ sang nội dung đề tài |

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
test/                             kiểm thử Cleaner, Spark, toán, API, đồng bộ tài liệu
scripts-processing/notebooks/     feature-analysis.ipynb (khảo sát đặc trưng), target-parametrization.ipynb (so hai mục tiêu)
scripts-processing/verify_spec_numbers.py   số kiểm chứng cho tài liệu -> reports/spec_verification.json
scripts-fetching/                 Fetcher: thu thập Google Trends
frontend/                         giao diện Next.js gọi API
lakehouse/, models/releases/, reports/   đầu ra sinh ra khi chạy
```
