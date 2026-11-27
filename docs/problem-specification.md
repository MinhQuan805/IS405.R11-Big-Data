# Đặc tả bài toán: Khung mô hình ước lượng xác suất trúng tuyển đại học dựa trên phân vị

Tài liệu định nghĩa bài toán, kiến trúc ba module (Fetcher, Cleaner, Modeler), mô hình toán và nguyên tắc kiểm định.
Phiên bản 5.0 tổ chức lại theo trách nhiệm hệ thống thay cho bốn "module toán" của bản 4.0; danh sách thay đổi ở mục 10; các quyết định đã thực hiện và điểm nghi vấn ở mục 9.

**Nguyên tắc:** dữ liệu và cơ sở toán học là căn cứ quyết định. Mọi giả định phải kiểm tra được trên dữ liệu. Mọi lựa chọn
đặc trưng, siêu tham số và ngưỡng đều được quyết định bằng kiểm định ngoài mẫu theo thời gian. Mọi con số trong tài liệu
lấy từ kết quả chạy thật: `reports/clean_audit.json` (Cleaner), `scripts-processing/notebooks/feature-analysis.ipynb` →
`reports/feature_analysis.json` và `scripts-processing/notebooks/model-training.ipynb` → `reports/model_training.json`.

## 0. Thuật ngữ và ký hiệu

- **Biến mục tiêu (target):** giá trị mô hình học để dự đoán. Giá trị quan sát được gọi là *ground truth*.
- **Đầu ra (output):** giá trị mô hình sinh ra, ký hiệu có dấu mũ, ví dụ $\widehat{\text{quantile}}$.
- **Ngoài mẫu theo thời gian (out-of-time):** dự báo năm $\text{year}$ bằng mô hình chỉ học từ dữ liệu có trước năm $\text{year}$.
- **Năm phát triển, năm holdout:** năm dùng để ra mọi quyết định, và năm chỉ dùng một lần cho đánh giá cuối (mục 6).

**Hệ thống ký hiệu.** Mọi chỉ số và đại lượng đều ghi bằng tên đầy đủ, không dùng chữ cái viết tắt. Cột tương ứng trong code
được ghi kèm khi có.

| Ký hiệu | Ý nghĩa | Cột / khóa trong code |
| --- | --- | --- |
| $\text{student}$ | một thí sinh | |
| $\text{program}$ | một chương trình đào tạo của một trường | `(school_id, score_code)` |
| $\text{block}$ | một tổ hợp xét tuyển (A00, D01, …) | `block` |
| $\text{subject}$ | một môn thi | `BLOCK_SUBJECTS` |
| $\text{year}$ | năm tuyển sinh; $\text{year}-1$ là năm trước đó | `score_year`, `year` |
| $\text{month}$ | tháng trong năm | `month` |
| $\text{entity}$ | một thực thể có chuỗi Google Trends: trường, ngành hoặc nhóm ngành | `(keyword_type, keyword)` |
| $\text{school}$, $\text{major}$, $\text{group}$ | trường, ngành, nhóm ngành của một chương trình | `school_name`, `major_name`, `major_group_name` |
| $\text{Blocks}_{\text{program},\text{year}}$ | tập tổ hợp được hỗ trợ của chương trình năm $\text{year}$ | `blocks` |
| $\text{subject\_score}_{\text{student},\text{subject}}$ | điểm một môn của thí sinh | cột môn của `silver/exam_scores` |
| $\text{score}_{\text{student},\text{block},\text{year}}$ | tổng điểm ba môn của tổ hợp, trong $[0, 30]$ | `total_score` (API) |
| $\text{score\_value}$ | một mức điểm bất kỳ trên thang $[0, 30]$ | `score_value` |
| $\text{cutoff\_row}$, $\text{CutoffRows}_{\text{program},\text{year}}$ | một dòng điểm chuẩn công bố, và tập các dòng của chương trình | dòng của `silver/cutoff_scores` |
| $\text{cutoff}_{\text{cutoff\_row}}$ | mức điểm chuẩn của một dòng | `score_mark` |
| $\text{Blocks}_{\text{cutoff\_row}}$ | tổ hợp được hỗ trợ trong danh sách của một dòng điểm chuẩn | `blocks_listed` |
| $\text{CutoffPairs}_{\text{program},\text{year}}$ | tập cặp (dòng điểm chuẩn, tổ hợp) dùng để tính nhãn | |
| $\text{total\_candidates}_{\text{block},\text{year}}$ | số thí sinh có đủ ba môn của tổ hợp | `total_candidates` |
| $\text{CDF}_{\text{block},\text{year}}$ | hàm phân phối tích lũy của tổng điểm | `cdf_le` |
| $\text{rank}_{\text{block},\text{year}}$ | tỷ lệ thí sinh đạt ít nhất một mức điểm | `rank_ge` |
| $\text{student\_rank}_{\text{student},\text{block},\text{year}}$ | phân vị của thí sinh | `student_rank.rank_ge` |
| $\text{cutoff\_rank}_{\text{program},\text{year}}$ | phân vị điểm chuẩn, biến mục tiêu của Modeler | `cutoff_rank` |
| $\text{interest}_{\text{entity},\text{month}}$ | chỉ số Google Trends quan sát được (0..100) | `interest` |
| $\text{true\_interest}_{\text{entity},\text{month}}$ | mức quan tâm thật, không quan sát được | |
| $\text{scale}_{\text{entity}}$ | hằng số chuẩn hóa chưa biết của chuỗi | |
| $\text{Window}_{\text{year}}$ | cửa sổ nowcasting (tập tháng) | `window_start_month`..`window_end_month` |
| $\text{window\_sum}_{\text{entity},\text{year}}$ | tổng chỉ số Trends trong cửa sổ | `window_sum` |
| $\text{smoothing}$ | hằng số cộng khi tính log tăng trưởng | `trends.smoothing` |
| $\text{yoy}_{\text{entity},\text{year}}$ | log tăng trưởng cùng kỳ (year-over-year) | `yoy` |
| $\mathbf{features}_{\text{program},\text{year}}$ | vector đặc trưng của mô hình | `metadata.features` |
| $\mu_{\text{program},\text{year}}$, $\sigma_{\text{program},\text{year}}$ | trung bình và độ lệch chuẩn của phân phối dự báo | `dist_mu`, `dist_sigma` |
| $\widehat{\text{quantile}}_{0.1}, \widehat{\text{quantile}}_{0.5}, \widehat{\text{quantile}}_{0.9}$ | dự báo phân vị mức 10%, 50%, 90% | `q10`, `q50`, `q90` |
| $\text{lower}$, $\text{upper}$ | cận dưới và cận trên của khoảng 80% đã hiệu chỉnh | `lo`, `hi` |
| $\text{probability}_{\text{student},\text{program},\text{year}}$ | xác suất trúng tuyển | `probability` |
| $\text{proxy\_admitted}$ | nhãn đỗ/trượt thay thế dùng để hậu kiểm | |
| $\Phi$ | hàm phân phối tích lũy của phân phối chuẩn tắc | |

## 1. Định nghĩa bài toán

Cho thí sinh $\text{student}$ có điểm thi $\text{score}_{\text{student},\text{block},\text{year}}$ theo tổ hợp $\text{block}$ tại
kỳ thi tốt nghiệp THPT năm $\text{year}$. Bài toán ước lượng xác suất thí sinh trúng tuyển vào chương trình $\text{program}$:

$$\text{probability}_{\text{student},\text{program},\text{year}} =
\mathbb{P}\left(\text{score}_{\text{student},\text{block},\text{year}} \ge \text{cutoff}_{\text{program},\text{year}}\right)$$

Điểm thô của các năm không so sánh được vì độ khó đề thay đổi. Bài toán vì thế được giải trên **thang phân vị**: dự báo phân
phối của phân vị điểm chuẩn $\text{cutoff\_rank}_{\text{program},\text{year}}$ rồi so với phân vị của thí sinh.

**Phạm vi:**
- Chỉ xét phương thức `Điểm thi THPT`, trường có loại hình `Đại học`, điểm chuẩn thang 30 trong $[0, 30]$, không có môn
  nhân hệ số (mục 5.2).
- Nhãn từ 2016 đến 2025. Năm 2016 chỉ làm nguồn cho đặc trưng trễ; năm có nhãn để huấn luyện bắt đầu từ 2017.
- Tám tổ hợp có đủ điểm môn trong cả hai nguồn phổ điểm: A00, A01, A02, B00, C00, C01, D01, D07.
- **Thời điểm dự báo:** sau khi Bộ GD&ĐT công bố điểm thi (tháng 7), trước khi các trường công bố điểm chuẩn (tháng 8).
  Đây là lúc thí sinh điều chỉnh nguyện vọng.
- **Ngoài phạm vi** (chưa có dữ liệu để cài đặt hay kiểm chứng): chế độ dự báo trước tháng 7, CDF tiên nghiệm từ đề thi thử,
  phương sai thay đổi theo tháng, và các phương thức xét tuyển khác.

## 2. Kiến trúc

```mermaid
graph LR
F[Fetcher<br/>thu thập] --> R[(data-raw/)]
R --> C[Cleaner<br/>Spark: làm sạch sơ bộ]
C --> S[(lakehouse/silver/)]
S --> M[Modeler<br/>Spark: phổ điểm, nhãn, đặc trưng<br/>LightGBM: huấn luyện, đánh giá]
M --> G[(lakehouse/gold/)]
M --> REL[(models/releases/)]
REL --> BE[BE: API]
BE --> FE[FE: web]
```

| Module | Trách nhiệm | Không làm | Công nghệ | Đầu ra |
| --- | --- | --- | --- | --- |
| Fetcher | Thu thập dữ liệu thô từ nguồn | Sửa hay lọc dữ liệu | Python (ngoài Spark) | `data-raw/` |
| Cleaner | Sửa và đánh dấu vấn đề **tính hợp lệ** của dữ liệu; tách dữ liệu lồng nhau thành bảng quan hệ | Áp phạm vi bài toán, tổng hợp, tạo đặc trưng | Apache Spark | `lakehouse/silver/`, `reports/clean_audit.json` |
| Modeler | Áp phạm vi; dựng phổ điểm, nhãn `cutoff_rank`, tín hiệu Trends và đặc trưng (Gold); huấn luyện, hiệu chỉnh, đánh giá; cổng chất lượng; phát hành | Phục vụ người dùng | Spark cho dữ liệu; LightGBM trên driver | `lakehouse/gold/`, `reports/`, `models/releases/` |
| BE, FE | Nạp bản phát hành; tra phân vị thí sinh; áp công thức xác suất; giao diện | Huấn luyện | HTTP thư viện chuẩn; Next.js | API `/api/v1`, web |

Ranh giới Cleaner và Modeler: Cleaner trả lời "dòng dữ liệu này có hợp lệ không"; Modeler trả lời "dòng này có thuộc bài toán
không". Ví dụ, một dòng điểm chuẩn học bạ là **hợp lệ** (Cleaner giữ) nhưng **ngoài phạm vi** (Modeler loại).

## 3. Fetcher

Fetcher được giả định đã có và ghi ra `data-raw/`. Hợp đồng đầu vào của Cleaner:

| Khóa cấu hình (`paths`) | Tệp | Nội dung |
| --- | --- | --- |
| `raw_score_distribution_ct2006` | `data-raw/score-distribution/score-distribution-2016-2025-ct2006.parquet` | Điểm từng thí sinh chương trình 2006, nhãn đợt `Nam` (`16`…`25`, `20-2`, `21-2`) |
| `raw_score_distribution_ct2018` | `data-raw/score-distribution/score-distribution-2025-ct2018.parquet` | Điểm từng thí sinh chương trình 2018 (năm 2025) |
| `raw_cutoff_scores` | `data-raw/admission-cutoff-score/cutoff-scores.parquet` | Dòng điểm chuẩn thô của mọi phương thức, năm 2010–2026 |
| `raw_majors` | `data-raw/admission-cutoff-score/majors.parquet` | Danh mục ngành và nhóm ngành kèm danh sách mã chương trình |
| `raw_score_blocks` | `data-raw/admission-cutoff-score/score-blocks.parquet` | Danh mục tổ hợp và môn |
| `raw_trends` | `data-raw/google-trends/trends.json` | Kết quả thu thập Google Trends: mảng truy vấn lồng nhau (chuỗi tháng, theo vùng, truy vấn liên quan) |

## 4. Cleaner

Cleaner chạy bằng `python -m admission_core clean`, mã nguồn ở [src/admission_core/cleaner/](../src/admission_core/cleaner/).
Cleaner **giữ mọi dòng** và đánh dấu dòng không hợp lệ bằng `clean_issue`, để mọi quyết định loại dữ liệu đều kiểm toán được.

### 4.1 Điểm thi từng thí sinh → `silver/exam_scores`

| Quy tắc | Căn cứ | Tác động |
| --- | --- | --- |
| Gộp hai nguồn về một schema; môn không có ở một nguồn để null | CT2006 có GDCD; CT2018 có Kinh tế pháp luật, Tin học, Công nghệ | 13 cột môn |
| `score_year` = 2000 + hai ký tự đầu của nhãn đợt; giữ nhãn gốc ở `exam_round` | Đợt `21-2` là năm 2021 | |
| Loại đợt trong `cleaner.exam_scores.excluded_exam_rounds` | Đợt `20-2` trùng 100% với đợt `20` (10.857/10.857 dòng, so khớp đủ các cột điểm); đợt `21-2` chỉ trùng 30/12.086 dòng nên là thí sinh thật | 10.857 dòng |
| Điểm môn ngoài $[0, 10]$ thành null | Kiểm tra miền giá trị | 0 điểm |
| Loại thí sinh không có điểm môn nào | | 15.772 dòng |
| `exam_area_code` giữ dạng chuỗi | Năm 2016 cột `Tinh` là mã trường chủ trì cụm thi (ví dụ `BKA`), từ 2017 là mã tỉnh | |

