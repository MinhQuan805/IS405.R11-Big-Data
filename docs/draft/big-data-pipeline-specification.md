# Đặc tả kỹ thuật hệ thống (Apache Spark)

Định nghĩa bài toán, quy tắc dữ liệu và kết quả kiểm nghiệm nằm ở [problem-specification.md](problem-specification.md).
Tài liệu này mô tả cách các quy tắc đó được cài đặt.

## 1. Nguyên tắc kiến trúc
- **Một cài đặt duy nhất trên Apache Spark 4** cho mọi xử lý dữ liệu: điểm từng thí sinh (khoảng 9,6 triệu dòng, 31 triệu cặp
  thí sinh–tổ hợp), điểm chuẩn, Google Trends và bảng đặc trưng. Không có lớp trừu tượng hay backend thay thế.
- **Ba module dữ liệu theo trách nhiệm:** Fetcher (thu thập, ngoài Spark) → Cleaner (tính hợp lệ, `lakehouse/silver/`) →
  Modeler (phạm vi bài toán, nhãn, đặc trưng ở `lakehouse/gold/`; huấn luyện và phát hành).
- **Huấn luyện trên driver.** Bảng đặc trưng Gold `program_features` có 26.675 dòng (`modeler_audit.json`, `gold_by_year`) nên LightGBM chạy trên pandas sau khi Spark ghi Parquet. Spark
  MLlib không có hàm mất mát phân vị.
- **Phục vụ không phụ thuộc Spark.** Dự báo năm dự báo được tính sẵn lúc phát hành; API chỉ tra phổ điểm và áp công thức xác
  suất.
- **Một cài đặt.** Không có bản tham chiếu song song: notebook trong `scripts-processing/notebooks/` và
  [verify_spec_numbers.py](../../scripts-processing/verify_spec_numbers.py) chỉ đọc lakehouse và gọi hàm của `admission_core`.
- **Cấu hình duy nhất:** [config/pipeline.yaml](../../config/pipeline.yaml).

## 2. Luồng dữ liệu

```mermaid
graph TD
  RAW[(data-raw/)] --> CL[cleaner/<br/>clean_issue, tổ hợp, cờ môn hệ số, ngành, trends.json]
  CL --> SIL[(silver/exam_scores, cutoff_scores,<br/>majors, score_blocks, trend_*)]
  SIL --> SD[modeler/score_distribution.py<br/>tổng điểm tổ hợp, phổ điểm]
  SIL --> LB[modeler/labels.py<br/>scope_reason, cutoff_rank]
  SD --> LB
  SIL --> TR[modeler/trends.py<br/>window_sum, yoy]
  SD --> FE[modeler/features.py<br/>38 đặc trưng ứng viên]
  LB --> FE
  TR --> FE
  FE --> G[(gold/program_features)]
  G --> TRN[modeler/training.py + run.py<br/>chọn đặc trưng, tinh chỉnh, kiểm định theo năm, CQR, chọn phân phối]
  TRN --> REP[(reports/)]
  TRN --> REL[(models/releases/&lt;version&gt;)]
  REL --> API[api.py + inference.py]
  API --> WEB[frontend Next.js]
```

## 3. Cleaner (`python -m admission_core clean`)
- **Điểm thi:** đọc hai nguồn, bỏ đợt trùng, `score_year = 2000 + substring(Nam, 1, 2)`, điểm môn ngoài $[0, 10]$ thành null,
  bỏ thí sinh không có môn nào.
- **Điểm chuẩn:** `clean_issue` gán bằng chuỗi `when` theo thứ tự; trùng lặp tìm bằng `row_number` trên cửa sổ theo khóa trùng.
  Tên phương thức hỏng mã hóa sửa bằng `DataFrame.replace` với bảng sửa dựng trên driver. Tổ hợp tách theo `[;,]` và sửa lỗi gõ
  chỉ khi mã đã sửa có trong danh mục. Phân giải ngành: tập `(score_code, score_name)` khác nhau thu về driver, áp
  `resolve_major`, rồi join lại.
- **Trends:** đọc `trends.json` bằng schema tường minh rồi `explode` thành năm bảng.

## 4. Modeler: dữ liệu (`python -m admission_core data`)

### 4.1 Phổ điểm
Với mỗi tổ hợp, chọn thí sinh có đủ ba môn và tính `round(a + b + c, 2)`; hợp tám tổ hợp bằng `unionByName`.
`groupBy(score_year, block, score_value).count()`, rồi cửa sổ `partitionBy(score_year, block).orderBy(score_value)` cho tổng
tích lũy, từ đó `cdf_le` và `rank_ge = 1 − candidates_below / total_candidates`.

### 4.2 Tra phân vị phân tán (`rank_lookup`)
Không join theo khoảng. Mốc phổ điểm và câu truy vấn được hợp lại, sắp theo `(score, kind)` với truy vấn đứng trước mốc cùng
mức điểm. `last(cum_le, ignorenulls)` trên cửa sổ tích lũy cho ra $\#\{\text{score} < \text{score\_value}\}$. Mức truy vấn được
làm tròn 9 chữ số thập phân, để trung bình điểm chuẩn như `24.050000000000004` tra đúng mốc 24,05. Phép này dùng cho nhãn,
`score_prior` và `score_density_at_prior`.

