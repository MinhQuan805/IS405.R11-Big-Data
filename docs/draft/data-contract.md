# Hợp đồng dữ liệu (schema 5.2, `SCHEMA_VERSION` trong `contracts.py`)

Tài liệu định nghĩa schema và bất biến của mọi bảng do pipeline sinh ra, của bản phát hành mô hình và của API.
Hằng số dùng chung nằm trong [src/admission_core/contracts.py](../../src/admission_core/contracts.py).
Kiểm thử tự động cho các bất biến nằm trong [test/](../../test/).

## 1. Nguồn đầu vào (đầu ra của Fetcher)

Hợp đồng đầu vào của Cleaner: [problem-specification.md](problem-specification.md) mục 3 (khóa `paths.raw_*`).

Môn của các tổ hợp (`BLOCK_SUBJECTS`): A00 Toán-Lý-Hóa, A01 Toán-Lý-Anh, A02 Toán-Lý-Sinh, B00 Toán-Hóa-Sinh,
C00 Văn-Sử-Địa, C01 Văn-Toán-Lý, D01 Toán-Văn-Anh, D07 Toán-Hóa-Anh.
Điểm "Anh" là điểm thi ngoại ngữ, không phân biệt mã ngôn ngữ.

## 2. Lakehouse (Spark, Parquet nén Snappy)

### 2.1 Silver (Cleaner)

| Bảng | Khóa / hạt | Cột chính |
| --- | --- | --- |
| `exam_scores` | một thí sinh | `score_year`, `exam_round`, `program` (CT2006/CT2018), `exam_area_code` (chuỗi), `foreign_language_code`, 13 cột môn (null khi không thi hoặc ngoài [0, 10]) |
| `cutoff_scores` | `row_id` | trường (`school_*`, `province_*`), `score_code`, `score_name`, `score_admission_name`, `score_year`, `score_mark`, `score_blocks` (gốc), `blocks_listed` (mảng mã đã chuẩn hóa), `weighted_subject`, `score_introtext`, `major_name`, `major_group_name`, `major_mapping_method`, `clean_issue` |
| `majors` | ngành | `major_name`, `major_group_name`, `score_codes` (mảng) |
| `score_blocks` | `code` | mã tổ hợp và tên môn đã chuẩn hóa |
| `trend_queries`, `trend_keywords`, `trend_timeline`, `trend_regions`, `trend_related_queries` | xem đặc tả mục 4.4 | `trend_keywords.topic_is_school`; `trend_timeline (query_id, date, year, month, interest)` |

`clean_issue` ∈ {`missing_required_field`, `invalid_year`, `non_positive_mark`, `duplicate_row`}, null nghĩa là hợp lệ.
Cleaner **không** áp phạm vi bài toán.

### 2.2 `gold/score_distribution`
Khóa duy nhất `(score_year, block, score_value)`.

| Cột | Kiểu | Ý nghĩa |
| --- | --- | --- |
| `score_year` | int | 2016..2025 |
| `block` | string | mã tổ hợp |
| `score_value` | double | tổng điểm làm tròn 2 chữ số, trong [0, 30] |
| `candidate_count` | long | số thí sinh có đúng mức điểm này, > 0 |
| `candidates_below` | long | $\#\{\text{score} < \text{score\_value}\}$ |
| `total_candidates` | long | $\text{total\_candidates}$ của (năm, tổ hợp) |
| `cdf_le` | double | $\#\{\text{score} \le \text{score\_value}\}/\text{total\_candidates}$, tăng ngặt và kết thúc bằng 1 |
| `rank_ge` | double | $1 - \text{candidates\_below}/\text{total\_candidates} = 1 - \text{CDF}(\text{score\_value}^-)$ |

`gold/exam_population`: `(score_year, program, block, count)`, số thí sinh có đủ ba môn.

### 2.3 `gold/cutoff_scope`
Các dòng hợp lệ của `silver/cutoff_scores` thêm `blocks` (tổ hợp được hỗ trợ) và `scope_reason` theo thứ tự
`other_admission_method` → `non_university` → `forecast_year` → `outside_study_years` → `cutoff_outside_0_30` →
`no_supported_block` (→ `weighted_subject` khi `modeler.exclude_weighted_subject = true`). Null nghĩa là trong phạm vi.

### 2.4 `gold/programs`
Khóa duy nhất `(school_id, score_code, score_year)`.

| Cột | Ý nghĩa |
| --- | --- |
| `cutoff_rank` | nhãn: trung bình `rank_ge` trên mọi cặp (dòng điểm chuẩn, tổ hợp được hỗ trợ), trong [0, 1] |
| `cutoff_mean`, `cutoff_rows` | trung bình điểm chuẩn thô trên các dòng; số dòng |
| `blocks` | hợp các tổ hợp được hỗ trợ (đã sắp xếp) |
| `weighted_subject` | 1 nếu có dòng mang cờ môn hệ số (chỉ để kiểm toán, không là đặc trưng) |
| `school_name`, `program_name`, `province_name` | theo dòng có `row_id` nhỏ nhất |
| `major_name`, `major_group_name` | chỉ có giá trị khi mọi dòng cùng một ngành (và một nhóm ngành) |