Kết quả: 9.640.366 thí sinh. Số thí sinh có đủ ba môn theo tổ hợp tính từ bảng này khớp tuyệt đối với bảng của pipeline cũ.

### 4.2 Dòng điểm chuẩn → `silver/cutoff_scores`

Mỗi dòng nhận `clean_issue` đầu tiên thỏa theo thứ tự dưới; null nghĩa là hợp lệ.

| `clean_issue` | Điều kiện | Số dòng |
| --- | --- | --- |
| `missing_required_field` | Thiếu mã trường, mã chương trình, tên chương trình, điểm, năm hoặc phương thức | 6.195 |
| `invalid_year` | Năm ngoài `cleaner.cutoff_scores.valid_years` = [2010, 2026] | 1 |
| `non_positive_mark` | Điểm ≤ 0 | 6.336 |
| `duplicate_row` | Trùng một dòng hợp lệ trước đó theo (trường, mã chương trình, tập tổ hợp, điểm, năm, phương thức) | 3.423 |
| hợp lệ | | 131.716 |

Chuẩn hóa trên dòng hợp lệ:
- **Văn bản:** xuống dòng thành khoảng trắng, cắt khoảng trắng, chuỗi rỗng thành null.
- **Tên phương thức hỏng mã hóa** (ký tự U+FFFD, ví dụ `Đi���m thi THPT`): sửa về tên lành **duy nhất** khớp mẫu, mỗi cụm
  U+FFFD thay cho một ký tự. 14 biến thể được sửa.
- **Tổ hợp** (`blocks_listed`): tách theo `;` và `,`, bỏ khoảng trắng trong mã (`A 00` thành `A00`), sửa lỗi gõ chữ O, I, L
  thay cho số 0, 1 (`COO`, `DOI`, `A0l`) **chỉ khi** mã đã sửa có trong danh mục tổ hợp. Mã tổ hợp kiểu cũ (khối `A`, `A1`,
  `D1`…) chỉ xuất hiện trước 2016, ngoài phạm vi, nên không quy đổi.
- **Cờ `weighted_subject`:** phần mô tả chứa "thang điểm 40", "hệ số 2" hoặc "nhân 2". **Không quy đổi điểm**: với điểm ≤ 30
  không xác định được trường đã quy về thang 30 hay chưa (ví dụ "Toán nhân 2" với 18,87 điểm). 2.412 dòng hợp lệ có cờ.
- **Phân giải ngành** (`major_name`, `major_group_name`, `major_mapping_method`) bằng quy tắc của mục 4.3. Mã chương trình
  không có trong danh mục **vẫn được giữ** (`code_not_in_catalog`) vì nhãn vẫn tính được.

### 4.3 Danh mục ngành, tổ hợp → `silver/majors`, `silver/score_blocks`

- `majors`: 506 ngành; `score_codes` thành mảng mã chương trình.
- `score_blocks`: 279 tổ hợp (một dòng `V10` lặp nguyên trong dữ liệu thô); tên môn được chuẩn hóa ("hoá" thành "Hóa học").
- **Phân giải ngành** (`resolve_major`) chọn theo thứ tự: mã thuộc đúng một ngành (`unique_code`); tên chương trình trùng tên
  ngành (`exact_title`); cụm tên ngành dài nhất duy nhất nằm trong tên chương trình (`longest_title_phrase`). Còn lại là
  `ambiguous`. Phép so khớp thử trên tên bỏ phần trong ngoặc trước, rồi tên đầy đủ. Trên dòng hợp lệ: 75.400 `unique_code`,
  9.434 `exact_title`, 1.651 `longest_title_phrase`, 24.958 `ambiguous`, 20.273 `code_not_in_catalog`.

### 4.4 Google Trends → `silver/trend_*`

`trends.json` được đọc với **schema tường minh** (một mảng luôn rỗng trong một lần thu thập sẽ bị Spark tự suy sai kiểu) và
tách thành:

| Bảng | Nội dung | Số dòng |
| --- | --- | --- |
| `trend_queries` | Một truy vấn đã thu thập; `max_interest`, `date_range` | 879 |
| `trend_keywords` | Ánh xạ thực thể tuyển sinh → truy vấn; `topic_is_school`: chủ đề Google được chọn là một cơ sở đào tạo | 927 |
| `trend_timeline` | Chỉ số theo tháng 2004–2025 | 240.846 |
| `trend_regions` | Chỉ số theo tỉnh, ảnh chụp toàn kỳ | 10.195 |
| `trend_related_queries` | Truy vấn liên quan, ảnh chụp toàn kỳ | 1.182 |

Bốn bảng `trend_timeline`, `trend_keywords`, `trend_regions`, `trend_related_queries` khớp tuyệt đối với kết quả của script
pandas cũ. Bảng tổng hợp theo năm (`trend_annual`) không còn ở Silver: tổng hợp là việc của Modeler.

### 4.5 Khác biệt so với bước làm sạch bằng pandas trước đây

Cleaner thay cho các script làm sạch pandas trước đây (`scripts-processing/unit-scripts/` và bốn notebook tương ứng, đã
xóa). Các quy tắc cũ được đo tác động trên dữ liệu thô; bốn quy tắc bị thay
vì sai lệch có thể kiểm chứng:

| Quy tắc cũ | Vấn đề | Quy tắc mới |
| --- | --- | --- |
| "Loại `score_mark` <= 0" | Lọc nhầm cột `score_year`, không có tác dụng; 3.999 dòng THPT điểm 0 chỉ bị loại tình cờ bởi bước IQR | `non_positive_mark` |
| Loại ngoại lai IQR theo phương thức | Với THPT chỉ loại các điểm 0 (dải giữ [2, 34]); với các phương thức khác loại theo phân phối cắt ngang, không phải tính hợp lệ | Bỏ |
| Nhân 0,75 khi phần mô tả có "hệ số 2", "nhân 2", "thang điểm 40" | 1.404 dòng THPT có điểm ≤ 30 bị nhân 0,75 dù không xác định được thang | Chỉ gắn cờ `weighted_subject` |
| Bỏ dòng có mã chương trình không có trong danh mục ngành | Mất 4.162 dòng THPT đại học trong phạm vi | Giữ, `code_not_in_catalog` |
| Gộp "Điểm xét tốt nghiệp THPT" vào "Điểm thi THPT" | Đây là ngưỡng xét tốt nghiệp thang 10 (ví dụ 5,5 điểm), không phải tổng điểm thi | Giữ nguyên tên, ngoài phạm vi |
| Chỉ giữ năm 2010–2025 | Bỏ 8.173 dòng năm 2026, trong đó 1.634 dòng THPT đại học của **năm dự báo** | Giữ năm 2026 |
| Bỏ mọi khoảng trắng rồi tách theo `;` | Đúng với `A 00`; nhưng không sửa lỗi gõ `COO`, `DOI` | Như mục 4.2 |

## 5. Modeler

Modeler đọc các bảng Silver, áp phạm vi bài toán, dựng phổ điểm, nhãn `cutoff_rank`, tín hiệu Trends và đặc trưng (Gold),
rồi huấn luyện, hiệu chỉnh và đánh giá mô hình. Mục này trình bày theo **từng loại dữ liệu nguồn**. Mỗi loại gồm ba phần:
*Đặc điểm của dữ liệu*, *Đặc trưng dự đoán* (giả thuyết trước khi kiểm nghiệm) và *Kết quả kiểm nghiệm thực tế* (kết quả của
`feature-analysis.ipynb`). Phương pháp kiểm nghiệm chung ở mục 5.5.

> **Cài đặt.** Modeler bằng Spark nằm ở [src/admission_core/modeler/](../src/admission_core/modeler/) (lệnh
> `python -m admission_core data` và `train`). Bản tham chiếu pandas/duckdb
> [prototype.py](../scripts-processing/notebooks/prototype.py) dùng cho hai notebook. Phổ điểm, `scope_reason` của từng dòng,
> nhãn và toàn bộ 43 đặc trưng của hai bản trùng nhau **từng bit** trên 41.551 dòng Gold (mọi cột số thực làm tròn 10 chữ
> số thập phân, mục 9.1).

### 5.0 Phạm vi bài toán

Modeler gán cho mỗi dòng điểm chuẩn hợp lệ (`clean_issue` null) một `scope_reason`, lấy điều kiện đầu tiên thỏa; null nghĩa
là trong phạm vi.

| `scope_reason` | Điều kiện | Số dòng |
| --- | --- | --- |
| `other_admission_method` | Phương thức khác `Điểm thi THPT` | 55.195 |
| `non_university` | Loại hình trường khác `Đại học` | 3.106 |
| `forecast_year` | Năm bằng `scope.forecast_year` (2026): giữ để đối chiếu dự báo, không làm nhãn | 1.636 |
| `outside_study_years` | Năm ngoài `[scope.first_year, scope.last_year]` = [2016, 2025] | 21.631 |
| `cutoff_outside_0_30` | Điểm chuẩn ngoài $[0, 30]$ (thang 40, hoặc điểm chưa quy đổi) | 1.405 |
| `no_supported_block` | Không có tổ hợp nào trong tám tổ hợp được hỗ trợ | 5.283 |
| `weighted_subject` | Có môn nhân hệ số hoặc thang 40 (`modeler.exclude_weighted_subject = true`, quyết định ở mục 5.2) | 608 |
| trong phạm vi | | 42.852 |

Kết quả: 38.819 chương trình-năm có nhãn (2016–2025); 36.383 chương trình-năm từ 2017 có đặc trưng trễ và được dùng huấn
luyện, đánh giá. Gold có 41.551 dòng, gồm thêm các dòng năm dự báo.

### 5.1 Phổ điểm (`silver/exam_scores`)

**Đặc điểm của dữ liệu.**
- Số thí sinh mỗi năm khoảng 0,85–1,15 triệu. Năm 2025 gồm 1.130.984 thí sinh CT2018 và 22.088 thí sinh tự do CT2006, hai quần
  thể không trùng nhau, được gộp thành một phổ điểm.
- **Điểm gãy cấu trúc 2025.** Theo CT2018 thí sinh tự chọn hai môn ngoài Toán và Văn, nên số thí sinh có đủ ba môn của tổ hợp
  giảm mạnh. Tỷ lệ 2025/2024: A00 0,481; A01 0,452; **A02 0,017**; B00 0,136; C00 0,440; C01 1,024; D01 0,396; **D07 0,077**.
  Phân vị 2025 được tính trên quần thể tự chọn, khác các năm trước.
- **Độ khó đề thay đổi mạnh giữa các năm.** Tỷ lệ thí sinh đạt từ 24 điểm khối A00: 0,8% (2018), 3,2% (2019), 23,7% (2020);
  khối D01: 0,3% (2018), 14,2% (2021), 3,8% (2025). Đây là căn cứ để giải bài toán trên thang phân vị.
- Đợt `20-2` trùng hoàn toàn đợt `20` và đã bị Cleaner loại (mục 4.1).

**Định nghĩa.** Tổng điểm tổ hợp được tính lại từ điểm môn, chỉ khi thí sinh có đủ ba môn:

$$\text{score}_{\text{student},\text{block},\text{year}} = \sum_{\text{subject} \in \text{block}} \text{subject\_score}_{\text{student},\text{subject}}$$

Trên $\text{total\_candidates}_{\text{block},\text{year}}$ thí sinh, hàm phân phối thực nghiệm và hàm phân vị là

$$\widehat{\text{CDF}}_{\text{block},\text{year}}(\text{score\_value}) = \frac{1}{\text{total\_candidates}_{\text{block},\text{year}}}
\sum_{\text{student}} \mathbb{1}\left(\text{score}_{\text{student},\text{block},\text{year}} \le \text{score\_value}\right)$$

$$
\begin{align*}
\text{rank}_{\text{block},\text{year}}(\text{score\_value})
&=\frac{1}{\text{total\_candidates}_{\text{block},\text{year}}}
\sum_{\text{student}} \mathbb{1}\left(\text{score}_{\text{student},\text{block},\text{year}} \ge \text{score\_value}\right)\\
&= \boxed{1 - \widehat{\text{CDF}}_{\text{block},\text{year}}(\text{score\_value}^-)}
\end{align*}
$$

với $\widehat{\text{CDF}}(\text{score\_value}^-) = \frac{1}{\text{total\_candidates}}\sum_{\text{student}}
\mathbb{1}(\text{score} < \text{score\_value})$ là giới hạn trái. Viết $1 - \widehat{\text{CDF}}(\text{score\_value})$ là
sai: phần bù của "$\le$" là "$>$", nên sẽ bỏ mất các thí sinh có điểm **đúng bằng** mức điểm chuẩn, trong khi họ đỗ. Cột
`rank_ge` của bảng phổ điểm tính đúng theo giới hạn trái (`1 − candidates_below / total_candidates`). Kiểm tra trên năm điểm
bất kỳ, phép tra bảng phổ điểm khớp tuyệt đối với phép đếm trực tiếp bằng numpy. Mức điểm truy vấn được làm tròn 9 chữ số thập
phân trước khi tra: trung bình nhiều dòng điểm chuẩn có thể cho `24.050000000000004` thay vì 24,05, và nếu không làm tròn thì
mức này rơi sang phía trên mốc 24,05, bỏ sót thí sinh đạt đúng 24,05 (5 chương trình-năm bị ảnh hưởng trước khi sửa).

