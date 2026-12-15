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
Chạy sau `python -m admission_core clean`. Hai notebook đọc các bảng Silver và dùng bản tham chiếu
`scripts-processing/notebooks/prototype.py` (pandas/duckdb, cùng định nghĩa với Modeler):
- `feature-analysis.ipynb` → `reports/feature_analysis.json` (kiểm nghiệm từng đặc trưng; lần chạy gần nhất khoảng 82 giây);
- `model-training.ipynb` → `reports/model_training.json` (hiệu chỉnh mô hình, đọc kết quả của notebook trên; lần chạy gần
  nhất khoảng 148 giây).

Thời gian lấy từ `metadata.execution` của các ô trong notebook (từ ô đầu đến ô cuối).

Nội dung hai notebook được sinh từ `scripts-processing/notebooks/builders/` (sửa ở đó rồi sinh lại, không sửa tay notebook):

```powershell
python scripts-processing/notebooks/builders/build_feature_analysis.py
python scripts-processing/notebooks/builders/build_model_training.py
```

Chạy (từng notebook một, không chạy song song với `train`: các tiến trình tranh CPU và chậm đi nhiều lần):

```powershell
python -m ipykernel install --sys-prefix --name admission-venv
$env:JUPYTER_PATH = "$PWD\.venv\share\jupyter"
jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.kernel_name=admission-venv `
  scripts-processing/notebooks/feature-analysis.ipynb scripts-processing/notebooks/model-training.ipynb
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

## 7. Sự cố thường gặp

| Hiện tượng | Nguyên nhân và cách xử lý |
| --- | --- |
| `HADOOP_HOME and hadoop.home.dir are unset` | Chưa có `tools/hadoop-bare-naked-local-fs-0.1.0.jar`. Chạy `scripts/setup_windows.ps1` |
| `Py4JError ... getConfs does not exist` | `SPARK_HOME` trỏ tới bản Spark khác. Chạy qua `admission_core` (tự sửa), hoặc bỏ biến môi trường đó |
| `PySpark does not yet fully support pandas >= 3` | Cài `pandas<3` theo `requirements.txt` |
| `/health` trả `ready: false` | Chưa chạy `train`, hoặc `manifest.json` không khớp (artifact bị sửa). Chạy lại `train` |
| Kernel notebook không thấy `duckdb` | Kernel mặc định là Python toàn cục. Dùng kernel `admission-venv` như Mục 4 |
