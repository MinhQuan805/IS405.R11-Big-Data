# Cấu trúc dự án

Tài liệu mô tả từng thư mục, vai trò của từng tệp mã nguồn và luồng dữ liệu đi qua chúng. Định nghĩa toán học và kết quả
kiểm nghiệm nằm ở [problem-specification.md](problem-specification.md); schema của từng bảng nằm ở
[data-contract.md](data-contract.md); cách chạy nằm ở [huong-dan-van-hanh.md](huong-dan-van-hanh.md).

## 1. Tổng quan

Hệ thống gồm ba module dữ liệu và tầng phục vụ, chạy theo thứ tự:

| Module | Thư mục | Công nghệ | Đầu ra |
| --- | --- | --- | --- |
| Fetcher: thu thập | `scripts-fetching/`, `helpers/` | Python, Playwright, pytrends | `data-raw/` |
| Cleaner: làm sạch sơ bộ | `src/admission_core/cleaner/` | Apache Spark 4 | `lakehouse/silver/`, `reports/clean_audit.json` |
| Modeler: dữ liệu | `src/admission_core/modeler/` (score_distribution, labels, trends, features, data) | Apache Spark 4 | `lakehouse/gold/`, `reports/modeler_audit.json` |
| Modeler: huấn luyện, đánh giá, phát hành | `src/admission_core/modeler/` (training, run), `release.py`, `probability.py` | LightGBM trên driver | `reports/evaluation.json`, `models/releases/` |
| BE, FE | `src/admission_core/` (inference, api), `frontend/` | HTTP thư viện chuẩn, Next.js 16 | API `/api/v1`, web tại cổng 3000 |

Cleaner và Modeler được điều khiển bởi một tệp cấu hình duy nhất, `config/pipeline.yaml`, qua lệnh `python -m admission_core`.

## 2. Cây thư mục

```text
IS405.R11-Big-Data/
├── README.md                    tổng quan, kết quả chính, chạy nhanh; chép hướng dẫn vận hành và cấu trúc dự án
├── pyproject.toml               package admission-core; lệnh `admission`; cấu hình pytest (marker spark)
├── requirements.txt             thư viện cho pipeline, notebook, thu thập dữ liệu, kiểm thử
│
├── config/
│   ├── pipeline.yaml            cấu hình Cleaner và Modeler (đường dẫn data-raw, quy tắc làm sạch, phạm vi năm, Trends,
│   │                            đặc trưng ứng viên, kiểm định, mô hình)
│   └── dirs.yaml                đường dẫn dùng bởi script thu thập (Fetcher)
│
├── src/admission_core/          package Python (mục 3)
├── test/                        kiểm thử tự động (mục 4)
│
├── scripts-fetching/            Fetcher: thu thập Google Trends (get_topics, get_trends)
├── scripts-processing/
│   ├── notebooks/
│   │   ├── feature-analysis.ipynb   khảo sát dữ liệu và mô tả từng đặc trưng ứng viên → reports/feature_analysis.json
│   │   ├── target-parametrization.ipynb  so hai cách đặt mục tiêu (cutoff_rank trực tiếp, phần dư so với lag-1)
│   │   ├── builders/                mã sinh và chạy hai notebook trên (build_feature_analysis.py, build_target_parametrization.py)
│   ├── verify_spec_numbers.py   số kiểm chứng cho tài liệu → reports/spec_verification.json
├── helpers/                     crawler Trends bằng Playwright, tiện ích CSV → Parquet, đọc dirs.yaml
├── scripts/setup_windows.ps1    tải jar filesystem cho Spark trên Windows (kiểm SHA-256)
├── scripts/export_source.sh     nén mã nguồn thành zip, bỏ dữ liệu, CLAUDE.md, docs/references/
├── tools/                       hadoop-bare-naked-local-fs-0.1.0.jar (không đưa vào git)
│
├── data-raw/                    đầu ra của Fetcher (không đưa vào git)
├── lakehouse/                   sinh ra, không đưa vào git
│   ├── silver/                  Cleaner: exam_scores, cutoff_scores, majors, score_blocks, trend_*
│   └── gold/                    Modeler: score_distribution, exam_population, cutoff_scope, programs, trends_yoy,
│                                program_features
├── reports/                     clean_audit.json, modeler_audit.json, evaluation.json, out_of_time_predictions.parquet
│                                (pipeline); feature_analysis.json (notebook); spec_verification.json (verify_spec_numbers.py)
├── models/
│   ├── current.json             con trỏ tới bản phát hành đang dùng
│   └── releases/<version>/      bản phát hành bất biến (mô hình .txt, forecast, backtest, phổ điểm, Trends, manifest)
│
├── frontend/                    giao diện Next.js (mục 5)
├── .tours/                      CodeTour cho người mới (xem mục 7)
└── docs/                        tài liệu (mục 6)
```