**Đặc trưng dự đoán.** Phổ điểm năm $\text{year}$ được công bố (tháng 7) trước điểm chuẩn (tháng 8), nên được phép dùng. Năm
dự báo chưa có phổ điểm: dùng năm gần nhất, $\text{cdf\_year} = \min(\text{year}, \text{năm cuối có phổ điểm})$, cờ
`score_prior_proxy_cdf = 1`.

| Đặc trưng | Công thức | Giả thuyết |
| --- | --- | --- |
| `score_prior` | $\frac{1}{\lvert\text{Blocks}_{\text{program},\text{year}}\rvert}\sum_{\text{block}} \text{rank}_{\text{block},\text{cdf\_year}}(\text{cutoff\_lag1})$ | "Giữ nguyên điểm chuẩn thô năm ngoái thì năm nay lấy top bao nhiêu %": bắt độ khó đề, nhất là ở các chương trình đứng ở ngưỡng sàn |
| `score_prior_delta` (mới) | $\text{score\_prior} - \text{cutoff\_rank}_{\text{program},\text{year}-1}$ | Mức thay đổi phân vị chỉ do độ khó đề |
| `score_density_at_prior` (mới) | $\frac{1}{\lvert\text{Blocks}\rvert}\sum_{\text{block}} \left[\text{rank}(\text{cutoff\_lag1} - 0.5) - \text{rank}(\text{cutoff\_lag1} + 0.5)\right]$ | Mật độ thí sinh quanh điểm chuẩn: vùng dày thì phân vị nhạy với thay đổi nhỏ của điểm |
| `block_population_ratio` (mới) | $\frac{1}{\lvert\text{Blocks}\rvert}\sum_{\text{block}} \ln\frac{\text{total\_candidates}_{\text{block},\text{cdf\_year}}}{\text{total\_candidates}_{\text{block},\text{cdf\_year}-1}}$ | Quần thể tổ hợp co lại (2025) làm thay đổi ý nghĩa phân vị |

**Kết quả kiểm nghiệm thực tế.** (Định nghĩa các cột ở mục 5.5; số in đậm: khoảng tin cậy của *bỏ một* không chứa 0.)

| Đặc trưng | Khuyết | Spearman với nhãn | Spearman với phần dư | Thêm một: gain [CI 95%] | Bỏ một: gain [CI 95%] | Kết luận |
| --- | --- | --- | --- | --- | --- | --- |
| `score_prior` | 23,8% | 0,884 | 0,035 | 0,0128 [0,0091; 0,0164] | **0,0063 [0,0047; 0,0079]** | đóng góp riêng |
| `score_prior_delta` | 23,8% | 0,105 | 0,333 | 0,0082 [0,0057; 0,0109] | **0,0009 [0,0004; 0,0015]** | đóng góp riêng |
| `score_density_at_prior` | 23,8% | −0,134 | −0,005 | 0,0047 [0,0024; 0,0069] | **0,0014 [0,0008; 0,0020]** | đóng góp riêng |
| `block_population_ratio` | 0,0% | −0,117 | −0,234 | 0,0090 [0,0055; 0,0123] | 0,0025 [−0,0010; 0,0064] | có tín hiệu, trùng lặp |

- Giả thuyết "phổ điểm năm nay chứa thông tin độ khó đề" được xác nhận mạnh: `score_prior` có mức đóng góp riêng lớn nhất toàn
  bể (bỏ đi thì RMSE tăng 0,0063) và là đặc trưng đầu tiên được chọn (mục 6.2).
- `score_prior_delta` có tương quan lớn nhất với phần dư (0,333) và có đóng góp riêng; `score_density_at_prior` cũng có đóng
  góp riêng dù tương quan đơn biến gần 0, tức tác dụng của nó là tương tác với các đặc trưng khác; nó được chọn ở vòng cuối
  (mục 6.2).
- `block_population_ratio` chỉ biến thiên mạnh ở năm 2025, nên trên năm phát triển gần như chỉ phân biệt tổ hợp; tác dụng ở năm
  có điểm gãy chưa đo được (mục 9).

### 5.2 Điểm chuẩn và nhãn (`silver/cutoff_scores`)

**Đặc điểm của dữ liệu.**
- Đa số chương trình-năm có một dòng điểm chuẩn: 36.434/38.819. Số còn lại có 2–8 dòng (mỗi dòng một nhóm tổ hợp hoặc một
  mức điểm).
- **Điểm chuẩn tập trung ở ngưỡng sàn tròn.** Tám mức phổ biến nhất: 15 (7.856 dòng), 16 (2.392), 14 (1.957), 15,5 (1.612),
  17 (1.606), 18 (1.433), 19 (1.358), 20 (916). Tỷ lệ điểm chuẩn ≤ 16 giảm từ 51% (2016) xuống 33,2% (2025).
- **Quán tính mạnh, một bậc.** PACF của nhãn: bậc 1 là 0,871, bậc 2 là 0,110, bậc 3 là 0,116 (khoảng tin cậy 95% ± 0,014 đến
  ± 0,019). Hai dự báo ngây thơ có RMSE tương đương theo năm: lag-1 phân vị 0,137–0,179; điểm chuẩn năm trước tra phổ năm nay
  0,134–0,193. Không cách nào thắng ở mọi năm.
- **Năm dự báo có trong dữ liệu thô:** 1.636 dòng THPT đại học năm 2026, của 1.238 chương trình. Các dòng này không làm nhãn
  mà dùng để đối chiếu dự báo (mục 6.6).
- **Dòng có môn hệ số hoặc thang 40** (`weighted_subject`): 1.769 dòng THPT đại học, trong đó 385 dòng có điểm > 30 và 1.384
  dòng ≤ 30. Không xác định được điểm ≤ 30 đã được trường quy về thang 30 hay chưa.

**Định nghĩa nhãn.** Năm $\text{year}$, chương trình công bố các dòng $\text{cutoff\_row} \in
\text{CutoffRows}_{\text{program},\text{year}}$. Mỗi dòng có mức điểm $\text{cutoff}_{\text{cutoff\_row}}$ và danh sách tổ
hợp; $\text{Blocks}_{\text{cutoff\_row}}$ là phần thuộc tám tổ hợp được hỗ trợ. Các cặp (dòng điểm chuẩn, tổ hợp) là

$$\text{CutoffPairs}_{\text{program},\text{year}} = \left\{(\text{cutoff\_row}, \text{block}) \;:\;
\text{cutoff\_row} \in \text{CutoffRows}_{\text{program},\text{year}},\ \text{block} \in \text{Blocks}_{\text{cutoff\_row}}\right\}$$

và biến mục tiêu là trung bình $\text{rank}$ trên mọi cặp:

$$\boxed{\text{cutoff\_rank}_{\text{program},\text{year}} = \frac{1}{|\text{CutoffPairs}_{\text{program},\text{year}}|}
\sum_{(\text{cutoff\_row}, \text{block}) \in \text{CutoffPairs}_{\text{program},\text{year}}}
\text{rank}_{\text{block},\text{year}}(\text{cutoff}_{\text{cutoff\_row}})}$$

Trường hợp đặc biệt: một dòng, một tổ hợp thì nhãn là $\text{rank}$ của chính mức điểm đó; một dòng, nhiều tổ hợp thì nhãn là
trung bình $\text{rank}$ của cùng một mức điểm trên phổ điểm các tổ hợp. Tổ hợp ngoài tám tổ hợp (ví dụ C03) không tạo cặp.

Đại lượng phụ của chương trình-năm (không phải nhãn):
- $\text{cutoff\_mean}$: trung bình điểm chuẩn thô trên **các dòng** $\text{CutoffRows}_{\text{program},\text{year}}$;
- $\text{Blocks}_{\text{program},\text{year}} = \bigcup_{\text{cutoff\_row}} \text{Blocks}_{\text{cutoff\_row}}$;
- `major_name`, `major_group_name`: chỉ gán khi mọi dòng của chương trình-năm cùng phân giải về đúng một ngành (và một nhóm
  ngành); ngược lại để khuyết.

**Năm dự báo.** Danh sách chương trình và tổ hợp năm $\text{forecast\_year}$ được chép từ năm cuối có nhãn
(`offering_carried_forward = 1`); nhãn và điểm chuẩn để trống.

**Quyết định dữ liệu: loại dòng có môn hệ số.** Hai phương án được so sánh trên cùng tập đánh giá (20.062 chương trình-năm
phát triển không có dòng hệ số; nhãn trên tập chung trùng nhau): *giữ* các dòng hệ số ≤ 30 làm nhãn và nguồn trễ, hoặc *loại*
chúng. $\text{RMSE}_{\text{loại}} - \text{RMSE}_{\text{giữ}} = −0,00121$, CI 95% $[−0,00303;\ −0,00003]$: loại cho sai số thấp hơn, có ý nghĩa nhưng sát ngưỡng (cận
trên gần 0). Bốn lần chạy liên tiếp đều cho ước lượng âm (−0,0014; −0,0020; −0,0013; −0,0012), ba lần sau có CI nằm dưới 0.
Lag-1 trên 91 chương trình-năm có dòng hệ số có RMSE 0,267, so với 0,200 ở nhóm còn lại: nhãn của nhóm này nhiễu, và dùng chúng
làm nguồn đặc trưng trễ làm hại các chương trình khác. Bản phát hành **loại** các dòng này (`scope_reason = weighted_subject`,
608 dòng sau các lý do trước đó).

**Đặc trưng dự đoán.** Mọi đặc trưng dựa trên nhãn chỉ dùng năm $\text{year}-1$ trở về trước. $\text{cutoff\_rank}_{\text{year}-\text{lag}}$
là nhãn của cùng `(school_id, score_code)` ở năm $\text{year}-\text{lag}$ theo lịch, khuyết nếu năm đó không có nhãn.

| Nguồn | Đặc trưng | Công thức | Giả thuyết |
| --- | --- | --- | --- |
| lịch sử nhãn | `prog_prior` | $\text{cutoff\_rank}_{\text{year}-1}$ nếu có, ngược lại $\text{cold\_start}$ (mục 5.3) | Quán tính bậc 1 |
| lịch sử nhãn | `is_new_program` | $\mathbb{1}\{\text{cutoff\_rank}_{\text{year}-1} \text{ khuyết}\}$ | `prog_prior` của chương trình mới là ước lượng, kém tin cậy hơn |
| lịch sử nhãn | `prog_lag2`, `prog_lag3` | $\text{cutoff\_rank}_{\text{year}-2}$, $\text{cutoff\_rank}_{\text{year}-3}$ | PACF bậc 2, 3 khác 0 |
| lịch sử nhãn | `prog_mean_lag13` | trung bình các giá trị có của $\text{cutoff\_rank}_{\text{year}-1..3}$ | Mức nền dài hạn, giảm nhiễu một năm |
| lịch sử nhãn | `prog_change_lag12` | $\text{cutoff\_rank}_{\text{year}-1} - \text{cutoff\_rank}_{\text{year}-2}$ | Xu hướng |
| lịch sử nhãn | `prog_std_lag13` (mới) | độ lệch chuẩn mẫu của các giá trị có của $\text{cutoff\_rank}_{\text{year}-1..3}$ (cần ít nhất 2) | Chương trình biến động thì khó dự báo |
| lịch sử nhãn | `prog_history_years` (mới) | số năm trước $\text{year}$ chương trình có nhãn | Độ "chín" của chương trình |
| dòng điểm chuẩn | `cutoff_lag1` | $\text{cutoff\_mean}_{\text{year}-1}$ | Mức điểm thô năm trước |
| dòng điểm chuẩn | `cutoff_floor_lag1` (mới) | $\mathbb{1}\{\text{cutoff\_lag1} \le 18 \text{ và phần lẻ} \in \{0; 0{,}5\}\}$ | Chương trình đứng ở ngưỡng sàn: điểm thô đứng yên, phân vị chạy theo độ khó đề |
| dòng điểm chuẩn | `cutoff_rows_lag1` (mới) | $\lvert\text{CutoffRows}_{\text{year}-1}\rvert$ | Nhiều mức điểm theo tổ hợp |
| đề án năm nay | `num_blocks` | $\lvert\text{Blocks}_{\text{program},\text{year}}\rvert$ | Nhiều tổ hợp thì rộng cửa |
| đề án năm nay | `num_blocks_listed` (mới) | số tổ hợp lớn nhất trong một dòng, **kể cả** tổ hợp không được hỗ trợ | Như trên, không bị giới hạn bởi tám tổ hợp |
| đề án năm nay | `weighted_subject` (mới) | $\mathbb{1}\{$có dòng năm $\text{year}$ mang cờ môn hệ số$\}$ | Điểm môn nhân hệ số làm mức điểm thô khó so sánh |
| đề án năm nay | `block_science_share` (mới) | $\lvert\text{Blocks} \cap \{\text{A00, A01, A02, B00, D07}\}\rvert / \lvert\text{Blocks}\rvert$ | Khối tự nhiên và xã hội có mặt bằng khác nhau |