### 4.3 Phạm vi và nhãn
- `scope_reason` gán bằng chuỗi `when` theo `SCOPE_ORDER`; `blocks = array_sort(array_intersect(blocks_listed, tám tổ hợp))`.
- Mỗi cặp (dòng, tổ hợp) có `query_id = row_id·16 + vị trí tổ hợp`; nhãn là `avg(rank_ge)` theo chương trình-năm.
- Tên trường, chương trình, tỉnh lấy theo dòng có `row_id` nhỏ nhất (`min_by`); ngành chỉ gán khi `collect_set` có đúng một
  phần tử.

### 4.4 Gold
- Trễ chương trình: join với chính bảng nhãn sau khi dịch `score_year + lag`.
- Thống kê nhóm (trường, ngành, nhóm ngành, toàn quốc) tính trên năm $\text{year}-1$ (và $\text{year}-2$ cho `*_change_lag12`),
  rồi dịch năm trước khi join, nên thông tin năm $\text{year}$ không thể lọt vào đặc trưng dựa trên nhãn.
- Đặc trưng phổ điểm: `posexplode(blocks)`, ba câu truy vấn mỗi tổ hợp (điểm chuẩn năm trước, −0,5, +0,5), trung bình có điều
  kiện theo loại truy vấn.
- Trends: left join theo tên trường, ngành, nhóm ngành và năm.
- Cuối cùng mọi cột số thực được làm tròn 10 chữ số thập phân: thứ tự cộng của Spark khác pandas (lệch ~1e-15), và lệch
  đó đủ làm đổi ngưỡng chia của LightGBM.

Kết quả ghi `reports/modeler_audit.json`. Thời gian của lần chạy gần nhất (`local[4]`): Cleaner 70,9 giây (`clean_audit.json`, `seconds`), Modeler dữ liệu
61,0 giây (`modeler_audit.json`, `seconds`), huấn luyện và phát hành 323,6 giây (`evaluation.json`, `seconds`).

## 5. Modeler: huấn luyện (`python -m admission_core train`)
0. Gold sắp theo `(school_id, score_code, score_year)`; mỗi mô hình là `SeedEnsemble` của `model.seeds`, học phần thay đổi
   so với lag-1 $g(\text{cutoff\_rank}) - g(\text{prog\_prior})$ trong không gian $g$ của nó (`predict_model` cộng lại
   $g(\text{prog\_prior})$).
Bước 1, 2 và 4 là chuỗi quyết định với một quy tắc nhận chung (`accept`, đặc tả D21): xuất phát từ mốc lag-1 (`NoChange`),
ứng viên được nhận chỉ khi cận dưới CI 95% (bootstrap hai chiều theo trường và năm, `cluster_bootstrap`, D23) của mức lợi so với trạng thái
hiện tại > 0 trên năm phát triển, và ở bước có huấn luyện lại còn phải đạt với từng bộ seed `model.check_seeds`.

1. `forward_feature_selection`: chọn tiến dần từ lag-1; ứng viên là cả bể `CANDIDATE_FEATURES` và các khối đặc trưng có
   |Spearman| > `model.group_threshold` (`correlated_groups`).
2. `tune`: lưới `num_leaves × min_child_samples × n_estimators`; chọn bộ đơn giản nhất trong một sai số chuẩn của bộ tốt nhất (D26); bộ này chỉ thay `model.params` khi được nhận.
   Ablation: bỏ từng thay đổi đã nhận khỏi mô hình cuối.
3. Dự báo ngoài mẫu mọi năm trong hai không gian `raw` và `logit`, có hồi quy phân vị và CQR chuẩn hóa theo độ rộng khoảng
   (`cqr_scores`, `conformal_bounds`, D22; khoảng không thể bị lật).
4. Phương án tốt nhất trong {raw, logit} × {interval, residual} theo log loss trên các năm phát triển, nhận khi hơn phân phối
   của mốc lag-1 (log loss từng chương trình, `row_log_loss`).
5. Đánh giá holdout một lần (chỉ báo cáo, so với mốc lag-1).
6. Học lại trên mọi năm có nhãn, tính dự báo năm dự báo và phát hành kết quả của chuỗi quyết định, kèm dự báo ngoài mẫu mọi
   năm làm lịch sử dự báo. Bước 1 không nhận đặc trưng nào thì phát hành mốc lag-1 (`fit_model` trả `NoChange`; mô hình phân vị là hằng số phân vị
   thực nghiệm của phần thay đổi; `metadata.json` ghi `predictor` = `lag1`); bước 4 không nhận thì dùng phân phối raw/interval
   của mốc lag-1.

## 6. Phục vụ
- `Predictor` kiểm tra `manifest.json` trước khi nạp. Phổ điểm được giữ dạng mảng numpy theo (năm, tổ hợp) để tìm kiếm nhị phân.
- Năm dự báo chưa có phổ điểm, nên phân vị thí sinh được tính trên phổ điểm gần nhất và có cờ `rank_from_proxy_cdf`.
- Chế độ `backtest` dùng dự báo ngoài mẫu các năm holdout với phổ điểm đúng năm, và trả kèm `cutoff_rank` thực tế.
- `api.py` dùng `ThreadingHTTPServer` của thư viện chuẩn và bật CORS. Giới hạn request 256 KB, batch tối đa 300 phần tử.

## 7. Kiểm thử
`python -m pytest`; nhóm `-m spark` cần Java 17+. Danh sách tệp ở [cau-truc-du-an.md](cau-truc-du-an.md) mục 4.