## 3. Package `src/admission_core`

### 3.1 Vai trò từng tệp

| Tệp | Module | Vai trò | Hàm/lớp chính |
| --- | --- | --- | --- |
| `__main__.py`, `cli.py` | — | Dòng lệnh `clean`, `data`, `train`, `run`, `serve` | `main` |
| `config.py` | — | Đọc `pipeline.yaml`, phân giải đường dẫn theo gốc dự án | `load_config`, `Config.path`, `Config.lake` |
| `contracts.py` | — | Hằng số dùng chung: tổ hợp và môn, khóa, tên biến mục tiêu, phân vị, ngưỡng phân tầng | `BLOCK_SUBJECTS`, `TARGET` |
| `spark.py` | — | Tạo SparkSession, sửa `SPARK_HOME` sai phiên bản, cấu hình filesystem Windows | `build_spark`, `to_uri` |
| `cleaner/text.py` | Cleaner | Chuẩn hóa tên, sửa lỗi mã hóa, phân giải ngành | `repair_mojibake`, `resolve_major` |
| `cleaner/exam_scores.py` | Cleaner | Điểm từng thí sinh hai nguồn → một bảng | `clean_exam_scores` |
| `cleaner/admissions.py` | Cleaner | Điểm chuẩn (`clean_issue`, tổ hợp, cờ môn hệ số, ngành), danh mục ngành và tổ hợp | `clean_cutoff_scores` |
| `cleaner/trends.py` | Cleaner | `trends.json` → các bảng `trend_*` | `clean_trends` |
| `cleaner/run.py` | Cleaner | Điều phối, ghi Silver và báo cáo | `run_cleaner` |
| `modeler/score_distribution.py` | Modeler | Tổng điểm tổ hợp, phổ điểm, tra phân vị | `summarize`, `rank_lookup` |
| `modeler/labels.py` | Modeler | Phạm vi (`scope_reason`), nhãn `cutoff_rank`, dòng năm dự báo | `scope_rows`, `build_programs` |
| `modeler/trends.py` | Modeler | Tổng cửa sổ tháng 1–6, `yoy` | `trends_yoy`, `attach_trends` |
| `modeler/features.py` | Modeler | Bể 38 đặc trưng ứng viên, phạm vi mô hình (Gold) | `FEATURE_SOURCES`, `build_gold` |
| `modeler/data.py` | Modeler | Điều phối Silver → Gold | `run_modeler_data` |
| `modeler/training.py` | Modeler | LightGBM điểm/phân vị trong không gian raw hoặc logit, kiểm định theo năm, CQR, bootstrap, chọn đặc trưng, tinh chỉnh | `expanding_predictions`, `calibrate`, `forward_feature_selection`, `tune` |
| `modeler/run.py` | Modeler | Chọn phân phối, đánh giá holdout, phát hành | `run_training` |
| `probability.py` | Modeler, BE | Xác suất, phân tầng, hậu kiểm độ tin cậy | `admission_probability`, `calibration_table` |
| `release.py` | Modeler, BE | Ghi bản phát hành bất biến, manifest SHA-256, con trỏ nguyên tử; kiểm tra khi nạp | `publish_release`, `resolve_release` |
| `inference.py` | BE | Nạp bản phát hành, tra phân vị, tính dự báo, danh mục, Trends | `Predictor` |
| `api.py` | BE | HTTP API `/api/v1` có CORS | `create_server`, `serve` |

### 3.2 Phụ thuộc