Đặc trưng "đề án năm nay" dùng thông tin công bố trong đề án tuyển sinh, trước điểm chuẩn.

**Kết quả kiểm nghiệm thực tế.**

| Đặc trưng | Khuyết | Spearman với nhãn | Spearman với phần dư | Thêm một: gain [CI 95%] | Bỏ một: gain [CI 95%] | Kết luận |
| --- | --- | --- | --- | --- | --- | --- |
| `prog_prior` | 0,0% | 0,822 | −0,069 | 0,1338 [0,1212; 0,1472] (so với hằng số) | −0,0007 [−0,0017; 0,0002] | có tín hiệu, trùng lặp |
| `is_new_program` | 0,0% | −0,018 | 0,117 | 0,0034 [0,0014; 0,0051] (so với `prog_prior`) | −0,0001 [−0,0004; 0,0002] | có tín hiệu, trùng lặp |
| `prog_lag2` | 40,6% | 0,802 | 0,016 | 0,0082 [0,0057; 0,0107] | 0,0004 [−0,0002; 0,0009] | có tín hiệu, trùng lặp |
| `prog_lag3` | 55,1% | 0,734 | 0,065 | 0,0085 [0,0062; 0,0105] | 0,0004 [−0,0000; 0,0009] | có tín hiệu, trùng lặp |
| `prog_mean_lag13` | 18,7% | 0,851 | −0,009 | 0,0083 [0,0054; 0,0112] | −0,0002 [−0,0008; 0,0003] | có tín hiệu, trùng lặp |
| `prog_change_lag12` | 44,9% | 0,297 | −0,025 | 0,0007 [−0,0008; 0,0022] | −0,0003 [−0,0006; 0,0001] | không đo được tác dụng |
| `prog_std_lag13` | 39,4% | 0,243 | 0,021 | 0,0023 [0,0010; 0,0037] | 0,0000 [−0,0003; 0,0004] | có tín hiệu, trùng lặp |
| `prog_history_years` | 0,0% | 0,096 | −0,147 | 0,0036 [0,0016; 0,0056] | −0,0000 [−0,0004; 0,0005] | có tín hiệu, trùng lặp |

| Đặc trưng | Khuyết | Spearman với nhãn | Spearman với phần dư | Thêm một: gain [CI 95%] | Bỏ một: gain [CI 95%] | Kết luận |
| --- | --- | --- | --- | --- | --- | --- |
| `cutoff_lag1` | 23,8% | −0,803 | −0,144 | 0,0048 [0,0019; 0,0074] | **0,0009 [0,0004; 0,0014]** | đóng góp riêng |
| `cutoff_floor_lag1` | 23,8% | 0,699 | 0,132 | 0,0087 [0,0067; 0,0105] | −0,0003 [−0,0007; 0,0002] | có tín hiệu, trùng lặp |
| `cutoff_rows_lag1` | 23,8% | −0,171 | 0,001 | 0,0013 [0,0010; 0,0017] | −0,0000 [−0,0004; 0,0004] | có tín hiệu, trùng lặp |
| `num_blocks` | 0,0% | 0,208 | 0,038 | 0,0034 [0,0023; 0,0046] | −0,0003 [−0,0007; 0,0001] | có tín hiệu, trùng lặp |
| `num_blocks_listed` | 0,0% | 0,363 | 0,064 | 0,0054 [0,0038; 0,0074] | 0,0003 [−0,0003; 0,0008] | có tín hiệu, trùng lặp |
| `weighted_subject` | 0,0% | — | — | 0,0000 [0,0000; 0,0000] | 0,0000 [0,0000; 0,0000] | không đo được tác dụng |
| `block_science_share` | 0,0% | 0,048 | 0,039 | 0,0024 [0,0015; 0,0034] | **−0,0004 [−0,0008; −0,0000]** | gây hại |

- Quán tính là nguồn thông tin chính: chỉ riêng `prog_prior` đã giảm RMSE từ 0,358 (hằng số) xuống 0,221 (cùng
  `is_new_program`).
- Các đặc trưng lịch sử nhãn (`prog_prior`, `prog_lag2`, `prog_lag3`, `prog_mean_lag13`) đều có tín hiệu riêng lớn (thêm
  một 0,008–0,134) nhưng trùng lặp lẫn nhau: bỏ riêng một cái thì các cái còn lại bù vào (`prog_lag2`–`prog_mean_lag13`
  Spearman 0,968; `prog_prior`–`score_prior` 0,941). Xu hướng (`prog_change_lag12`) không đo được tác dụng: biết trễ 1 và 2
  thì chênh lệch của chúng không thêm thông tin.
- `cutoff_lag1` có đóng góp riêng: mức điểm thô năm trước mang thông tin mà phân vị không có (ví dụ ngưỡng sàn). `cutoff_floor_lag1`
  xác nhận giả thuyết ngưỡng sàn (tương quan với phần dư 0,132) nhưng trùng với `cutoff_lag1`.
- `block_science_share` có tín hiệu khi thêm vào nền (0,0024) nhưng gây hại trong toàn bể (bỏ một: CI [−0,0008; −0,0000]).
- `weighted_subject` hằng bằng 0 sau khi loại các dòng hệ số, nên không đo được tác dụng.

### 5.3 Trường, ngành và nhóm ngành (`silver/majors`, phân giải ngành trong `silver/cutoff_scores`)

**Đặc điểm của dữ liệu.**
- Phân giải ngành của 42.852 dòng trong phạm vi: 26.607 `unique_code`, 3.645 `exact_title`, 443 `longest_title_phrase`,
  8.108 `ambiguous`, 4.049 `code_not_in_catalog`. 11.252 chương trình-năm có nhãn không xác định được ngành.
- 53/451 tên ngành xuất hiện ở nhiều nhóm ngành trong danh mục; 426/562 mã `ambiguous` có mọi ứng viên **cùng một tên ngành**,
  chỉ khác nhóm. Phần lớn trường hợp mơ hồ là mơ hồ về nhóm, không phải về ngành.
- Mỗi trường-năm có trung vị 12 chương trình có nhãn, tối đa 118.

**Đại lượng dùng chung.** $\text{Peers}_{\text{level}}$ là các chương trình có nhãn năm $\text{year}-1$ cùng
$\text{level} \in \{\text{school}, \text{major}, \text{group}, \text{national}\}$ với $\text{program}$ (cùng `school_id`,
`major_name`, `major_group_name`, hoặc toàn quốc), kể cả chính $\text{program}$. Các thống kê
$\operatorname{mean}, \operatorname{median}, \min, \max, \operatorname{std}$ (mẫu số $n-1$) và $\lvert\cdot\rvert$ lấy trên
$\{\text{cutoff\_rank}_{p,\text{year}-1} : p \in \text{Peers}_{\text{level}}\}$. Hậu tố `_lag2` là cùng thống kê ở năm
$\text{year}-2$.

$\text{cold\_start}$ là giá trị đầu tiên không khuyết trong: $0{,}5\,\text{school\_mean\_lag1} + 0{,}5\,\text{major\_mean\_lag1}$;
$\text{school\_mean\_lag1}$; $\text{major\_mean\_lag1}$; $\text{group\_mean\_lag1}$; $\operatorname{mean}(\text{Peers}_{\text{national}})$.

**Đặc trưng dự đoán.**

| Nguồn | Đặc trưng | Công thức | Giả thuyết |
| --- | --- | --- | --- |
| trường | `school_mean_lag1`, `school_median_lag1` | $\operatorname{mean}$, $\operatorname{median}(\text{Peers}_{\text{school}})$ | Vị thế của trường |
| trường | `school_min_lag1`, `school_max_lag1`, `school_std_lag1` | $\min$, $\max$, $\operatorname{std}(\text{Peers}_{\text{school}})$ | Độ phân tán trong trường |
| trường | `school_n_lag1` | $\lvert\text{Peers}_{\text{school}}\rvert$ | Quy mô trường |
| trường | `school_change_lag12` (mới) | $\text{school\_mean\_lag1} - \text{school\_mean\_lag2}$ | Xu hướng mặt bằng trường |
| trường | `school_major_city` (mới) | 1 nếu tỉnh là Hà Nội, 2 nếu TP. Hồ Chí Minh, 0 nếu khác | Trường ở hai đô thị lớn cạnh tranh hơn |
| trường | `delta_prog_school` | $\text{prog\_prior} - \text{school\_mean\_lag1}$ | Vị trí của chương trình trong trường |
| trường | `inter_prior_school` | $\text{prog\_prior} \cdot \text{school\_mean\_lag1}$ | Tương tác quán tính và vị thế trường |
| ngành | `major_mean_lag1`, `major_median_lag1` | $\operatorname{mean}$, $\operatorname{median}(\text{Peers}_{\text{major}})$ | Mặt bằng ngành trên cả nước |
| ngành | `major_n_lag1` | $\lvert\text{Peers}_{\text{major}}\rvert$ | Độ phổ biến của ngành |
| ngành | `major_std_lag1` (mới) | $\operatorname{std}(\text{Peers}_{\text{major}})$ | Độ phân tán của ngành |
| ngành | `major_change_lag12` (mới) | $\text{major\_mean\_lag1} - \text{major\_mean\_lag2}$ | Ngành đang "nóng lên" |
| nhóm ngành | `group_mean_lag1` | $\operatorname{mean}(\text{Peers}_{\text{group}})$ | Mặt bằng nhóm ngành |
| nhóm ngành | `group_n_lag1` (mới) | $\lvert\text{Peers}_{\text{group}}\rvert$ | Quy mô nhóm ngành |
| ngành | `delta_prog_major` | $\text{prog\_prior} - \text{major\_mean\_lag1}$ | Vị trí của chương trình trong ngành |
| ngành | `delta_major_group` | $\text{major\_mean\_lag1} - \text{group\_mean\_lag1}$ | Vị trí của ngành trong nhóm |
| ngành | `inter_school_major` | $\text{school\_mean\_lag1} \cdot \text{major\_mean\_lag1}$ | Ngành mạnh ở trường mạnh |

Đặc trưng khuyết khi trường, ngành hoặc nhóm ngành không có nhãn năm trước, hoặc không phân giải được ngành; `std` cần ít
nhất 2 chương trình. Giá trị khuyết để trống, LightGBM học hướng rẽ nhánh cho nó.

**Kết quả kiểm nghiệm thực tế.**

| Đặc trưng | Khuyết | Spearman với nhãn | Spearman với phần dư | Thêm một: gain [CI 95%] | Bỏ một: gain [CI 95%] | Kết luận |
| --- | --- | --- | --- | --- | --- | --- |
| `school_mean_lag1` | 6,4% | 0,740 | −0,017 | 0,0003 [−0,0044; 0,0049] | −0,0003 [−0,0008; 0,0002] | không đo được tác dụng |
| `school_median_lag1` | 6,4% | 0,730 | −0,017 | −0,0159 [−0,0208; −0,0112] | 0,0004 [−0,0000; 0,0010] | gây hại |
| `school_min_lag1` | 6,4% | 0,604 | 0,072 | 0,0043 [0,0003; 0,0083] | **0,0005 [0,0001; 0,0011]** | đóng góp riêng |
| `school_max_lag1` | 6,4% | 0,574 | −0,145 | −0,0086 [−0,0125; −0,0039] | −0,0005 [−0,0015; 0,0007] | gây hại |
| `school_std_lag1` | 7,2% | 0,042 | −0,068 | −0,0009 [−0,0056; 0,0032] | 0,0003 [−0,0004; 0,0010] | không đo được tác dụng |
| `school_n_lag1` | 6,4% | −0,082 | −0,067 | −0,0010 [−0,0047; 0,0026] | 0,0010 [−0,0003; 0,0023] | không đo được tác dụng |
| `school_change_lag12` | 21,5% | 0,221 | 0,037 | −0,0040 [−0,0074; −0,0008] | 0,0000 [−0,0009; 0,0011] | gây hại |
| `school_major_city` | 0,0% | −0,309 | −0,095 | 0,0019 [−0,0000; 0,0040] | **0,0024 [0,0006; 0,0042]** | đóng góp riêng |
| `delta_prog_school` | 6,4% | 0,394 | −0,102 | 0,0024 [0,0007; 0,0042] | −0,0001 [−0,0005; 0,0003] | có tín hiệu, trùng lặp |
| `inter_prior_school` | 6,4% | 0,830 | −0,039 | 0,0032 [0,0010; 0,0055] | −0,0001 [−0,0007; 0,0005] | có tín hiệu, trùng lặp |

