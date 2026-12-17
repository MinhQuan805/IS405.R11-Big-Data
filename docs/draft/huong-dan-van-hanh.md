# Hướng dẫn vận hành

## 1. Yêu cầu
- Python 3.11, Java 17 trở lên (`java -version`), Node.js 20 trở lên (cho giao diện).
- Dữ liệu thô (đầu ra của Fetcher) đặt đúng các đường dẫn `raw_*` trong `config/pipeline.yaml`, mục `paths` (`data-raw/…`).

## 2. Cài đặt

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

## 3. Chạy pipeline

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

## 4. Notebook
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

## 5. Giao diện web

```powershell
cd frontend
npm install
# mặc định gọi http://127.0.0.1:8000/api/v1; đổi bằng biến môi trường
$env:NEXT_PUBLIC_API_URL = "http://127.0.0.1:8000/api/v1"
npm run dev      # http://localhost:3000
```

Giao diện không có dữ liệu dự phòng. Khi API chưa chạy, các module hiển thị thông báo lỗi kết nối.

## 6. Kiểm thử

```powershell
python -m pytest                 # toàn bộ (khoảng 2 phút, khởi động Spark cục bộ)
python -m pytest -m "not spark"  # chỉ phần không cần Java
```

## 7. Xuất mã nguồn

```bash
bash scripts/export_source.sh <đường-dẫn-zip>
```

Nén các tệp git theo dõi và tệp mới chưa bị `.gitignore` loại, bỏ dữ liệu (`data-raw/`, `lakehouse/`, `models/releases/`,
`*.parquet`), mọi `CLAUDE.md`, `docs/references/` và `.claude/`. Cần `git` và `python` trên PATH.

## 8. Sự cố thường gặp

| Hiện tượng | Nguyên nhân và cách xử lý |
| --- | --- |
| `HADOOP_HOME and hadoop.home.dir are unset` | Chưa có `tools/hadoop-bare-naked-local-fs-0.1.0.jar`. Chạy `scripts/setup_windows.ps1` |
| `Py4JError ... getConfs does not exist` | `SPARK_HOME` trỏ tới bản Spark khác. Chạy qua `admission_core` (tự sửa), hoặc bỏ biến môi trường đó |
| `PySpark does not yet fully support pandas >= 3` | Cài `pandas<3` theo `requirements.txt` |
| `/health` trả `ready: false` | Chưa chạy `train`, hoặc `manifest.json` không khớp (artifact bị sửa). Chạy lại `train` |
| Kernel notebook không thấy `duckdb` | Builder chạy bằng Python toàn cục. Chạy builder bằng `.venv\Scripts\python.exe` (kernel `python3` của `.venv`) như Mục 4 |