```mermaid
graph LR
  cli --> cleaner/run & modeler/data & modeler/run & api
  cleaner/run --> cleaner/exam_scores & cleaner/admissions & cleaner/trends
  cleaner/admissions --> cleaner/text
  modeler/data --> modeler/score_distribution & modeler/labels & modeler/trends & modeler/features
  modeler/features --> modeler/labels & modeler/score_distribution & modeler/trends
  modeler/run --> modeler/training & probability & release
  inference --> release & probability & modeler/training & cleaner/text
  api --> inference
```

- BE (`inference`, `api`) **không** import Spark. API chạy được trên máy không có Java, miễn là đã có bản phát hành.
- Thêm đặc trưng ứng viên: thêm cột trong `modeler/features.py`, khai báo trong `FEATURE_SOURCES`, chạy lại `data`, rồi
  chạy lại `feature-analysis.ipynb` để khảo sát. Đặc trưng mới tự vào bể ứng viên; bước chọn đặc trưng của pipeline (quy tắc
  nhận chung, D21) quyết định có giữ hay không.

### 3.3 Luồng một lần chạy `python -m admission_core run`

```text
run_cleaner (Spark)            data-raw/ → silver/{exam_scores, cutoff_scores, majors, score_blocks, trend_*}
                               → reports/clean_audit.json
run_modeler_data (Spark)
  build_score_distribution     → gold/score_distribution, gold/exam_population
  scope_rows                   → gold/cutoff_scope
  build_programs               → gold/programs
  trends_yoy                   → gold/trends_yoy
  build_gold                   → gold/program_features
                               → reports/modeler_audit.json
run_training (driver)
  forward_feature_selection, tune         năm phát triển, quy tắc nhận chung (accept), ablation
  expanding_predictions × {raw, logit} + calibrate (CQR)
  chọn {raw, logit} × {interval, residual} theo log loss, nhận khi hơn phân phối lag-1
  đánh giá holdout (chỉ báo cáo)
  → reports/evaluation.json, reports/out_of_time_predictions.parquet
  publish_release → models/releases/<version>/, models/current.json
```

## 4. Kiểm thử `test/`

| Tệp | Cần Spark | Nội dung |
| --- | --- | --- |
| `conftest.py` | — | Thêm `src` vào đường dẫn; fixture `spark`; `FakeConfig` |
| `test_cleaner.py` | một phần | Sửa lỗi mã hóa, chuẩn hóa môn, phân giải ngành, quy tắc điểm thi, quy tắc điểm chuẩn, tách Trends |
| `test_spark.py` | có | `rank_ge` khớp numpy (kể cả sai số dấu phẩy động); yoy bất biến với hệ số chuẩn hóa; phạm vi và nhãn trên cặp (dòng, tổ hợp); Gold chỉ dùng năm trước, khởi đầu lạnh, đặc trưng phổ điểm |
| `test_math.py` | không | Xác suất (raw, logit), phân tầng, CQR chuẩn hóa (không lật khoảng), bootstrap hai chiều trường × năm, mô hình không đặc trưng (lag-1), quy tắc nhận chung, khối đặc trưng tương quan, log loss từng chương trình, giao thức theo năm không học từ năm kiểm tra |
| `test_api.py` | không | Bản phát hành tổng hợp: tra phân vị, backtest, từ chối tổ hợp sai, phát hiện artifact bị sửa, endpoint HTTP |
| `test_docs_sync.py` | không | Hai bản `references.bib` của báo cáo và slide giống hệt nhau; mọi số trong báo cáo và slide (trừ ví dụ ghi *minh họa*, tọa độ hình vẽ) có trong đặc tả |

## 5. Giao diện `frontend/`

```text
frontend/src/
├── app/layout.tsx, page.tsx, globals.css   trang chính, chỉ số đầu trang lấy từ /model và /evaluation
├── lib/api.ts                              client có kiểu cho mọi endpoint
└── components/
    ├── apple-navbar.tsx, ui.tsx
    └── modules/
        ├── StudentModule.tsx               dự báo một thí sinh, đường phổ điểm, danh sách nguyện vọng
        ├── TeacherModule.tsx               dự báo cả lớp qua /predict/batch
        ├── TrendsModule.tsx                chuỗi Trends tháng 1–6 và yoy (mô tả; không dùng trong mô hình)
        └── MLOpsModule.tsx                 kiểm định, so sánh với lag-1, độ tin cậy, phạm vi dữ liệu, backtest
```