| Đặc trưng | Khuyết | Spearman với nhãn | Spearman với phần dư | Thêm một: gain [CI 95%] | Bỏ một: gain [CI 95%] | Kết luận |
| --- | --- | --- | --- | --- | --- | --- |
| `major_mean_lag1` | 31,6% | 0,551 | −0,062 | 0,0036 [0,0015; 0,0054] | −0,0001 [−0,0004; 0,0002] | có tín hiệu, trùng lặp |
| `major_median_lag1` | 31,6% | 0,522 | −0,076 | 0,0024 [0,0002; 0,0044] | **0,0007 [0,0003; 0,0010]** | đóng góp riêng |
| `major_n_lag1` | 31,6% | 0,092 | 0,008 | −0,0001 [−0,0009; 0,0008] | −0,0002 [−0,0006; 0,0002] | không đo được tác dụng |
| `major_std_lag1` | 33,6% | 0,077 | −0,148 | −0,0008 [−0,0019; 0,0002] | 0,0002 [−0,0002; 0,0005] | không đo được tác dụng |
| `major_change_lag12` | 40,2% | 0,136 | 0,058 | −0,0016 [−0,0028; −0,0006] | **0,0006 [0,0002; 0,0010]** | đóng góp riêng |
| `group_mean_lag1` | 30,1% | 0,481 | −0,066 | 0,0037 [0,0011; 0,0060] | **0,0014 [0,0009; 0,0019]** | đóng góp riêng |
| `group_n_lag1` | 30,1% | −0,108 | −0,088 | −0,0096 [−0,0120; −0,0073] | **−0,0009 [−0,0016; −0,0003]** | gây hại |
| `delta_prog_major` | 31,6% | 0,622 | −0,026 | 0,0033 [0,0020; 0,0045] | 0,0001 [−0,0002; 0,0005] | có tín hiệu, trùng lặp |
| `delta_major_group` | 31,6% | 0,256 | 0,001 | −0,0008 [−0,0017; 0,0001] | 0,0001 [−0,0003; 0,0005] | không đo được tác dụng |
| `inter_school_major` | 35,9% | 0,798 | −0,001 | 0,0056 [0,0034; 0,0078] | **0,0007 [0,0003; 0,0011]** | đóng góp riêng |

- Mặt bằng trường và ngành có tương quan cao với nhãn (0,5–0,8) nhưng gần như **không tương quan với phần dư**: thông tin của
  chúng phần lớn đã có trong `prog_prior`. Đóng góp riêng của các đặc trưng nhóm này nhỏ (0,0005–0,0024 RMSE) và chỉ thể hiện
  khi kết hợp với các đặc trưng khác.
- `major_change_lag12` có *thêm một* âm (−0,0016, CI [−0,0028; −0,0006]) nhưng *bỏ một* dương (0,0006): riêng lẻ trên nền
  quán tính thì gây nhiễu, trong toàn bể thì có ích. Quy tắc kết luận xếp nó vào "đóng góp riêng" (mục 5.5); bước chọn tiến
  dần không chọn nó (mục 6.2).
- `school_major_city` có đóng góp riêng: vị trí địa lý mang thông tin không có trong nhãn lịch sử.
- Các thống kê quy mô và phân tán (`*_n_lag1`, `*_std_lag1`, `school_max_lag1`, `school_change_lag12`) không có tác dụng hoặc
  gây hại. `school_median_lag1` gây hại khi thêm vào nền (−0,0159) và nằm sát ranh giới ở *bỏ một* (CI [−0,0000; 0,0010]).

### 5.4 Google Trends (`silver/trend_*`)

**Đặc điểm của dữ liệu.**
- Chuỗi $\text{interest}_{\text{entity},\text{month}}$ theo tháng, có từ 2004 (240.846 điểm), của 268 trường, 422 ngành và
  32 nhóm ngành. Google chuẩn hóa mỗi lần thu thập về $[0, 100]$ theo đỉnh, nên dữ liệu quan sát là

  $$\text{interest}_{\text{entity},\text{month}} = \text{scale}_{\text{entity}} \cdot \text{true\_interest}_{\text{entity},\text{month}}$$

  với hằng số $\text{scale}_{\text{entity}} > 0$ chưa biết. Trong dữ liệu hiện tại **mọi chuỗi đều có đỉnh bằng 100** (tỷ lệ
  chuỗi có đỉnh < 100 là 0%), tức mỗi chuỗi được chuẩn hóa theo đỉnh của chính nó. Bản 4.0 ghi "khoảng 80% chuỗi có đỉnh nhỏ
  hơn 100"; con số đó không còn đúng với dữ liệu hiện tại. Kết luận "mức tuyệt đối không so sánh được giữa các thực thể" vẫn
  giữ nguyên.
- **Tính mùa vụ rõ.** Hồ sơ theo tháng (chuẩn hóa về trung bình của từng chuỗi): tháng 1–2 thấp nhất (0,67; 0,62), đỉnh tháng
  7 (1,59, công bố điểm thi) và tháng 12 (1,17).
- **Thưa.** Tỷ lệ năm có tổng cửa sổ bằng 0: ngành 56,4%, nhóm ngành 63,2%, trường 27,1%; tỷ lệ `yoy` khuyết tương ứng 54,2%,
  60,8%, 24,5%.
- **Ghép nhầm chủ đề.** 10 từ khóa ngành và 3 từ khóa nhóm ngành được Google ghép với chủ đề là một trường (`topic_is_school`).
- Dữ liệu theo vùng (196 truy vấn) và truy vấn liên quan (89 truy vấn) là **ảnh chụp toàn kỳ** (`date_range = all`), chứa
  thông tin của các năm sau năm dự báo. Dùng chúng làm đặc trưng là rò rỉ, nên chúng không vào bể ứng viên.

**Định nghĩa.** Cửa sổ nowcasting $\text{Window}_{\text{year}} = \{1, \dots, 6\}$ (cấu hình `trends.window_start_month`,
`window_end_month`): tháng 1 đến tháng 6 năm $\text{year}$, kết thúc trước kỳ thi và trước ngày công bố điểm chuẩn, nên
không chứa thông tin sau sự kiện. Tại thời điểm dự báo các tháng này đã quan sát được: bài toán là trích xuất đặc trưng hiện
tại (nowcasting), không phải dự báo chuỗi thời gian.

$\text{window\_sum}_{\text{entity},\text{year}}$ đại diện cho thông tin interest của 6 tháng:

$$\text{window\_sum}_{\text{entity},\text{year}} = \sum_{\text{month} \in \text{Window}_{\text{year}}} \text{interest}_{\text{entity},\text{month}}$$

$\text{yoy}_{\text{entity},\text{year}}$ đại diện cho sự tăng trưởng interest của một cửa sổ so với cùng kỳ năm trước (phép
$\ln$ dùng để chuẩn hóa sự tăng trưởng):

$$\text{yoy}_{\text{entity},\text{year}} =
\ln\frac{\text{window\_sum}_{\text{entity},\text{year}} + \text{smoothing}}{\text{window\_sum}_{\text{entity},\text{year}-1} + \text{smoothing}}$$

Với tỷ số thô, "tăng gấp đôi" cách mốc 1 một khoảng $1$, còn "giảm một nửa" chỉ cách $0{,}5$. Sau khi lấy $\ln$, hai thay đổi
cùng mức độ nằm cách mốc 0 cùng một khoảng $\ln 2 = -\ln 0{,}5 \approx 0{,}69$.

Khi $\text{smoothing} = 0$, $\text{yoy}$ bất biến với $\text{scale}_{\text{entity}}$:

$$\text{yoy}=\ln\dfrac{\text{scale}\cdot A}{\text{scale}\cdot B}=\ln\dfrac{A}{B}$$

với $A$, $B$ là tổng $\text{true\_interest}$ trong cửa sổ năm nay và năm trước. Nhưng nếu $B = 0$ (Google làm tròn các mức
quan tâm nhỏ về 0) thì $\text{yoy}$ không xác định. Cấu hình chọn $\text{smoothing} = 1$ (`trends.smoothing`) để khắc phục.
$\text{smoothing}$ còn có tác dụng giảm mức độ cực đoan (additive smoothing): $\text{smoothing}$ càng lớn thì
$\lvert\text{yoy}\rvert$ càng nhỏ, tránh việc một mức "tăng rất lớn" thực chất chỉ do làm tròn. Cái giá là $\text{yoy}$ không
còn bất biến hoàn toàn với $\text{scale}$. Ví dụ với $\text{smoothing} = 1$ và $B = 0$:

$$\text{yoy}=\ln\dfrac{\text{scale}\cdot A+1}{\text{scale}\cdot 0+1}=\ln(\text{scale}\cdot A+1)$$

phụ thuộc $\text{scale}$. (Bản 4.0 ghi kết quả này là $\ln A$, là sai.)

Khi $\text{window\_sum}_{\text{entity},\text{year}} = \text{window\_sum}_{\text{entity},\text{year}-1} = 0$, đặc trưng để
trống, vì để là 0 thì dễ nhầm thành "không tăng trưởng".

**Đặc trưng dự đoán.**

| Đặc trưng | Công thức | Giả thuyết |
| --- | --- | --- |
| `trend_school_yoy` | $\text{yoy}_{\text{school},\text{year}}$, ghép theo `school_name` | Trường được quan tâm nhiều hơn thì điểm chuẩn lấy top cao hơn |
| `trend_major_yoy` | $\text{yoy}_{\text{major},\text{year}}$, ghép theo `major_name` | Như trên, ở cấp ngành |
| `trend_group_yoy` | $\text{yoy}_{\text{group},\text{year}}$, ghép theo `major_group_name` | Như trên, ở cấp nhóm ngành |
| `trend_major_yoy_clean` (mới) | `trend_major_yoy`, để trống nếu từ khóa ngành bị ghép với chủ đề là một trường | Bỏ nhiễu do ghép nhầm chủ đề |

Mức Trends tuyệt đối (trung bình, đỉnh) không được dùng vì không so sánh được giữa các chuỗi.

**Kết quả kiểm nghiệm thực tế.**

| Đặc trưng | Khuyết | Spearman với nhãn | Spearman với phần dư | Thêm một: gain [CI 95%] | Bỏ một: gain [CI 95%] | Kết luận |
| --- | --- | --- | --- | --- | --- | --- |
| `trend_school_yoy` | 23,6% | −0,051 | −0,083 | −0,0003 [−0,0044; 0,0027] | −0,0008 [−0,0019; 0,0002] | không đo được tác dụng |
| `trend_major_yoy` | 61,0% | 0,021 | 0,018 | −0,0005 [−0,0012; 0,0002] | −0,0001 [−0,0004; 0,0003] | không đo được tác dụng |
| `trend_group_yoy` | 60,1% | −0,002 | −0,044 | −0,0033 [−0,0045; −0,0021] | −0,0000 [−0,0003; 0,0004] | gây hại |
| `trend_major_yoy_clean` | 62,7% | 0,026 | 0,024 | −0,0000 [−0,0007; 0,0007] | 0,0000 [−0,0003; 0,0003] | không đo được tác dụng |

- **Giả thuyết không được xác nhận.** Tương quan của cả bốn đặc trưng với nhãn và phần dư đều dưới 0,09 về độ lớn; ba đặc trưng
  không đo được tác dụng, `trend_group_yoy` gây hại khi thêm vào nền.
- Bỏ các từ khóa ghép nhầm chủ đề không thay đổi kết luận (`trend_major_yoy` và bản `_clean` có Spearman 1,000 với nhau).
- Mô hình phát hành không dùng Google Trends. Dữ liệu Trends vẫn được Cleaner làm sạch để mô tả (giao diện Trends) và để
  kiểm nghiệm lại khi có dữ liệu mới (mục 9).

### 5.5 Phương pháp kiểm nghiệm đặc trưng

`feature-analysis.ipynb` đo **mọi** đặc trưng của bể 43 ứng viên (27 của bản 4.0, 16 mới) trên năm phát triển
2019–2023, với cửa sổ mở rộng theo năm (dự báo năm $\text{year}$ bằng mô hình học từ các năm $< \text{year}$) và tham số
LightGBM cố định của `model.params` (`n_estimators` 400, `learning_rate` 0,03, `num_leaves` 15, `min_child_samples` 40,
`subsample` và `colsample_bytree` 0,8).

**Mỗi "mô hình" là trung bình dự báo của 5 LightGBM chỉ khác `random_state`** (`model.seeds` = 42–46, lớp `SeedEnsemble`).
Lý do: lấy mẫu con dòng và cột làm một lần huấn luyện đơn lẻ dao động theo seed, và khoảng tin cậy bootstrap theo trường không
đo được dao động đó. Ở lần chạy trước khi có quy tắc này, sửa 5 dòng của `score_prior` (mục 5.1) đã làm đổi kết luận của ít nhất 6
đặc trưng (ví dụ `inter_school_major` từ "đóng góp riêng" sang "không đo được tác dụng", `trend_major_yoy_clean` từ
"gây hại" sang "đóng góp riêng"). Độ dao động đo trực tiếp:

| Mô hình | RMSE trung bình 5 seed | RMSE từng seed (min – max) | Độ lệch chuẩn giữa các seed |
| --- | --- | --- | --- |
| nền | 0,22111 | 0,22096 – 0,22122 | 0,00011 |
| toàn bể | 0,18969 | 0,18968 – 0,19086 | 0,00046 |

Độ lệch chuẩn giữa các seed của một mô hình đơn lẻ (0,0001–0,0004) cùng cỡ với tác dụng của nhiều đặc trưng; trung bình 5 seed
giảm độ lệch chuẩn này khoảng $\sqrt{5}$ lần. Tổng cộng 2.175 lần huấn luyện (khoảng 15 phút khi các seed chạy tuần tự).

**Giới hạn của độ ổn định.** Ngay cả với trung bình 5 seed, kết luận của các đặc trưng nằm sát ranh giới vẫn đổi khi dữ liệu
đổi ở mức $10^{-15}$: sau khi làm tròn Gold 10 chữ số thập phân (mục 9.1, D9), `school_median_lag1` chuyển từ "đóng góp riêng"
sang "gây hại" và `prog_lag2`, `prog_lag3` từ "đóng góp riêng" sang "có tín hiệu, trùng lặp". Các đặc trưng có tác dụng lớn
(`score_prior`, `cutoff_lag1`, `score_prior_delta`) giữ kết luận "đóng góp riêng" qua cả ba lần chạy có trung bình
5 seed. Vì vậy kết luận chỉ dùng để lập danh sách
ứng viên; quyết định cuối thuộc bước chọn tiến dần.