### 2.5 `gold/trends_yoy`
`(keyword_type, keyword, year, topic_is_school, window_sum, previous_sum, yoy)`.
`window_sum` là tổng tháng `window_start_month`..`window_end_month`;
`yoy = ln((window_sum + smoothing)/(previous_sum + smoothing))`, null khi năm trước khuyết hoặc cả hai năm bằng 0.

### 2.6 `gold/program_features`
Khóa duy nhất `(school_id, score_code, score_year)` với `score_year` từ `first_training_year` đến `forecast_year`.
Chỉ gồm chương trình-năm trong phạm vi mô hình (`model_scope`): có nhãn năm `year-1` và `prog_history_years >=
scope.min_history_years`. Dòng năm dự báo có `cutoff_rank = null`, sao chép danh sách chương trình năm cuối và
`offering_carried_forward = 1`. Định danh `school_name`, `program_name`, `province_name`, `major_name`, `major_group_name`,
`blocks` lấy từ bản ghi năm `year-1` của chương trình (`LATEST_ATTRIBUTES`).
Cột: định danh, `cutoff_rank`, `cutoff_mean`, `prog_lag1`, `cutoff_lag1`, `prog_history_years`, `score_prior_proxy_cdf` và 38 đặc trưng của `FEATURE_SOURCES`
([modeler/features.py](../../src/admission_core/modeler/features.py)); định nghĩa ở đặc tả mục 5.1–5.4.

**Bất biến thời gian:** mọi đặc trưng dựa trên nhãn chỉ dùng `cutoff_rank` của năm $\le \text{year}-1$. Thông tin năm
$\text{year}$ chỉ gồm phổ điểm năm $\text{year}$ và Trends tháng 1–6; không dùng dữ liệu đề án năm $\text{year}$. Năm chưa có
phổ điểm dùng phổ điểm gần nhất và có `score_prior_proxy_cdf = 1`.

**Giá trị khuyết** để `null`, trừ `prog_prior` và `cutoff_lag1` (không bao giờ khuyết; `validate_gold` kiểm tra). Mọi cột số thực được làm tròn 10 chữ số thập phân (`GOLD_DECIMALS`).

## 3. Báo cáo

| Tệp | Nội dung |
| --- | --- |
| `reports/clean_audit.json` | Cleaner: số dòng đọc, theo `clean_issue`, sửa mã hóa, phân giải ngành, số dòng các bảng Silver |
| `reports/modeler_audit.json` | Modeler: số mốc phổ điểm, số cặp thí sinh-tổ hợp theo năm, số dòng theo `scope_reason`, số chương trình-năm có nhãn, số dòng Gold theo năm |
| `reports/feature_analysis.json` | Notebook `feature-analysis` (không thuộc pipeline): mô tả đặc trưng, PACF, kiểm nghiệm dòng hệ số (đặc tả mục 5) |
| `reports/spec_verification.json` | `scripts-processing/verify_spec_numbers.py`: số kiểm chứng cho tài liệu; `lịch sử (bản phát hành cũ)` kiểm lại số của các bản phát hành 5.2–5.4 còn lưu; với `--with-model` thêm K-fold (mục 6.1), đối chiếu năm dự báo (mục 6.6) và các khóa `lịch sử 5.4 ...`, `lịch sử 5.1 ...` dựng lại số lịch sử (đặc tả mục 10, bản 5.6) |
| `reports/evaluation.json` | Giao thức; chuỗi quyết định: `feature_selection` (`steps`: mỗi vòng có ứng viên tốt nhất, mức lợi, CI, `seed_check`, `candidates`; `groups`), `tuning` (`accepted`, `gain`, `ci_low`, `ci_high`, `best`, `trials`), `distribution` (`development`, `vs_lag1`, `accepted`), `decisions` (sổ quyết định), `ablation`, `predictor` (`lightgbm` hoặc `lag1`), `protocol.bootstrap` (bootstrap hai chiều theo trường và năm, D23); chỉ số năm phát triển và holdout (`rmse_gain_bootstrap` có `years`); bản phát hành |
| `reports/out_of_time_predictions.parquet` | Dự báo ngoài mẫu từng chương trình-năm: `mu` (thang `cutoff_rank`), `mu_space`, `y_space`, `q10..q90` (không gian mô hình), `lo`, `hi` (thang `cutoff_rank`), `sigma_*` |

## 4. Bản phát hành mô hình

Mỗi lần huấn luyện tạo thư mục mới, bất biến: `models/releases/<YYYYMMDD-HHMMSS-xxxxxx>/`.
`models/current.json` trỏ tới bản đang dùng và được ghi thay thế nguyên tử bằng `os.replace`.