Giao diện không chứa dữ liệu tĩnh. Mọi số liệu đến từ API (`NEXT_PUBLIC_API_URL`, mặc định `http://127.0.0.1:8000/api/v1`).

## 6. Tài liệu `docs/`

| Tệp | Đối tượng đọc | Nội dung |
| --- | --- | --- |
| [problem-specification.md](problem-specification.md) | mọi người | Bài toán, Fetcher/Cleaner/Modeler, kết quả kiểm nghiệm và hiệu chỉnh, điểm nghi vấn |
| [big-data-pipeline-specification.md](big-data-pipeline-specification.md) | người phát triển | Kiến trúc Spark, phép biến đổi, phục vụ |
| [data-contract.md](data-contract.md) | người phát triển | Schema nguồn, lakehouse, báo cáo, bản phát hành, API |
| [huong-dan-van-hanh.md](huong-dan-van-hanh.md) | người vận hành | Cài đặt, chạy, notebook, giao diện, sự cố |
| cau-truc-du-an.md (tài liệu này) | người mới | Bản đồ thư mục và mã nguồn |
| [side-problem-plan.md](side-problem-plan.md) | chủ dự án | Đề xuất xử lý các điểm nghi vấn ở mục 9.2 của đặc tả |
| [statistics-cheatsheet.md](statistics-cheatsheet.md) | người mới | Thuật ngữ và công thức thống kê |
| [../report/main-report/main.tex](../report/main-report/main.tex) | giảng viên, người đọc ngoài | Báo cáo dạng bài báo (IEEEtran, tiếng Anh, 6–8 trang), tóm tắt đặc tả; biên dịch bằng XeLaTeX |
| [../report/slide/main.tex](../report/slide/main.tex) | hội đồng | Slide thuyết trình (Beamer, tiếng Việt), 7 phần: Giới thiệu, Phát biểu bài toán, Kiến trúc hệ thống, Phân tích đặc trưng, Xây dựng mô hình, Kết luận, Tài liệu tham khảo; không trích dẫn trong nội dung, liệt kê toàn bộ `references.bib` ở cuối |
| [../report/project-summary/main.tex](../report/project-summary/main.tex) | giảng viên, hội đồng | Tóm tắt đề tài một trang A4 (13pt, tiếng Anh B1–B2): tên đề tài, bối cảnh sử dụng, khoảng trống nghiên cứu, phương pháp; số lấy từ đặc tả, khớp báo cáo và slide; biên dịch bằng XeLaTeX |
| [../report/main-report/references.bib](../report/main-report/references.bib), [../report/slide/references.bib](../report/slide/references.bib) | (báo cáo, slide) | Tệp BibTeX, hai bản giống hệt nhau (sửa một bản thì chép sang bản kia); mỗi tài liệu gọi `\bibliography{references}` với kiểu `IEEEtran`; `latexmkrc` cùng thư mục trỏ `BIBINPUTS` về thư mục nguồn để bibtex tìm thấy tệp khi biên dịch ra `-outdir` |
| [../references/CLAUDE.md](../references/CLAUDE.md) | người viết báo cáo, agent | Tóm tắt bốn tài liệu tham khảo (bản văn bản UTF-16 nằm cùng thư mục) và ánh xạ sang nội dung đề tài |
| decuong-KLTN.md | giảng viên | Đề cương khóa luận gốc (hiện không có trong repo) |

## 7. Tệp chưa đồng bộ

- `scripts-fetching/unit-scripts/get_topics.py` (Fetcher) còn đọc `data-cleaned/`, đầu ra của các script làm sạch pandas
  đã xóa. Thư mục `data-cleaned/` cũng không còn, nên script này không chạy được; cần chuyển sang đọc `lakehouse/silver/`
  khi thiết kế lại Fetcher.
- `.tours/new-joiner-get-trends.tour` mô tả mỗi lần gọi Google Trends chỉ một truy vấn, trong khi `get_trends.py` gọi theo lô
  5 truy vấn.
- `docs/decuong-KLTN.md` mô tả kiến trúc nhiều công nghệ (Pandas, DuckDB, Airflow) và lọc đặc trưng bằng ANOVA. Hệ thống hiện
  dùng Spark và chọn đặc trưng bằng kiểm định ngoài mẫu.