| Phép đo | Định nghĩa |
| --- | --- |
| Khuyết | Tỷ lệ giá trị khuyết |
| Spearman với nhãn | Tương quan hạng với `cutoff_rank` |
| Spearman với phần dư | Tương quan hạng với `cutoff_rank − prog_prior`: phần nhãn quán tính chưa giải thích |
| Thêm một | $\text{RMSE}(\text{nền}) - \text{RMSE}(\text{nền} + \text{đặc trưng})$, nền là {`prog_prior`, `is_new_program`}. Riêng `prog_prior` so với mô hình hằng số, `is_new_program` so với {`prog_prior`} |
| Bỏ một | $\text{RMSE}(\text{toàn bể} - \text{đặc trưng}) - \text{RMSE}(\text{toàn bể})$ |
| CI 95% | Bootstrap theo cụm trường, 500 lần, vì các chương trình cùng trường không độc lập |

Gain dương nghĩa là đặc trưng có ích. Kết luận lấy theo thứ tự:
1. **đóng góp riêng:** cận dưới CI của *bỏ một* > 0 (bỏ đi thì mô hình tệ hơn chắc chắn);
2. **gây hại:** cận trên CI của *bỏ một* < 0, hoặc cận trên CI của *thêm một* < 0;
3. **có tín hiệu, trùng lặp:** cận dưới CI của *thêm một* > 0 (có ích riêng lẻ, nhưng thông tin đã có trong đặc trưng khác);
4. **không đo được tác dụng:** còn lại.

Kết luận chỉ để **lập danh sách ứng viên** cho bước chọn đặc trưng (mục 6.2): ứng viên gồm các đặc trưng "đóng góp riêng" và
"có tín hiệu, trùng lặp", trừ hai đặc trưng nền. RMSE ngoài mẫu trên năm phát triển: hằng số 0,3582; nền 0,2211; toàn bể
0,1896.

| Kết luận | Số đặc trưng | Đặc trưng |
| --- | --- | --- |
| đóng góp riêng | 10 | `cutoff_lag1`, `score_prior`, `score_prior_delta`, `score_density_at_prior`, `school_min_lag1`, `school_major_city`, `major_median_lag1`, `major_change_lag12`, `group_mean_lag1`, `inter_school_major` |
| có tín hiệu, trùng lặp | 16 | `prog_prior`, `is_new_program`, `prog_lag2`, `prog_lag3`, `prog_mean_lag13`, `prog_std_lag13`, `prog_history_years`, `cutoff_floor_lag1`, `cutoff_rows_lag1`, `num_blocks`, `num_blocks_listed`, `block_population_ratio`, `delta_prog_school`, `inter_prior_school`, `major_mean_lag1`, `delta_prog_major` |
| gây hại | 6 | `block_science_share`, `school_median_lag1`, `school_max_lag1`, `school_change_lag12`, `group_n_lag1`, `trend_group_yoy` |
| không đo được tác dụng | 11 | `prog_change_lag12`, `weighted_subject`, `school_mean_lag1`, `school_std_lag1`, `school_n_lag1`, `major_n_lag1`, `major_std_lag1`, `delta_major_group`, `trend_school_yoy`, `trend_major_yoy`, `trend_major_yoy_clean` |

**Đặc trưng có ngữ nghĩa và đặc trưng chỉ có đóng góp kỹ thuật.** `score_prior`, `prog_prior`, `prog_lag2/3`, `cutoff_lag1`
và `school_major_city` có diễn giải trực tiếp (quán tính, độ khó đề, mức điểm thô, địa lý). `inter_school_major`,
`delta_prog_school` không có ý nghĩa riêng ngoài các thành phần, nhưng có đóng góp vì giúp mô hình cây biểu diễn tương tác và
vị trí tương đối bằng ít lần chia hơn.

Các cặp trùng lặp mạnh (|Spearman| > 0,9) trên tập huấn luyện: `trend_major_yoy`–`trend_major_yoy_clean` 1,000;
`school_mean_lag1`–`school_median_lag1` 0,982; `prog_prior`–`inter_prior_school` 0,969; `prog_lag2`–`prog_mean_lag13` 0,968;
`major_mean_lag1`–`major_median_lag1` 0,959; `prog_prior`–`score_prior` 0,941.

### 5.6 Mô hình phân phối và xác suất

**Không gian mô hình.** Hai phương án, chọn bằng dữ liệu (mục 6.4):
- **raw:** $\text{cutoff\_rank} \mid \mathbf{features} \sim \mathcal{N}(\mu, \sigma^2)$, cắt về $[0, 1]$;
- **logit:** $\operatorname{logit}(\text{cutoff\_rank}) = \ln\frac{\text{cutoff\_rank}}{1 - \text{cutoff\_rank}} \mid \mathbf{features}
  \sim \mathcal{N}(\mu, \sigma^2)$, với $\text{cutoff\_rank}$ được kẹp vào $[10^{-4}, 1 - 10^{-4}]$ trước khi biến đổi.

Bản phát hành dùng **logit**. Ký hiệu $g$ là phép biến đổi của không gian đã chọn ($g = \operatorname{logit}$).

**Thành phần** (mỗi thành phần là một `SeedEnsemble` 5 seed).
- $\hat\mu$: LightGBM hồi quy bình phương sai số trên $g(\text{cutoff\_rank})$.
- $\widehat{\text{quantile}}_{0.1}, \widehat{\text{quantile}}_{0.5}, \widehat{\text{quantile}}_{0.9}$: LightGBM hồi quy phân vị
  (pinball loss), sắp xếp lại nếu cắt nhau.
- **Hiệu chỉnh conformal (CQR).** Trên dự báo ngoài mẫu năm $\text{year}-1$, mỗi mẫu có điểm phù hợp

  $$\text{conformity}_{\text{sample}} = \max\left(\widehat{\text{quantile}}_{0.1,\text{sample}} - g(\text{cutoff\_rank}_{\text{sample}}),\
  g(\text{cutoff\_rank}_{\text{sample}}) - \widehat{\text{quantile}}_{0.9,\text{sample}}\right)$$

  $\widehat{\text{correction}}$ là phần tử thứ $\lceil (\text{sample\_count}+1)\cdot 0{,}8\rceil$ của $\text{conformity}$ đã
  sắp xếp, và khoảng năm $\text{year}$ là

  $$[\text{lower}, \text{upper}] = g^{-1}\!\left([\widehat{\text{quantile}}_{0.1} - \widehat{\text{correction}},\
  \widehat{\text{quantile}}_{0.9} + \widehat{\text{correction}}]\right)$$

  Giả định: sai số của hai năm liền kề hoán đổi được; giả định này được kiểm tra bằng độ bao phủ từng năm (mục 6.5).
- $\sigma$: một trong hai cách, chọn bằng dữ liệu (mục 6.4):
  - `interval`: $\sigma = \left(g(\text{upper}) - g(\text{lower})\right) / \left(2\,\Phi^{-1}(0{,}9)\right)$, riêng cho từng chương trình;
  - `residual`: độ lệch chuẩn sai số ngoài mẫu năm trước trong không gian $g$, chung cho mọi chương trình.

  Bản phát hành dùng `interval`.

**Kịch bản.** $\text{lower}$ là kịch bản cạnh tranh (phân vị điểm chuẩn nhỏ, tức lấy top cao), $\text{upper}$ là kịch bản
hạ nhiệt.

**Xác suất trúng tuyển.** Thí sinh có phân vị $\text{student\_rank}_{\text{student},\text{block},\text{year}} =
\text{rank}_{\text{block},\text{year}}(\text{score}_{\text{student},\text{block},\text{year}})$ đỗ khi phân vị của mình không lớn
hơn phân vị điểm chuẩn. Vì $g$ đồng biến,

$$\begin{aligned}
\text{probability}_{\text{student},\text{program},\text{block},\text{year}}
&= \mathbb{P}\left(\text{cutoff\_rank}_{\text{program},\text{year}} \ge \text{student\_rank}_{\text{student},\text{block},\text{year}}\right) \\
&= \mathbb{P}\left(g(\text{cutoff\_rank}_{\text{program},\text{year}}) \ge g(\text{student\_rank}_{\text{student},\text{block},\text{year}})\right) \\
&= \boxed{\Phi\!\left(\frac{\mu_{\text{program},\text{year}} - g(\text{student\_rank}_{\text{student},\text{block},\text{year}})}{\sigma_{\text{program},\text{year}}}\right)}
\end{aligned}$$

- Nhiều tổ hợp: $\text{probability}_{\text{student},\text{program},\text{year}} = \max_{\text{block}}
  \text{probability}_{\text{student},\text{program},\text{block},\text{year}}$ trên các tổ hợp của chương trình mà thí sinh có điểm.
- Phân tầng chỉ dựa trên $\text{probability}$: an toàn $\ge 0{,}8$; cạnh tranh $[0{,}5;\ 0{,}8)$; rủi ro cao $< 0{,}5$.
- Năm chưa có phổ điểm: $\text{student\_rank}$ tính trên phổ điểm gần nhất, kết quả có cờ `rank_from_proxy_cdf` và phải hiển
  thị cho người dùng.

**Hậu kiểm xác suất bằng nhãn thay thế.** Không có dữ liệu đỗ/trượt của thí sinh. Với mỗi chương trình-năm có nhãn, sinh thí
sinh ảo ở các mức $\text{student\_rank}$ của một lưới, và gán $\text{proxy\_admitted} = \mathbb{1}\{\text{student\_rank} \le
\text{cutoff\_rank}_{\text{program},\text{year}}\}$. Xác suất dự báo ngoài mẫu được đối chiếu với nhãn này bằng Brier score,
log loss và sai số hiệu chỉnh kỳ vọng (ECE, 10 bin). Hai lưới:
- `RANK_GRID`: $\{0{,}01;\ 0{,}02;\ \dots;\ 0{,}99\}$, 99 điểm cách đều. Không dùng 0 và 1 vì ở hai đầu nhãn luôn là 1 hoặc 0, chỉ
  làm đẹp chỉ số;
- `LOG_RANK_GRID`: 60 điểm cách đều theo thang log từ $10^{-4}$ đến 0,99, nhấn vào vùng thí sinh điểm cao.

## 6. Hiệu chỉnh mô hình (`model-training.ipynb`)

### 6.1 Mục đích và giao thức

`scripts-processing/notebooks/model-training.ipynb` hiệu chỉnh mọi chỉ số của mô hình (tập đặc trưng, siêu tham số, không gian
phân phối, cách tính $\sigma$) và đánh giá kết quả. Danh sách ứng viên đọc trực tiếp từ `reports/feature_analysis.json`; kết
quả ghi vào `reports/model_training.json`. Pipeline (`python -m admission_core train`) chạy lại cùng quy trình bằng mã của
Modeler, với danh sách ứng viên chép vào `model.candidate_features` của cấu hình; mục 6.7 đối chiếu hai kết quả.

| Bước | Nội dung | Tiêu chí | Dữ liệu |
| --- | --- | --- | --- |
| 0 | So sánh K-fold ngẫu nhiên với cửa sổ mở rộng theo năm | RMSE | năm phát triển |
| 1 | Chọn đặc trưng tiến dần | RMSE, CI bootstrap | năm phát triển |
| 2 | Lưới siêu tham số | RMSE | năm phát triển |
| 3 | Không gian phân phối × cách tính $\sigma$ | log loss của xác suất trên nhãn thay thế | năm phát triển |
| 4 | Độ bao phủ CQR | độ bao phủ khoảng 80% | năm phát triển |
| 5 | Đánh giá một lần, cổng chất lượng | mục 6.5 | **holdout** |
| 6 | Đối chiếu với điểm chuẩn thật năm dự báo | sai số trên thang điểm | năm 2026 |

Nguyên tắc:
1. **Cửa sổ mở rộng theo năm.** Dự báo năm $\text{year}$ bằng mô hình học từ các năm $< \text{year}$. Mỗi năm được đánh giá
   cần một mô hình riêng.
2. **Năm phát triển** 2019–2023 (`evaluation.development_years`) dùng cho mọi quyết định; **năm holdout** 2024–2025
   (`evaluation.holdout_years`) chỉ dùng một lần ở bước 5. Đổi năm holdout sau khi đã xem kết quả holdout làm mất tính độc
   lập của đánh giá.
3. **Mốc so sánh bắt buộc:** lag-1 (`prog_prior`). Mô hình chỉ có giá trị khi tốt hơn mốc này.
4. **Suy luận thống kê:** khoảng tin cậy 95% bằng bootstrap theo cụm trường, 500 lần.
5. **Mỗi mô hình là `SeedEnsemble` 5 seed** (mục 5.5), cả khi đánh giá lẫn khi phát hành.
6. **Tái lập được:** thứ tự dòng cố định theo `(school_id, score_code, score_year)` (lấy mẫu con của LightGBM phụ thuộc thứ
   tự dòng) và Gold làm tròn 10 chữ số thập phân (mục 9.1, D9), nên notebook và pipeline nhận cùng một bảng huấn luyện.