| Tệp | Nội dung |
| --- | --- |
| `metadata.json` | `predictor` (`lightgbm`, hoặc `lag1` khi không có đặc trưng; mô hình hằng số lưu trong `model_files` dạng `{"constant": giá trị}`), `target` (phần thay đổi so với lag-1), `features`, `params`, `distribution.space` (`raw`/`logit`), `distribution.sigma_method`, `conformal_q` (mức nới CQR tính bằng tỷ lệ độ rộng khoảng thô, D22), `holdout_summary` (kèm `backtest_years`), `cdf_years`, `forecast_year` |
| `lightgbm_*.txt` | Mô hình LightGBM dạng văn bản (không dùng pickle); chỉ có khi `predictor = lightgbm`. Bản `lag1` hiện tại không có tệp này: các mô hình là hằng số trong `model_files` |
| `forecast.parquet` | Mỗi chương trình năm dự báo: `mu`, `dist_mu`, `dist_sigma`, `q10..q90`, `lo`, `hi` (thang `cutoff_rank`), cờ |
| `backtest.parquet` | Lịch sử dự báo: dự báo ngoài mẫu của mọi năm (mỗi năm chỉ học từ các năm trước) kèm `cutoff_rank`, `cutoff_mean` thực tế; `holdout` đánh dấu năm holdout |
| `score_distribution.parquet` | Bản sao `gold/score_distribution` để tra phân vị khi phục vụ |
| `trends_yoy.parquet` | Bản sao `gold/trends_yoy` (giao diện Trends) |
| `cutoff_history.parquet` | Lịch sử điểm chuẩn từ `gold/programs`: `school_id`, `score_code`, `score_year`, `cutoff_mean`, `cutoff_rank`, `cutoff_rows`, `blocks` (luôn hiển thị kèm dự báo) |
| `manifest.json` | SHA-256 mọi tệp. API từ chối nạp nếu có tệp sai checksum |

Xác suất khi phục vụ: $\text{probability} = \Phi\big((\text{dist\_mu} - \text{transform}(\text{student\_rank}))/\text{dist\_sigma}\big)$ với $\text{transform}$ là đồng nhất (`raw`) hoặc logit (`logit`).

## 5. API (`/api/v1`)

| Phương thức | Đường dẫn | Mô tả |
| --- | --- | --- |
| GET | `/health` | `{ready, error}` |
| GET | `/model` | `metadata.json` của bản đang phục vụ |
| GET | `/evaluation` | `reports/evaluation.json` và `reports/modeler_audit.json` |
| GET | `/schools` | Danh sách trường của năm dự báo |
| GET | `/programs?school_id=&q=&mode=forecast\|backtest&year=&limit=` | Chương trình kèm `mu`, `lo`, `hi` |
| GET | `/cdf?year=&block=` | 241 điểm của `rank_ge(score_value)` trên [0, 30] |
| GET | `/trends/keywords?type=` | Từ khóa theo loại |
| GET | `/trends?type=&keyword=` | Chuỗi `window_sum`, `yoy` theo năm |
| POST | `/predict` | Một dự báo |
| POST | `/predict/batch` | `{items: [...]}`, tối đa 300 |

Body `/predict`:

```json
{"school_id": "BKA", "score_code": "IT1", "block": "A00", "total_score": 27.5,
 "mode": "forecast", "cdf_year": 2025}
```

- `total_score` có thể thay bằng `rank` ∈ [0, 1].
- `mode = "backtest"` cần thêm `year` thuộc các năm có dự báo ngoài mẫu (`holdout_summary.backtest_years`).

Kết quả gồm:
- `student_rank {rank_ge, cdf_year, basis}`, với `basis` ∈ {`same_year_cdf`, `proxy_cdf_<năm>`, `user_supplied_rank`};
- `cutoff_percentile_forecast {mu, median, interval_80, distribution}`;
- `cutoff_score_forecast {cdf_year, from_proxy_cdf, median, interval_80}`: dự báo đổi ra điểm trên phổ điểm `cdf_year`;
- `cutoff_history [{score_year, cutoff_mean, cutoff_rank, cutoff_rows, blocks}]`: điểm chuẩn các năm trước năm dự báo;
- `prediction_history [{year, holdout, predicted_rank, interval_80, predicted_score, interval_80_score, actual_rank,
  actual_cutoff_mean, inside_interval}]`: dự báo ngoài mẫu của mô hình cho các năm trước, điểm quy trên phổ điểm cùng năm
  của tổ hợp được hỏi (`null` khi thiếu phổ điểm);
- `probability`, `tier` (`safe` khi ≥ 0,91, `competitive` trong [0,31; 0,91), `risky` dưới 0,31; D24), `scenario`, `flags`;
- `actual` (chỉ ở chế độ backtest).

Mã lỗi:
- 400: request sai định dạng;
- 404: không có chương trình;
- 422: chương trình không xét tổ hợp, hoặc không có phổ điểm của (năm, tổ hợp) để tính phân vị thí sinh;
- 503: chưa nạp được bản phát hành.
