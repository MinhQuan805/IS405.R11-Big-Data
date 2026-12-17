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
| [docs/report/project-summary/main.tex](docs/report/project-summary/main.tex) | Tóm tắt đề tài (một trang A4, 13pt, tiếng Anh): tên đề tài, bối cảnh sử dụng, khoảng trống nghiên cứu, phương pháp |
| [docs/report/main-report/references.bib](docs/report/main-report/references.bib), [docs/report/slide/references.bib](docs/report/slide/references.bib) | Tài liệu tham khảo (BibTeX) của báo cáo và slide, hai bản giống hệt nhau |
| [docs/references/CLAUDE.md](docs/references/CLAUDE.md) | Tóm tắt các tài liệu tham khảo và ánh xạ sang nội dung đề tài |

## Chạy nhanh

Các lệnh chạy từ gốc repo, trong PowerShell (Windows). Chi tiết từng bước ở mục [Hướng dẫn vận hành](#hướng-dẫn-vận-hành).

**Cài đặt (một lần)**

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt; pip install -e .
powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1   # chỉ Windows: jar filesystem cho Spark
cd frontend; npm install; cd ..
```

**Pipeline dữ liệu và huấn luyện**

```powershell
python -m admission_core run      # = clean (Cleaner) + data (Modeler, Spark) + train (LightGBM, phát hành)
python -m admission_core clean    # chỉ Cleaner: data-raw/ -> lakehouse/silver/
python -m admission_core data     # chỉ Modeler dữ liệu: silver -> gold
python -m admission_core train    # chỉ huấn luyện, đánh giá, phát hành -> models/current.json
```

**Chạy BE + FE** (hai cửa sổ terminal; BE là API Python, FE là Next.js gọi sang BE)

```powershell
# Terminal 1: BE (API Python) tại http://127.0.0.1:8000/api/v1
.venv\Scripts\activate
python -m admission_core serve --port 8000
# kiểm tra: Invoke-RestMethod http://127.0.0.1:8000/api/v1/health

# Terminal 2: FE (Next.js) tại http://localhost:3000
cd frontend
$env:NEXT_PUBLIC_API_URL = "http://127.0.0.1:8000/api/v1"   # mặc định đã là địa chỉ này
npm run dev                         # bản production: npm run build; npm run start
```

**Biên dịch báo cáo, slide, tóm tắt đề tài** (cần TeX Live hoặc MiKTeX có XeLaTeX và `latexmk`; PDF nằm cạnh `main.tex`,
tệp trung gian vào `.latex-build/`, giống nút Build của LaTeX Workshop)

```powershell
foreach ($d in "main-report", "slide", "project-summary") {
  Push-Location "docs\report\$d"
  latexmk -xelatex -interaction=nonstopmode -outdir=. -auxdir="$PWD\..\..\..\.latex-build\docs\report\$d" main.tex
  Pop-Location
}
# kiểm tra cảnh báo tràn lề sau mỗi lần sửa
Select-String -Path .latex-build\docs\report\*\main.log -Pattern "Overfull"
```

**Kiểm thử, số kiểm chứng, notebook, xuất mã**

```powershell
python -m pytest                     # toàn bộ (khoảng 2 phút, cần Java cho Spark)
python -m pytest -m "not spark"      # bỏ phần cần Java
python -m pytest test\test_docs_sync.py   # hai references.bib giống nhau, số trong báo cáo/slide có trong đặc tả
.venv\Scripts\python.exe scripts-processing\verify_spec_numbers.py --with-model   # -> reports/spec_verification.json
.venv\Scripts\python.exe scripts-processing\notebooks\builders\build_feature_analysis.py
.venv\Scripts\python.exe scripts-processing\notebooks\builders\build_target_parametrization.py
bash scripts/export_source.sh <out.zip>   # nén mã nguồn (bỏ dữ liệu, CLAUDE.md, docs/references/)
```

## Hướng dẫn vận hành

> Mục này chép từ [docs/draft/huong-dan-van-hanh.md](docs/draft/huong-dan-van-hanh.md); sửa một nơi thì sửa cả nơi kia.

### 1. Yêu cầu
- Python 3.11, Java 17 trở lên (`java -version`), Node.js 20 trở lên (cho giao diện).
- Dữ liệu thô (đầu ra của Fetcher) đặt đúng các đường dẫn `raw_*` trong `config/pipeline.yaml`, mục `paths` (`data-raw/…`).

### 2. Cài đặt

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pip install -e .
# Chỉ trên Windows: tải thư viện filesystem cho Spark (có kiểm tra SHA-256), thay cho winutils.exe
powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1
```

`admission_core.spark` tự đặt `SPARK_HOME` về PySpark trong `.venv` và bỏ `PYSPARK_DRIVER_PYTHON`. Vì vậy một bản Spark cài
toàn cục khác phiên bản không gây xung đột.

### 3. Chạy pipeline

| Lệnh | Việc thực hiện | Đầu ra |
| --- | --- | --- |
| `python -m admission_core clean` | Cleaner (Spark): làm sạch `data-raw/` thành các bảng Silver | `lakehouse/silver/{exam_scores, cutoff_scores, majors, score_blocks, trend_*}`, `reports/clean_audit.json` |
| `python -m admission_core data` | Modeler (Spark): phổ điểm, phạm vi, nhãn `cutoff_rank`, phạm vi mô hình, Trends, 38 đặc trưng | `lakehouse/gold/{score_distribution, exam_population, cutoff_scope, programs, trends_yoy, program_features}`, `reports/modeler_audit.json` |
| `python -m admission_core train` | Modeler: chuỗi quyết định (đặc trưng, siêu tham số, phân phối) theo một quy tắc nhận chung, kiểm định theo năm, phát hành kết quả | `reports/evaluation.json`, `reports/out_of_time_predictions.parquet`, `models/releases/<version>/`, `models/current.json` |
| `python -m admission_core run` | `clean`, `data` rồi `train` | như trên |
| `python -m admission_core serve --port 8000` | API phục vụ bản trong `models/current.json` | `http://127.0.0.1:8000/api/v1/health` |

Tham số khác: `--config <đường dẫn yaml>`.

Muốn đổi năm phát triển/holdout, cửa sổ Trends, bộ seed kiểm tra của quy tắc nhận (`model.check_seeds`) hay ngưỡng khối đặc trưng tương quan (`model.group_threshold`), sửa
`config/pipeline.yaml` rồi chạy lại. Đổi năm holdout sau
khi đã xem kết quả holdout sẽ làm mất tính độc lập của đánh giá, nên không đổi.

**Thêm dữ liệu năm mới:**
1. Thêm phổ điểm và điểm chuẩn năm mới vào `data-raw/` (Fetcher).
2. Tăng `scope.last_year` và `scope.forecast_year`.
3. Thêm năm cũ nhất của holdout vào `development_years`, và đặt năm mới làm holdout.
4. Chạy `run`.

### 4. Notebook
Notebook không thuộc pipeline và không sinh số cho bản phát hành: chuỗi quyết định và đánh giá chỉ chạy trong
`python -m admission_core train` (`reports/evaluation.json`). Notebook chạy sau `clean` và `data`, chỉ đọc lakehouse và gọi hàm
của `admission_core` (không có bản cài đặt thứ hai):
- `feature-analysis.ipynb` → `reports/feature_analysis.json`: khảo sát dữ liệu và mô tả 38 đặc trưng ứng viên trước khi đưa vào
  training; phần kiểm nghiệm dòng môn hệ số dựng Gold hai lần bằng hàm Spark của Modeler (không ghi vào lakehouse);
- `target-parametrization.ipynb`: so hai cách đặt mục tiêu (`cutoff_rank` trực tiếp và phần dư so với lag-1).

Mỗi builder trong `scripts-processing/notebooks/builders/` sinh notebook và chạy nó (sửa builder rồi chạy lại, không sửa tay
notebook). Chạy từng builder một, không chạy song song với `train` (các tiến trình tranh CPU):

```powershell
.venv\Scripts\python.exe scripts-processing\notebooks\builders\build_feature_analysis.py
.venv\Scripts\python.exe scripts-processing\notebooks\builders\build_target_parametrization.py
```

Các số kiểm chứng không có trong `evaluation.json` (K-fold ngẫu nhiên, đối chiếu năm dự báo với điểm chuẩn thật, khoảng tin cậy
toàn bể) được tính bằng:

```powershell
.venv\Scripts\python.exe scripts-processing\verify_spec_numbers.py --with-model
```

### 5. Giao diện web

```powershell
cd frontend
npm install
# mặc định gọi http://127.0.0.1:8000/api/v1; đổi bằng biến môi trường
$env:NEXT_PUBLIC_API_URL = "http://127.0.0.1:8000/api/v1"
npm run dev      # http://localhost:3000
```

Giao diện không có dữ liệu dự phòng. Khi API chưa chạy, các module hiển thị thông báo lỗi kết nối.

### 6. Kiểm thử

```powershell
python -m pytest                 # toàn bộ (khoảng 2 phút, khởi động Spark cục bộ)
python -m pytest -m "not spark"  # chỉ phần không cần Java
```

### 7. Xuất mã nguồn

```bash
bash scripts/export_source.sh <đường-dẫn-zip>
```

Nén các tệp git theo dõi và tệp mới chưa bị `.gitignore` loại, bỏ dữ liệu (`data-raw/`, `lakehouse/`, `models/releases/`,
`*.parquet`), mọi `CLAUDE.md`, `docs/references/` và `.claude/`. Cần `git` và `python` trên PATH.

### 8. Sự cố thường gặp

| Hiện tượng | Nguyên nhân và cách xử lý |
| --- | --- |
| `HADOOP_HOME and hadoop.home.dir are unset` | Chưa có `tools/hadoop-bare-naked-local-fs-0.1.0.jar`. Chạy `scripts/setup_windows.ps1` |
| `Py4JError ... getConfs does not exist` | `SPARK_HOME` trỏ tới bản Spark khác. Chạy qua `admission_core` (tự sửa), hoặc bỏ biến môi trường đó |
| `PySpark does not yet fully support pandas >= 3` | Cài `pandas<3` theo `requirements.txt` |
| `/health` trả `ready: false` | Chưa chạy `train`, hoặc `manifest.json` không khớp (artifact bị sửa). Chạy lại `train` |
| Kernel notebook không thấy `duckdb` | Builder chạy bằng Python toàn cục. Chạy builder bằng `.venv\Scripts\python.exe` (kernel `python3` của `.venv`) như Mục 4 |

## Cấu trúc dự án

> Mục này chép từ [docs/draft/cau-truc-du-an.md](docs/draft/cau-truc-du-an.md); sửa một nơi thì sửa cả nơi kia.

Tài liệu mô tả từng thư mục, vai trò của từng tệp mã nguồn và luồng dữ liệu đi qua chúng. Định nghĩa toán học và kết quả
kiểm nghiệm nằm ở [problem-specification.md](docs/draft/problem-specification.md); schema của từng bảng nằm ở
[data-contract.md](docs/draft/data-contract.md); cách chạy nằm ở mục [Hướng dẫn vận hành](#hướng-dẫn-vận-hành).

### 1. Tổng quan

Hệ thống gồm ba module dữ liệu và tầng phục vụ, chạy theo thứ tự:

| Module | Thư mục | Công nghệ | Đầu ra |
| --- | --- | --- | --- |
| Fetcher: thu thập | `scripts-fetching/`, `helpers/` | Python, Playwright, pytrends | `data-raw/` |
| Cleaner: làm sạch sơ bộ | `src/admission_core/cleaner/` | Apache Spark 4 | `lakehouse/silver/`, `reports/clean_audit.json` |
| Modeler: dữ liệu | `src/admission_core/modeler/` (score_distribution, labels, trends, features, data) | Apache Spark 4 | `lakehouse/gold/`, `reports/modeler_audit.json` |
| Modeler: huấn luyện, đánh giá, phát hành | `src/admission_core/modeler/` (training, run), `release.py`, `probability.py` | LightGBM trên driver | `reports/evaluation.json`, `models/releases/` |
| BE, FE | `src/admission_core/` (inference, api), `frontend/` | HTTP thư viện chuẩn, Next.js 16 | API `/api/v1`, web tại cổng 3000 |

Cleaner và Modeler được điều khiển bởi một tệp cấu hình duy nhất, `config/pipeline.yaml`, qua lệnh `python -m admission_core`.

### 2. Cây thư mục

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

### 3. Package `src/admission_core`

#### 3.1 Vai trò từng tệp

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

#### 3.2 Phụ thuộc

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

#### 3.3 Luồng một lần chạy `python -m admission_core run`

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

### 4. Kiểm thử `test/`

| Tệp | Cần Spark | Nội dung |
| --- | --- | --- |
| `conftest.py` | — | Thêm `src` vào đường dẫn; fixture `spark`; `FakeConfig` |
| `test_cleaner.py` | một phần | Sửa lỗi mã hóa, chuẩn hóa môn, phân giải ngành, quy tắc điểm thi, quy tắc điểm chuẩn, tách Trends |
| `test_spark.py` | có | `rank_ge` khớp numpy (kể cả sai số dấu phẩy động); yoy bất biến với hệ số chuẩn hóa; phạm vi và nhãn trên cặp (dòng, tổ hợp); Gold chỉ dùng năm trước, khởi đầu lạnh, đặc trưng phổ điểm |
| `test_math.py` | không | Xác suất (raw, logit), phân tầng, CQR chuẩn hóa (không lật khoảng), bootstrap hai chiều trường × năm, mô hình không đặc trưng (lag-1), quy tắc nhận chung, khối đặc trưng tương quan, log loss từng chương trình, giao thức theo năm không học từ năm kiểm tra |
| `test_api.py` | không | Bản phát hành tổng hợp: tra phân vị, backtest, từ chối tổ hợp sai, phát hiện artifact bị sửa, endpoint HTTP |
| `test_docs_sync.py` | không | Hai bản `references.bib` của báo cáo và slide giống hệt nhau; mọi số trong báo cáo và slide (trừ ví dụ ghi *minh họa*, tọa độ hình vẽ) có trong đặc tả |

### 5. Giao diện `frontend/`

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

### 6. Tài liệu `docs/`

| Tệp | Đối tượng đọc | Nội dung |
| --- | --- | --- |
| [problem-specification.md](docs/draft/problem-specification.md) | mọi người | Bài toán, Fetcher/Cleaner/Modeler, kết quả kiểm nghiệm và hiệu chỉnh, điểm nghi vấn |
| [big-data-pipeline-specification.md](docs/draft/big-data-pipeline-specification.md) | người phát triển | Kiến trúc Spark, phép biến đổi, phục vụ |
| [data-contract.md](docs/draft/data-contract.md) | người phát triển | Schema nguồn, lakehouse, báo cáo, bản phát hành, API |
| [huong-dan-van-hanh.md](docs/draft/huong-dan-van-hanh.md) | người vận hành | Cài đặt, chạy, notebook, giao diện, sự cố |
| [docs/draft/cau-truc-du-an.md](docs/draft/cau-truc-du-an.md) | người mới | Bản đồ thư mục và mã nguồn |
| [side-problem-plan.md](docs/draft/side-problem-plan.md) | chủ dự án | Đề xuất xử lý các điểm nghi vấn ở mục 9.2 của đặc tả |
| [statistics-cheatsheet.md](docs/draft/statistics-cheatsheet.md) | người mới | Thuật ngữ và công thức thống kê |
| [../report/main-report/main.tex](docs/report/main-report/main.tex) | giảng viên, người đọc ngoài | Báo cáo dạng bài báo (IEEEtran, tiếng Anh, 6–8 trang), tóm tắt đặc tả; biên dịch bằng XeLaTeX |
| [../report/slide/main.tex](docs/report/slide/main.tex) | hội đồng | Slide thuyết trình (Beamer, tiếng Việt), 7 phần: Giới thiệu, Phát biểu bài toán, Kiến trúc hệ thống, Phân tích đặc trưng, Xây dựng mô hình, Kết luận, Tài liệu tham khảo; không trích dẫn trong nội dung, liệt kê toàn bộ `references.bib` ở cuối |
| [../report/project-summary/main.tex](docs/report/project-summary/main.tex) | giảng viên, hội đồng | Tóm tắt đề tài một trang A4 (13pt, tiếng Anh B1–B2): tên đề tài, bối cảnh sử dụng, khoảng trống nghiên cứu, phương pháp; số lấy từ đặc tả, khớp báo cáo và slide; biên dịch bằng XeLaTeX |
| [../report/main-report/references.bib](docs/report/main-report/references.bib), [../report/slide/references.bib](docs/report/slide/references.bib) | (báo cáo, slide) | Tệp BibTeX, hai bản giống hệt nhau (sửa một bản thì chép sang bản kia); mỗi tài liệu gọi `\bibliography{references}` với kiểu `IEEEtran`; `latexmkrc` cùng thư mục trỏ `BIBINPUTS` về thư mục nguồn để bibtex tìm thấy tệp khi biên dịch ra `-outdir` |
| [../references/CLAUDE.md](docs/references/CLAUDE.md) | người viết báo cáo, agent | Tóm tắt bốn tài liệu tham khảo (bản văn bản UTF-16 nằm cùng thư mục) và ánh xạ sang nội dung đề tài |
| decuong-KLTN.md | giảng viên | Đề cương khóa luận gốc (hiện không có trong repo) |

### 7. Tệp chưa đồng bộ

- `scripts-fetching/unit-scripts/get_topics.py` (Fetcher) còn đọc `data-cleaned/`, đầu ra của các script làm sạch pandas
  đã xóa. Thư mục `data-cleaned/` cũng không còn, nên script này không chạy được; cần chuyển sang đọc `lakehouse/silver/`
  khi thiết kế lại Fetcher.
- `.tours/new-joiner-get-trends.tour` mô tả mỗi lần gọi Google Trends chỉ một truy vấn, trong khi `get_trends.py` gọi theo lô
  5 truy vấn.
- `docs/decuong-KLTN.md` mô tả kiến trúc nhiều công nghệ (Pandas, DuckDB, Airflow) và lọc đặc trưng bằng ANOVA. Hệ thống hiện
  dùng Spark và chọn đặc trưng bằng kiểm định ngoài mẫu.