### 6.2 Kết quả hiệu chỉnh: kiểu kiểm định và chọn đặc trưng

**K-fold ngẫu nhiên không dùng được.** Trên toàn bể đặc trưng, RMSE năm phát triển là 0,1370 với K-fold ngẫu nhiên và
0,1897 với cửa sổ theo năm. K-fold lạc quan hơn 28% vì cùng một chương trình ở năm sau lọt vào tập huấn luyện.

**Chọn tiến dần.** Bắt đầu từ nền {`prog_prior`, `is_new_program`} (tương đương mốc lag-1). Mỗi vòng thêm ứng viên làm giảm RMSE
nhiều nhất, chỉ nhận khi cận dưới CI 95% của mức giảm lớn hơn 0. Có 24 ứng viên (mục 5.5).

| Vòng | Đặc trưng thêm vào | Gain [CI 95%] | RMSE |
| --- | --- | --- | --- |
| nền | `prog_prior`, `is_new_program` | | 0,2211 |
| 1 | `score_prior` | 0,0128 [0,0091; 0,0164] | 0,2083 |
| 2 | `prog_lag3` | 0,0062 [0,0040; 0,0089] | 0,2021 |
| 3 | `delta_prog_school` | 0,0055 [0,0036; 0,0076] | 0,1966 |
| 4 | `cutoff_lag1` | 0,0030 [0,0019; 0,0041] | 0,1937 |
| 5 | `major_mean_lag1` | 0,0022 [0,0012; 0,0032] | 0,1914 |
| 6 | `score_density_at_prior` | 0,0014 [0,0009; 0,0019] | 0,1900 |
| dừng | ứng viên tốt nhất `num_blocks_listed` | 0,0008 [−0,0009; 0,0023] | |

**Tập đặc trưng phát hành (8):** `prog_prior`, `is_new_program`, `score_prior`, `prog_lag3`, `delta_prog_school`,
`cutoff_lag1`, `major_mean_lag1`, `score_density_at_prior`. RMSE 0,1900, gần bằng toàn bể 43 đặc trưng (0,1897).

`prog_lag2` có tín hiệu riêng lớn (thêm một 0,0082) nhưng không được chọn: mức giảm RMSE khi thêm nó giảm dần qua các vòng
(0,0082 ở vòng 1; 0,0055 sau khi có `prog_lag3`; 0,0006 ở vòng cuối), vì các đặc trưng đã chọn mang cùng thông tin trễ xa.
Tương tự, `inter_school_major` có đóng góp riêng trong mục 5.5 nhưng sau khi có `major_mean_lag1` thì mức giảm của nó về 0.
Chọn tiến dần trả lời câu hỏi khác với *bỏ một*: "thêm vào tập hiện tại có ích không", không phải "bỏ khỏi toàn bể có hại
không".

**Độ bền của tập đặc trưng.** Qua ba lần chạy có trung bình 5 seed (trước và sau khi loại dòng hệ số, trước và sau khi làm tròn
Gold), bốn đặc trưng đầu tiên được chọn theo cùng thứ tự: `score_prior`, `prog_lag3`, `delta_prog_school`, `cutoff_lag1`. Các
vòng sau có mức giảm cỡ 0,001–0,002, cùng cỡ với chênh lệch giữa các ứng viên tốt nhất, nên đặc trưng ở các vòng này kém ổn
định hơn (`major_mean_lag1` hoặc `inter_school_major` ở vòng 5; mục 9.2).

### 6.3 Kết quả hiệu chỉnh: siêu tham số

Lưới `model.search_space`: `num_leaves` ∈ {7, 15, 31}, `min_child_samples` ∈ {20, 80}, `n_estimators` ∈ {200, 400, 800};
`learning_rate` 0,03, `subsample` 0,8, `colsample_bytree` 0,8, `reg_lambda` 1.

| `num_leaves` | `min_child_samples` | `n_estimators` | RMSE |
| --- | --- | --- | --- |
| **31** | **20** | **200** | **0,18665** |
| 15 | 20 | 200 | 0,18684 |
| 15 | 20 | 400 | 0,18734 |
| 31 | 20 | 400 | 0,18821 |
| 7 | 20 | 400 | 0,18857 |

Năm cấu hình tốt nhất đều có `min_child_samples` = 20 và khác nhau dưới 0,002 RMSE; cấu hình tệ nhất của lưới có RMSE
0,2009.

**Độ bền của tinh chỉnh** (mục 2b của notebook):
- **Tinh chỉnh có tác dụng thật.** Trên cùng 8 đặc trưng, $\text{RMSE}(\text{tham số mặc định}) - \text{RMSE}(\text{tham số đã
  chọn}) = 0{,}0034$, CI 95% $[0{,}0024;\ 0{,}0044]$.
- **Tập đặc trưng phụ thuộc tham số.** Chạy lại bước chọn tiến dần với tham số đã chọn (31 / 20 / 200) cho 7 đặc trưng:
  `prog_prior`, `is_new_program`, `score_prior`, `cutoff_lag1`, `prog_mean_lag13`, `group_mean_lag1`,
  `score_density_at_prior`, RMSE năm phát triển 0,1864 so với 0,1867 của tập phát hành cùng tham số. Hai tập chung
  `score_prior`, `cutoff_lag1`, `score_density_at_prior`; phần còn lại thay thế được cho nhau (`prog_lag3` ↔
  `prog_mean_lag13`: thông tin trễ xa; `delta_prog_school`, `major_mean_lag1` ↔ `group_mean_lag1`: mặt bằng trường, ngành,
  nhóm ngành). Kết luận: **loại thông tin** được chọn ổn định; **đặc trưng cụ thể** đại diện cho từng loại thì không.
- Tập phát hành vẫn là tập của mục 6.2 (quyết định D10, mục 9.1).

### 6.4 Kết quả hiệu chỉnh: không gian phân phối và $\sigma$

Đánh giá trên năm phát triển, lưới `RANK_GRID`:

| Phương án | Brier | Log loss | ECE |
| --- | --- | --- | --- |
| **logit / interval** | **0,0918** | **0,3016** | **0,0330** |
| logit / residual | 0,0945 | 0,3083 | 0,0420 |
| raw / interval | 0,0956 | 0,3256 | 0,0294 |
| raw / residual | 0,0995 | 0,3295 | 0,0308 |

Chọn **logit / interval** (log loss thấp nhất). Không gian logit tôn trọng miền $(0, 1)$ của nhãn; $\sigma$ theo từng chương
trình tốt hơn $\sigma$ chung. Phương án raw có ECE thấp hơn một chút nhưng log loss và Brier kém hơn.

### 6.5 Kết quả hiệu chỉnh: độ bao phủ và đánh giá holdout

**Độ bao phủ khoảng 80%:**

| Năm | Tập | Bao phủ thô | Bao phủ sau CQR | Độ rộng TB | Tỷ lệ phân vị cắt nhau |
| --- | --- | --- | --- | --- | --- |
| 2019 | phát triển | 0,650 | 0,810 | 0,496 | 0,00% |
| 2020 | phát triển | 0,457 | 0,660 | 0,429 | 0,06% |
| 2021 | phát triển | 0,574 | 0,863 | 0,514 | 0,29% |
| 2022 | phát triển | 0,711 | 0,843 | 0,420 | 0,14% |
| 2023 | phát triển | 0,784 | 0,874 | 0,411 | 0,27% |
| 2024 | holdout | 0,774 | 0,792 | 0,336 | 0,31% |
| 2025 | holdout | 0,775 | 0,784 | 0,361 | 0,00% |

CQR đưa độ bao phủ về gần 80%, nhưng năm 2020 (năm đề dễ bất thường, mục 5.1) chỉ đạt 0,660: giả định "sai số hai năm liền
kề hoán đổi được" không đúng ở năm có cú sốc.

**Đánh giá holdout (một lần, 10.022 chương trình-năm):**

| Phần | n | RMSE LightGBM | RMSE lag-1 | MAE LightGBM | MAE lag-1 |
| --- | --- | --- | --- | --- | --- |
| tổng | 10.022 | 0,1606 | 0,1763 | 0,1078 | 0,1139 |
| 2024 | 4.854 | 0,1564 | 0,1626 | 0,1018 | 0,0975 |
| 2025 | 5.168 | 0,1644 | 0,1883 | 0,1134 | 0,1293 |
| chương trình cũ | 7.972 | 0,1407 | 0,1634 | 0,0919 | 0,0985 |
| chương trình mới | 2.050 | 0,2215 | 0,2195 | 0,1694 | 0,1738 |

- $\text{RMSE}_{\text{lag-1}} - \text{RMSE}_{\text{LightGBM}} = 0{,}0157$, CI 95% $[0{,}0102;\ 0{,}0210]$.
- Mô hình thắng rõ ở chương trình cũ và ở năm 2025 (năm có điểm gãy), nhưng **không tốt hơn lag-1 ở chương trình mới**. MAE
  năm 2024 của mô hình kém lag-1 (0,1018 so với 0,0975) dù RMSE tốt hơn: mô hình giảm các sai số lớn nhưng co dự báo về giữa.
- Xác suất trên holdout: `RANK_GRID` Brier 0,0743, log loss 0,2581, ECE 0,0114; `LOG_RANK_GRID` Brier 0,0374, log loss
  0,1332, ECE 0,0066.

**Cổng chất lượng** (`quality_gate`). Bản LightGBM được phát hành khi trên holdout:
1. cận dưới CI 95% của $\text{RMSE}_{\text{lag-1}} - \text{RMSE}_{\text{LightGBM}}$ lớn hơn 0: **đạt** (0,0102);
2. độ bao phủ khoảng 80% đã hiệu chỉnh nằm trong $[0{,}72;\ 0{,}88]$: **đạt** (0,787).

Nếu không đạt, hệ thống phát hành mốc lag-1 kèm khoảng conformal đối xứng (nếu độ bao phủ của nó đạt điều kiện 2) và ghi rõ
lý do trong metadata. Nếu cả hai không đạt, hệ thống không phát hành.

### 6.6 Đối chiếu với điểm chuẩn thật năm dự báo 2026

Dữ liệu thô có điểm chuẩn THPT năm 2026 của 1.177 chương trình trong phạm vi; 708 chương trình ghép được với dòng dự báo và có
điểm chuẩn 2025. Chưa có phổ điểm 2026, nên dự báo phân vị được đổi ra điểm bằng phổ điểm 2025 và so với mốc "lấy nguyên điểm
chuẩn 2025".

| Dự báo | MAE (điểm) | Tỷ lệ sai ≤ 1 điểm | Độ lệch TB (điểm) |
| --- | --- | --- | --- |
| Mô hình (phân vị → điểm qua phổ 2025) | 1,40 | 39,1% | −0,33 |
| Điểm chuẩn 2025 giữ nguyên | 1,23 | 58,6% | 0,14 |

Trên thang điểm, mô hình **kém** mốc giữ nguyên điểm chuẩn và dự báo thấp hơn thực tế. Phép đối chiếu này lẫn hai nguồn sai
số: sai số của mô hình phân vị, và sai số do giả định phổ điểm 2026 giống 2025. Không tách được hai nguồn khi chưa có phổ điểm
2026 (mục 9).

### 6.7 Đối chiếu pipeline với notebook

Sau khi cố định thứ tự dòng (D4) và làm tròn Gold (D9), `python -m admission_core train` cho đúng kết quả của notebook: RMSE
của mọi vòng chọn đặc trưng trùng nhau đến chữ số cuối. Chạy lại `train` lần hai (bản phát hành `20261127-183513-212d07`) cho
kết quả trùng tuyệt đối lần một.

| Chỉ số (holdout) | `model-training.ipynb` | `python -m admission_core train` |
| --- | --- | --- |
| Đặc trưng | `prog_prior`, `is_new_program`, `score_prior`, `prog_lag3`, `delta_prog_school`, `cutoff_lag1`, `major_mean_lag1`, `score_density_at_prior` | `prog_prior`, `is_new_program`, `score_prior`, `prog_lag3`, `delta_prog_school`, `cutoff_lag1`, `major_mean_lag1`, `score_density_at_prior` |
| Siêu tham số | 31 / 20 / 200 | 31 / 20 / 200 |
| Phân phối | logit/interval | logit/interval |
| RMSE LightGBM | 0,1606 | 0,1606 |
| RMSE lag-1 − RMSE LightGBM [CI 95%] | 0,0157 [0,0102; 0,0210] | 0,0157 [0,0102; 0,0210] |
| Độ bao phủ khoảng 80% | 0,787 | 0,787 |
| Brier / log loss / ECE (`RANK_GRID`) | 0,0743 / 0,2581 / 0,0114 | 0,0743 / 0,2581 / 0,0114 |
| Cổng chất lượng | đạt | đạt |

## 7. BE và FE

- **BE** (`python -m admission_core serve`): nạp bản phát hành trong `models/current.json`, kiểm tra `manifest.json`, tra
  $\text{student\_rank}$ trên phổ điểm và áp công thức xác suất của mục 5.6 với $\mu$, $\sigma$, $[\text{lower}, \text{upper}]$
  của bản phát hành. Các endpoint `/api/v1`: `health`, `model`, `evaluation`, `schools`, `programs`, `cdf`, `trends`,
  `trends/keywords`, `predict`, `predict/batch`. BE không huấn luyện và không cần Spark.
- **FE** (Next.js, `frontend/`): giao diện thí sinh (xác suất, phân tầng, kịch bản), giáo viên, Trends (mô tả, ghi rõ không
  dùng trong mô hình) và MLOps (kết quả đánh giá, phạm vi dữ liệu theo `scope_reason`). Không có dữ liệu dự phòng: khi API chưa
  chạy, giao diện báo lỗi kết nối.
- Tên biến mục tiêu trong API và giao diện là `cutoff_rank`. Bản phát hành chứa `score_distribution.parquet` và
  `trends_yoy.parquet` (bản sao bảng Gold), cùng 5 tệp mô hình cho mỗi thành phần (một tệp mỗi seed).

## 8. Hạn chế đã biết

- Không có chỉ tiêu, số hồ sơ đăng ký hay dữ liệu lọc ảo. $\sigma$ hấp thụ toàn bộ phần biến động này.
- Điểm gãy cấu trúc 2025 (CT2018) làm phân vị năm 2025 không tương đương các năm trước, và đây là năm cuối có nhãn.
- Chương trình mới (không có nhãn năm trước) chỉ dự báo ngang mốc lag-1 khởi đầu lạnh.
- Độ bao phủ CQR giảm ở năm có cú sốc độ khó đề (2020: 0,660).
- Phân giải ngành dựa trên danh mục và tên chương trình. Chương trình không phân giải được vẫn có nhãn, nhưng đặc trưng ngành và
  nhóm ngành để khuyết.
- Điểm chuẩn là giá trị công bố. Điểm ưu tiên khu vực, đối tượng và điểm quy đổi chứng chỉ không có trong dữ liệu.
- **Ngoài phạm vi:** dự báo trước tháng 7, CDF tiên nghiệm từ đề thi thử, xấp xỉ chuẩn theo định lý giới hạn trung tâm cho tổ
  hợp thiếu dữ liệu (các môn trong tổ hợp tương quan với nhau), phương sai thay đổi theo tháng, các phương thức xét tuyển khác,
  và các chương trình có môn nhân hệ số.

## 9. Quyết định đã thực hiện và điểm nghi vấn

### 9.1 Quyết định đã thực hiện (chờ rà soát)

Các quyết định dưới đây được thực hiện trong đợt tái cấu trúc, mỗi quyết định kèm căn cứ dữ liệu.

| # | Quyết định | Căn cứ | Vị trí |
| --- | --- | --- | --- |
| D1 | Cleaner chỉ sửa và đánh dấu tính hợp lệ; Modeler áp phạm vi | Ranh giới module (mục 2) | `cleaner/`, `modeler/labels.py` |
| D2 | Loại dòng điểm chuẩn có môn hệ số khỏi phạm vi | Loại cho RMSE thấp hơn trên cùng tập đánh giá, CI 95% [−0,00303; −0,00003] (mục 5.2), sát ngưỡng; bốn lần chạy liên tiếp đều cho ước lượng âm | `modeler.exclude_weighted_subject: true` |
| D3 | Mỗi mô hình là trung bình 5 seed (`SeedEnsemble`) | Kết luận kiểm nghiệm đổi khi dữ liệu đổi 5 dòng; độ lệch chuẩn giữa các seed cùng cỡ tác dụng đặc trưng (mục 5.5) | `model.seeds` |
| D4 | Thứ tự dòng huấn luyện theo `(school_id, score_code, score_year)` | Cùng dữ liệu, thứ tự khác cho RMSE nền 0,22653 thay vì 0,22593 (lần chạy trước khi loại dòng hệ số) | `modeler/run.py: load_gold` |
| D5 | Làm tròn mức điểm truy vấn 9 chữ số trước khi tra phổ điểm | Trung bình 24.050000000000004 tra sai mốc 24,05 (5 chương trình-năm) | `rank_lookup`, `RankLookup.rank` |
| D6 | Chọn đặc trưng theo từng đặc trưng, ứng viên lấy từ kết luận kiểm nghiệm | Mục 5.5, 6.2 | `model.candidate_features` |
| D7 | Không dùng Google Trends trong mô hình; giữ trong Cleaner và giao diện | 0/4 đặc trưng có ích (mục 5.4) | — |
| D10 | Giữ tập đặc trưng chọn với tham số mặc định, dù chọn lại với tham số đã tinh chỉnh cho tập khác (RMSE phát triển 0,1864 so với 0,1867) | Holdout đã được dùng một lần để đánh giá tập này; đổi tập rồi đánh giá lại trên chính holdout đó làm mất tính độc lập. Quy trình lặp (chọn, tinh chỉnh, chọn lại đến khi ổn định) phải được chốt trước lần đánh giá holdout kế tiếp | mục 6.3 |
| D9 | Làm tròn mọi cột số thực của Gold đến 10 chữ số thập phân | Spark và pandas cộng theo thứ tự khác nhau, lệch ~1e-15 ở 5.302 dòng `prog_prior`; lệch này đổi ngưỡng chia của LightGBM và làm vòng chọn cuối (gần hòa) cho kết quả khác. Sau khi làm tròn, Gold của hai bản trùng nhau từng bit | `GOLD_DECIMALS` |
| D8 | Huấn luyện 5 seed **tuần tự** | Đã thử chạy song song (5 luồng × `n_jobs` 4): kết quả không đổi nhưng chậm gấp khoảng 3 lần (`feature-analysis` 2.688 s so với 876 s) do CPU quá tải | `SeedEnsemble.fit` |

### 9.2 Điểm nghi vấn (chờ hướng dẫn)

| # | Điểm nghi vấn | Căn cứ | Lựa chọn hiện tại |
| --- | --- | --- | --- |
| 1 | **Mô hình kém mốc giữ nguyên điểm chuẩn trên dữ liệu 2026** | MAE 1,40 so với 1,23 điểm; mô hình dự báo thấp 0,33 điểm (mục 6.6). Có thể do phổ điểm 2026 khác 2025, hoặc do mô hình phân vị | Giữ thang phân vị; chờ phổ điểm 2026 để tách hai nguồn sai số. Cân nhắc cho BE hiển thị cả hai dự báo khi năm chưa có phổ điểm |
| 2 | Độ ổn định của kết luận kiểm nghiệm và của các vòng chọn cuối | Trung bình 5 seed giảm nhưng không triệt tiêu dao động; làm tròn Gold ở mức $10^{-15}$ vẫn đổi kết luận của `school_median_lag1`, `prog_lag2`, `prog_lag3` (mục 5.5); vòng 5 của bước chọn đổi giữa `major_mean_lag1` và `inter_school_major` (mục 6.2) | 5 seed. Phương án mạnh hơn: nhiều seed hơn, hoặc lặp lại cả bước chọn trên các tập seed khác nhau |
| 3 | Quy tắc kết luận ưu tiên *bỏ một* | `major_change_lag12` có *thêm một* −0,0016 (CI dưới 0) nhưng vẫn là "đóng góp riêng" vì *bỏ một* dương | Giữ thứ tự quy tắc; bước chọn tiến dần là nơi quyết định cuối |
| 4 | Năm 2025 là năm có điểm gãy, lại là năm cuối có nhãn và nằm trong holdout | Tỷ lệ thí sinh A02 2025/2024 là 0,017, D07 là 0,077 (mục 5.1) | Gộp CT2018 và CT2006 thành một phổ điểm; chưa có xử lý riêng |
| 5 | `block_population_ratio` chỉ biến thiên mạnh ở 2025 | Trên năm phát triển không có năm điểm gãy để kiểm nghiệm | Không được chọn (mục 6.2) |
| 6 | Google Trends không có tác dụng | 0/4 đặc trưng có ích (mục 5.4) | Cần quyết định có tiếp tục thu thập hay đổi cách đo (cửa sổ khác, truy vấn neo chung) |
| 7 | Mọi chuỗi Trends có đỉnh bằng 100 | Mâu thuẫn với số liệu bản 4.0 (80% đỉnh < 100) | Ghi theo dữ liệu hiện tại; chưa rõ cách Fetcher thu thập |
| 8 | Phân giải ngành mơ hồ | 426/562 mã mơ hồ chỉ khác nhóm ngành; 11.252 chương trình-năm không có ngành | Để khuyết. Phương án khác: gán ngành khi mọi ứng viên cùng tên, để khuyết riêng nhóm ngành |
| 9 | Nhãn của chương trình nhiều dòng điểm chuẩn | 2.385 chương trình-năm có 2–8 dòng | Trung bình trên cặp (dòng, tổ hợp). Phương án khác: lấy dòng thấp nhất (ngưỡng dễ nhất cho thí sinh) |
| 10 | `cutoff_mean` lấy trung bình trên dòng hay trên cặp | Bản 4.0 ghi "trên cặp"; bản hiện tại tính trên dòng | Trên dòng (mục 5.2) |
| 11 | Chương trình mới | Mô hình không tốt hơn lag-1 khởi đầu lạnh (RMSE 0,2215 so với 0,2195) | Dùng chung một mô hình. Trọng số 0,5/0,5 của $\text{cold\_start}$ chưa được kiểm nghiệm |
| 12 | MAE 2024: mô hình kém lag-1 | MAE 0,1018 so với 0,0975, dù RMSE tốt hơn | Cổng chất lượng chỉ dùng RMSE |
| 13 | Độ bao phủ CQR năm có cú sốc | 2020: 0,660 | Hiệu chỉnh bằng năm trước. Phương án khác: hiệu chỉnh trên nhiều năm trước gộp lại |
| 14 | Lưới hậu kiểm xác suất | Brier 0,0743 (`RANK_GRID`) so với 0,0374 (`LOG_RANK_GRID`) | Chọn phân phối bằng `RANK_GRID`; báo cáo cả hai |
| 15 | Thứ tự chọn đặc trưng và siêu tham số | Chọn lại với tham số đã tinh chỉnh cho tập khác ở 3/8 đặc trưng (mục 6.3) | Giữ tập hiện tại (D10). Đề xuất: chốt quy trình lặp chọn–tinh chỉnh trước lần đánh giá holdout kế tiếp, hoặc báo cáo tập đặc trưng theo **loại thông tin** thay cho từng đặc trưng |
| 16 | Ngưỡng phân tầng 0,8 / 0,5 | Chưa có căn cứ dữ liệu | Giữ như bản 4.0 |
| 17 | `school_major_city` là biến phân loại mã hóa số 0/1/2 | LightGBM xử lý như biến có thứ tự | Không vào tập phát hành, nên chưa ảnh hưởng |
| 18 | Danh sách chương trình năm dự báo chép từ 2025 | 2026 có 1.177 chương trình trong phạm vi, chỉ 708 ghép được | Chương trình mới của năm dự báo chưa được phục vụ |
| 19 | Hợp đồng dữ liệu của Fetcher | Fetcher được giả định có sẵn (mục 3) | Theo các tệp hiện có trong `data-raw/` |
| 20 | Fetcher `get_topics.py` còn đọc `data-cleaned/` | Đầu ra của các script làm sạch pandas đã xóa; tệp vẫn còn trên đĩa | Giữ `data-cleaned/`; chuyển sang `lakehouse/silver/` khi thiết kế Fetcher |

## 10. Thay đổi so với bản 4.0

- Tổ chức lại theo ba module hệ thống Fetcher, Cleaner, Modeler thay cho bốn "module toán". Nội dung của Module 1 (Trends),
  Module 2 (phổ điểm), Module 3 (nhãn và đặc trưng) chuyển vào mục 5 theo loại dữ liệu; Module 4 (xác suất) chuyển vào mục 5.6
  và mục 7.
- Cleaner bằng Spark thay cho các script pandas trong `scripts-processing/unit-scripts/`, đọc từ `data-raw/` (mục 4.5).
  Modeler bằng Spark (`src/admission_core/modeler/`) thay cho `cdf.py`, `cutoffs.py`, `trends.py`, `features.py`,
  `training.py`, `pipeline.py`. Biến mục tiêu đổi tên từ `R_star` thành `cutoff_rank`.
- Mỗi loại dữ liệu có ba phần: đặc điểm, đặc trưng dự đoán, kết quả kiểm nghiệm thực tế. Bể ứng viên mở rộng từ 27 lên 43 đặc
  trưng. Lựa chọn đặc trưng theo **từng đặc trưng** thay cho theo nhóm. Mỗi mô hình là trung bình 5 seed.
- Loại các dòng điểm chuẩn có môn nhân hệ số khỏi phạm vi (mục 5.2).
- Tập đặc trưng phát hành, siêu tham số, không gian phân phối (logit) và cách tính $\sigma$ (`interval`) được hiệu chỉnh bằng
  `model-training.ipynb` (mục 6). Thêm đối chiếu với điểm chuẩn thật năm 2026.
- Sửa ba lỗi:
  - $\text{rank} = 1 - \widehat{\text{CDF}}(\text{score\_value}^-)$, không phải $1 - \widehat{\text{CDF}}(\text{score\_value})$ (mục 5.1);
  - ví dụ $\text{smoothing} = 1$, $B = 0$ cho $\text{yoy} = \ln(\text{scale}\cdot A + 1)$, không phải $\ln A$ (mục 5.4);
  - "Siêu Params" thành "siêu tham số".
- Cập nhật số liệu Trends: mọi chuỗi có đỉnh bằng 100 (bản 4.0 ghi 80% chuỗi có đỉnh < 100).
- Thêm mục 9: quyết định đã thực hiện và điểm nghi vấn.
