# Đặc tả bài toán: Khung mô hình ước lượng xác suất trúng tuyển đại học dựa trên phân vị

**Nguyên tắc:** dữ liệu và cơ sở toán học là căn cứ quyết định. Mọi giả định phải kiểm tra được trên dữ liệu. Mọi lựa chọn
đặc trưng, siêu tham số và ngưỡng đều được quyết định bằng kiểm định ngoài mẫu theo thời gian. Mọi con số trong tài liệu
lấy từ kết quả chạy thật: `reports/clean_audit.json` (Cleaner), `scripts-processing/notebooks/feature-analysis.ipynb` →
`reports/feature_analysis.json`, `scripts-processing/notebooks/target-parametrization.ipynb` (so hai cách đặt mục tiêu), và pipeline (`python -m admission_core data` → `reports/modeler_audit.json`; `python -m admission_core train` → `reports/evaluation.json` cùng bản phát hành trong `models/releases/`). Hai notebook chỉ đọc lakehouse và gọi hàm của gói `admission_core`, không có cài đặt riêng. Các số không có trong các tệp đó được tính lại bằng `scripts-processing/verify_spec_numbers.py` → [reports/spec_verification.json](../../reports/spec_verification.json). Mỗi đoạn có số liệu có dòng *Minh chứng* kèm đường dẫn tới tệp kết quả. Số của bản 5.0–5.4 là lịch sử, không còn trong tệp kết quả hiện tại, và được ghi rõ là lịch sử.

**Cách đọc tài liệu.** Mỗi mục trình bày theo thứ tự: hệ thống làm gì, vì sao làm như vậy, ví dụ, rồi số liệu. Ví dụ nào không
lấy từ dữ liệu được ghi rõ là *minh họa*; mọi con số khác đều có dòng *Minh chứng*.

## 0. Thuật ngữ và ký hiệu

- **Biến mục tiêu (target):** giá trị mô hình học để dự đoán. Giá trị quan sát được gọi là *ground truth*. Ở đề tài này biến
  mục tiêu là $\text{cutoff\_rank}$: điểm chuẩn của một chương trình nằm ở mức "top bao nhiêu phần trăm thí sinh".
- **Đầu ra (output):** giá trị mô hình sinh ra, ký hiệu có dấu mũ, ví dụ $\widehat{\text{quantile}}$.
- **Thang phân vị.** Thay vì nói "điểm chuẩn 24 điểm", hệ thống nói "điểm chuẩn ở mức top 12% thí sinh của tổ hợp" (*minh
  họa*). Lý do: cùng 24 điểm nhưng mỗi năm đề khó dễ khác nhau, nên 24 điểm năm này không tương đương 24 điểm năm khác (mục 1,
  5.1). Phân vị thì so sánh được giữa các năm.
- **Ngoài mẫu theo thời gian (out-of-time):** dự báo năm $\text{year}$ bằng mô hình chỉ học từ dữ liệu có trước năm $\text{year}$.
  Ví dụ: để chấm dự báo năm 2022, mô hình chỉ được học 2016–2021. Cách này mô phỏng đúng tình huống thật: lúc dự báo, chưa
  ai biết điểm chuẩn năm nay. Nếu trộn các năm ngẫu nhiên, mô hình "nhìn trước" tương lai và cho kết quả đẹp giả (mục 6.2).
- **Năm phát triển, năm holdout:** năm dùng để ra mọi quyết định, và năm chỉ dùng một lần cho đánh giá cuối (mục 6). Giống
  đề luyện tập và đề thi thật: được luyện bao nhiêu lần tùy ý trên năm phát triển (2019–2023), nhưng chỉ "thi" một lần trên
  năm holdout (2024–2025). Nếu xem kết quả holdout rồi sửa mô hình, holdout không còn là bài thi độc lập.
- **Mốc lag-1:** cách dự báo đơn giản nhất, "năm nay giống năm ngoái": phân vị điểm chuẩn năm nay bằng đúng phân vị năm
  trước của chính chương trình. Mọi mô hình phải được so với mốc này; nếu không hơn được lag-1 thì mô hình không có ích.
- **RMSE:** căn bậc hai của trung bình bình phương sai số, tính trên thang phân vị. RMSE 0,17 nghĩa là dự báo thường lệch cỡ
  17 điểm phần trăm phân vị. Càng nhỏ càng tốt.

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

**Tên đề tài:** Framework dự đoán khả năng trúng tuyển Đại học tại Việt Nam dựa trên dữ liệu công khai:
tích hợp điểm chuẩn, phổ điểm thi và mức quan tâm tìm kiếm trực tuyến.

**Bối cảnh và khoảng trống nghiên cứu.** Đề tài xuất phát từ hai hạn chế của các mô hình dự đoán trúng tuyển hiện có:
- **Phụ thuộc dữ liệu nội bộ của nhà trường.** Các mô hình dựa nhiều vào yếu tố phía trường như **chỉ tiêu tuyển sinh** và **số
  hồ sơ đăng ký**. Đây là dữ liệu nội bộ, thường không công khai, nên người dùng bên ngoài (thí sinh, phụ huynh, giáo viên)
  khó áp dụng các mô hình này trong thực tế.
- **Chưa sát bối cảnh Việt Nam.** Tổng quan 25 nghiên cứu AI trong tuyển sinh đại học (`civan2026`) không có nghiên cứu Việt Nam nào dự báo điểm chuẩn hay xác suất trúng tuyển (3 nghiên cứu Việt Nam đều là chatbot tư vấn). Bối cảnh Việt Nam lại khó: phương thức xét tuyển đa
  dạng và khác nhau giữa các trường, còn độ khó đề và quần thể thí sinh thay đổi theo năm (mục 5.1).

*Nguồn:* `phung2026` (chỉ tiêu, số hồ sơ) và `sharma2026` (hồ sơ trong hệ thống của trường) cho ý thứ nhất; `civan2026` cho ý
thứ hai; phần mô tả độ khó đề và quần thể thí sinh là của nhóm, căn cứ mục 5.1. Phương thức đa dạng và khác nhau giữa các trường,
đo trên 131.716 dòng điểm chuẩn hợp lệ của Silver: 16 tên phương thức; `Điểm thi THPT` chiếm 58,1% số dòng; 70,9% trong 423
trường dùng hơn một phương thức (trung vị 3, tối đa 10). Báo cáo, tóm tắt, slide chỉ dùng thứ tự "điểm thi công bố trước điểm chuẩn" (mã chỉ dựa vào thứ tự
này: nhãn năm trước, phổ điểm mới nhất, Trends tháng 1–6); tên tháng 7, 8 (ở mọi bản, kể cả đặc tả) chỉ còn ở đỉnh Trends (1,45 và 1,41 lần trung bình, mục 5.4). *Minh chứng:*
[spec_verification.json](../../reports/spec_verification.json) (`mục 4.2 (Điểm chuẩn)`: `valid_admission_methods`,
`valid_share_national_exam_pct`, `schools_more_than_one_method_pct`; `mục 3, 4.4 (Trends)`: `seasonality_profile_2004_2025`).

Từ đó, đề tài **chỉ dùng dữ liệu công khai bên ngoài nhà trường, trong bối cảnh Việt Nam**, gồm ba nguồn:

| Nguồn | Dữ liệu cụ thể | Mục |
| --- | --- | --- |
| Thông tin tuyển sinh các năm trước | Điểm chuẩn công bố, tổ hợp, ngành, trường | 4.2, 4.3, 5.2, 5.3 |
| Phổ điểm thi của thí sinh các năm trước | Điểm từng thí sinh kỳ thi tốt nghiệp THPT | 4.1, 5.1 |
| Mức quan tâm của xã hội tới ngành nghề và thông tin tuyển sinh | Chỉ số Google Trends của trường, ngành, nhóm ngành | 3, 4.4, 5.4 |

Không nguồn nào cần chỉ tiêu hay số hồ sơ đăng ký của trường. Hệ quả là mọi biến động cung cầu của từng chương trình dồn vào độ
bất định của dự báo (mục 8.1).

Cho thí sinh $\text{student}$ có điểm thi $\text{score}_{\text{student},\text{block},\text{year}}$ theo tổ hợp $\text{block}$ tại
kỳ thi tốt nghiệp THPT năm $\text{year}$. Bài toán ước lượng xác suất thí sinh trúng tuyển vào chương trình $\text{program}$:

$$\text{probability}_{\text{student},\text{program},\text{year}} =
\mathbb{P}\left(\text{score}_{\text{student},\text{block},\text{year}} \ge \text{cutoff}_{\text{program},\text{year}}\right)$$

**Đọc công thức.** Thí sinh đỗ khi điểm của mình không thấp hơn điểm chuẩn. Ở thời điểm dự báo, điểm của thí sinh **đã
biết** (điểm thi công bố trước), nhưng điểm chuẩn **chưa biết** (công bố sau). Vì vậy xác suất đến hoàn toàn từ độ bất định của
điểm chuẩn: hệ thống dự báo một **phân phối** cho điểm chuẩn (giá trị khả dĩ nhất và mức dao động quanh nó), rồi tính xem
điểm của thí sinh vượt điểm chuẩn với xác suất bao nhiêu.

Điểm thô của các năm không so sánh được vì độ khó đề thay đổi. Ví dụ từ dữ liệu (mục 5.1): tỷ lệ thí sinh khối A00 đạt từ 24
điểm là 0,8% năm 2018 nhưng 23,7% năm 2020. Cùng 24 điểm, năm 2018 là nhóm rất giỏi, năm 2020 là gần một phần tư thí sinh.
Bài toán vì thế được giải trên **thang phân vị**: dự báo phân phối của phân vị điểm chuẩn
$\text{cutoff\_rank}_{\text{program},\text{year}}$ rồi so với phân vị của thí sinh. Một chương trình thường lấy "top bao
nhiêu phần trăm" khá ổn định qua các năm, kể cả khi điểm thô nhảy mạnh.

**Phạm vi:**
- Chỉ xét phương thức `Điểm thi THPT`, trường có loại hình `Đại học`, điểm chuẩn thang 30 trong $[0, 30]$, không có môn
  nhân hệ số (mục 5.2).
- Nhãn từ 2016 đến 2025. Năm 2016–2017 chỉ làm nguồn cho đặc trưng trễ; do điều kiện ít nhất 2 năm lịch sử (mục 5.0), năm có
  nhãn để huấn luyện bắt đầu từ 2018.
- Tám tổ hợp có đủ điểm môn trong cả hai nguồn phổ điểm: A00, A01, A02, B00, C00, C01, D01, D07. *Minh chứng:* cấu hình [pipeline.yaml](../../config/pipeline.yaml).
- **Thời điểm dự báo:** sau khi Bộ GD&ĐT công bố điểm thi, trước khi các trường công bố điểm chuẩn (repo không có dữ liệu ngày công bố; mã chỉ dựa vào thứ tự này).
  Đây là lúc thí sinh điều chỉnh nguyện vọng.

**Thông tin có tại thời điểm dự báo năm $\text{year}$.** Hệ thống **không dùng dữ liệu đề án tuyển sinh năm $\text{year}$**
(danh sách chương trình, tổ hợp, chỉ tiêu, môn hệ số của năm nay). Nguyên tắc chung: mô hình chỉ được dùng thông tin mà thí
sinh thật sự có trong tay khi điểm thi năm đó vừa công bố. Nếu huấn luyện bằng thông tin chỉ có sau này (ví dụ đề án được tổng hợp lại sau
mùa tuyển sinh), kết quả đánh giá sẽ đẹp hơn thực tế, gọi là **rò rỉ dữ liệu**. Chỉ có ba nguồn:

| Nguồn | Phần được dùng |
| --- | --- |
| Điểm chuẩn | Mọi năm $\le \text{year}-1$ |
| Phổ điểm | Năm $\text{year}$ nếu đã công bố; nếu chưa, phổ điểm mới nhất (cờ `score_prior_proxy_cdf`, mục 5.1) |
| Google Trends | Tháng 1–6 năm $\text{year}$ và các năm trước (mục 5.4) |

Hệ quả:
- Thuộc tính của chương trình (tên, trường, tỉnh, ngành, nhóm ngành, **tập tổ hợp**) lấy từ **bản ghi điểm chuẩn mới nhất**,
  tức năm $\text{year}-1$, của chính chương trình (mục 5.2).
- **Chỉ dự báo chương trình có điểm chuẩn năm $\text{year}-1$ và có nhãn ở ít nhất `scope.min_history_years` = 2 năm trước
  $\text{year}$** (mục 5.0). Chương trình mới hoặc chỉ có một bản ghi **tạm thời không được dự báo**; phương án cho nhóm này
  sẽ được đề xuất sau. Hệ thống không thay dự báo bằng giá trị gán (ví dụ trung bình trường hay ngành). Lý do của điều kiện
  hai năm: mô hình dựa chủ yếu vào lịch sử của chính chương trình ("quán tính", mục 5.2); một năm lịch sử chỉ cho biết một mức,
  chưa cho biết chương trình dao động thế nào.
- Mọi kết quả dự báo đều hiển thị kèm **lịch sử điểm chuẩn** của chương trình và **điểm chuẩn dự đoán quy ra điểm** (mục 7).

**Ngoài phạm vi** (chưa có dữ liệu để cài đặt hay kiểm chứng): chế độ dự báo trước khi có điểm thi, CDF tiên nghiệm từ đề thi thử,
  phương sai thay đổi theo tháng, các phương thức xét tuyển khác, và chương trình chưa đủ lịch sử điểm chuẩn.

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
| Modeler | Áp phạm vi; dựng phổ điểm, nhãn `cutoff_rank`, tín hiệu Trends và đặc trưng (Gold); huấn luyện, hiệu chỉnh, đánh giá; phát hành kèm lịch sử dự báo | Phục vụ người dùng | Spark cho dữ liệu; LightGBM trên driver | `lakehouse/gold/`, `reports/`, `models/releases/` |
| BE, FE | Nạp bản phát hành; tra phân vị thí sinh; áp công thức xác suất; giao diện | Huấn luyện | HTTP thư viện chuẩn; Next.js | API `/api/v1`, web |

Ranh giới Cleaner và Modeler: Cleaner trả lời "dòng dữ liệu này có hợp lệ không"; Modeler trả lời "dòng này có thuộc bài toán
không". Ví dụ, một dòng điểm chuẩn học bạ là **hợp lệ** (Cleaner giữ) nhưng **ngoài phạm vi** (Modeler loại).

**Các tầng dữ liệu.** Dữ liệu đi qua ba tầng, mỗi tầng sạch và gọn hơn tầng trước:

| Tầng | Thư mục | Nội dung | Ví dụ |
| --- | --- | --- | --- |
| Thô | `data-raw/` | Đúng như lúc thu thập, kể cả lỗi | Tên phương thức bị hỏng mã hóa, dòng trùng |
| Silver | `lakehouse/silver/` | Đã sửa lỗi và đánh dấu dòng không hợp lệ; vẫn chi tiết từng dòng | Mỗi dòng điểm chuẩn kèm `clean_issue` |
| Gold | `lakehouse/gold/` | Bảng huấn luyện: mỗi dòng là một chương trình-năm, đủ nhãn và đặc trưng | Một dòng cho chương trình X năm 2023 |

Tách tầng giúp kiểm toán: khi một con số ở Gold có vấn đề, có thể lần ngược về Silver rồi về dữ liệu thô để biết lỗi phát
sinh ở bước nào.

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

**Thực trạng thu thập Google Trends** (đọc từ `trends.json`): 879 truy vấn, vùng `VN`, `date_range = all` (chuỗi tháng
2004-01 đến 2026-10), thu thập ngày 2026-10-13 và 14. Truy vấn được gửi **5 truy vấn một yêu cầu** (175 yêu cầu 5 truy vấn,
1 yêu cầu 4 truy vấn). Google chuẩn hóa chung các chuỗi trong một yêu cầu, nên mỗi yêu cầu có đúng một chuỗi đạt 100 (mục
5.4). Hệ quả (*minh họa*): nếu một yêu cầu gồm một trường lớn và bốn ngành ít người tìm, trường lớn đạt 100 còn các ngành chỉ
còn 0–5 sau khi làm tròn, gần như mất hết thông tin.

**Lỗi của script Fetcher.** Hai script thu thập Google Trends nằm ở `scripts-fetching/unit-scripts/`. Quy trình của chúng:
`get_topics.py` lấy danh sách tên trường, ngành, tổ hợp rồi hỏi Google các "chủ đề" tương ứng, ghi ra
`trend_topics.parquet`; `get_trends.py` đọc tệp chủ đề đó rồi lấy chuỗi Trends, ghi ra `trends.json`. Đọc mã nguồn cho thấy
ba lỗi (chưa chạy thử để xác nhận thông báo lỗi):

| Script | Lỗi | Hậu quả |
| --- | --- | --- |
| `get_trends.py` | Vùng mặc định `DEFAULT_GEO = "VI"`. Mã Việt Nam là `VN`; `VI` là Quần đảo Virgin thuộc Mỹ | Chạy với tham số mặc định sẽ lấy dữ liệu của vùng khác. `trends.json` hiện có ghi `geo = VN`, nên lần thu thập trước đã truyền vùng bằng tay |
| `get_trends.py` | Đọc tệp chủ đề bằng `csv.DictReader` (bộ đọc văn bản CSV), trong khi `trend_topics.parquet` là tệp Parquet nhị phân thật (4 byte đầu là `PAR1`) | Script dừng ngay ở bước đọc tệp chủ đề, trước khi gửi yêu cầu nào tới Google |
| `get_topics.py` | Đọc danh mục ngành, điểm chuẩn, tổ hợp từ `data-cleaned/`, thư mục đã bị xóa khi chuyển sang Silver; đọc bằng `pd.read_csv` dù đường dẫn có đuôi `.parquet`; cuối cùng ghi kết quả bằng `to_csv` vào đường dẫn `.parquet` | Script dừng ngay ở bước đọc. Nếu chạy được, nó tạo ra tệp đuôi `.parquet` nhưng nội dung CSV |

Hai script khớp nhau (cùng dùng CSV) nhưng **không khớp với tệp đang có** (Parquet thật), nên tệp hiện có không do đúng phiên
bản script này tạo ra. Vì vậy chưa thể thu thập lại Trends bằng các script hiện tại. Phân tích và đề xuất sửa ở
[side-problem-plan.md](side-problem-plan.md), mục 5.

*Minh chứng:* [trends.json](../../data-raw/google-trends/trends.json) (879 truy vấn, `geo` = VN, `date_range` = all); [trends-cache.sqlite3](../../data-raw/google-trends/trends-cache.sqlite3) (cột `updated_at`, stage `interest`: 13 và 14/10/2026 theo giờ VN); [spec_verification.json](../../reports/spec_verification.json) (mục Trends: 176 yêu cầu, 175 yêu cầu 5 truy vấn và 1 yêu cầu 4 truy vấn).

## 4. Cleaner

Cleaner chạy bằng `python -m admission_core clean`, mã nguồn ở [src/admission_core/cleaner/](../../src/admission_core/cleaner/).
Cleaner **giữ mọi dòng** và đánh dấu dòng không hợp lệ bằng `clean_issue`, để mọi quyết định loại dữ liệu đều kiểm toán được.
Nếu xóa thẳng dòng lỗi, sau này không còn cách nào biết đã mất bao nhiêu dòng và vì sao. Khi chỉ đánh dấu, có thể đếm, xem lại
từng dòng, hoặc đổi quy tắc rồi chạy lại.

### 4.1 Điểm thi từng thí sinh → `silver/exam_scores`

| Quy tắc | Căn cứ | Tác động |
| --- | --- | --- |
| Gộp hai nguồn về một schema; môn không có ở một nguồn để null | CT2006 có GDCD; CT2018 có Kinh tế pháp luật, Tin học, Công nghệ công nghiệp, Công nghệ nông nghiệp | 13 cột môn: Toán, Ngữ văn, Ngoại ngữ, Vật lí, Hóa học, Sinh học, Lịch sử, Địa lí, GDCD, Kinh tế pháp luật, Tin học, Công nghệ công nghiệp, Công nghệ nông nghiệp |
| `score_year` = 2000 + hai ký tự đầu của nhãn đợt; giữ nhãn gốc ở `exam_round` | Đợt `21-2` là năm 2021 | |
| Loại đợt trong `cleaner.exam_scores.excluded_exam_rounds` | Đợt `20-2` trùng 100% với đợt `20` (10.857/10.857 dòng, so khớp đủ các cột điểm); đợt `21-2` chỉ trùng 30/12.086 dòng nên là thí sinh thật | 10.857 dòng |
| Điểm môn ngoài $[0, 10]$ thành null | Kiểm tra miền giá trị | 0 điểm |
| Loại thí sinh không có điểm môn nào | | 15.772 dòng |
| `exam_area_code` giữ dạng chuỗi | Năm 2016 cột `Tinh` là mã trường chủ trì cụm thi (ví dụ `BKA`), từ 2017 là mã tỉnh | |

Giải thích từng quy tắc:
- **Gộp hai nguồn.** Năm 2025 là năm đầu của chương trình giáo dục 2018 (CT2018). Nguồn CT2018 có các môn mới (Kinh tế pháp
  luật, Tin học, Công nghệ…) và không có GDCD; nguồn CT2006 thì ngược lại. Hai nguồn được đưa về một bảng chung 13 cột môn; môn nào không có trong nguồn thì để trống, không điền 0,
  vì 0 điểm và "không thi môn này" là hai việc khác nhau.
- **Năm thi.** Nhãn đợt có dạng `21` hoặc `21-2`; hai ký tự đầu là năm. Nhãn gốc được giữ để vẫn phân biệt được các đợt.
- **Loại đợt `20-2`.** Đợt này chứa đúng các thí sinh của đợt `20` (10.857/10.857 dòng trùng đủ mọi cột điểm). Nếu giữ, mỗi thí
  sinh này bị đếm hai lần và phổ điểm năm 2020 bị lệch. Đợt `21-2` chỉ trùng 30/12.086 dòng, tức là thí sinh khác thật, nên được
  giữ.
- **Điểm ngoài $[0, 10]$** được kiểm tra nhưng không có trường hợp nào (0 điểm bị đổi).
- **Thí sinh không có điểm môn nào** không đóng góp vào phổ điểm của tổ hợp nào, nên bị loại.
- **Mã khu vực giữ dạng chuỗi** vì ý nghĩa của cột đổi giữa các năm; ép sang số sẽ làm hỏng mã dạng chữ như `BKA`.

Kết quả: 9.640.366 thí sinh. Số thí sinh có đủ ba môn theo tổ hợp tính từ bảng này khớp tuyệt đối với bảng của pipeline cũ (đối chiếu này không tái kiểm được trong lần rà soát này, vì bảng cũ không còn trong repo).

*Minh chứng:* [clean_audit.json](../../reports/clean_audit.json) (`rows_read` 9.666.995, `candidates_without_any_subject` 15.772, `excluded_exam_rounds` 20-2 = 10.857, `subject_scores_out_of_range_set_null` rỗng); [feature_analysis.json](../../reports/feature_analysis.json) (`duplicate_rounds`: 20-2 trùng 10.857/10.857, 21-2 trùng 30/12.086); [spec_verification.json](../../reports/spec_verification.json) (13 cột môn); bảng `silver/exam_scores` tại [lakehouse/silver/exam_scores](../../lakehouse/silver/exam_scores).

### 4.2 Dòng điểm chuẩn → `silver/cutoff_scores`

Mỗi dòng nhận `clean_issue` đầu tiên thỏa theo thứ tự dưới; null nghĩa là hợp lệ. Một dòng có thể mắc nhiều lỗi cùng lúc,
nhưng chỉ ghi lỗi đầu tiên theo thứ tự bảng, để mỗi dòng được đếm đúng một lần và tổng các nhóm bằng tổng số dòng.

| `clean_issue` | Điều kiện | Số dòng |
| --- | --- | --- |
| `missing_required_field` | Thiếu mã trường, mã chương trình, tên chương trình, điểm, năm hoặc phương thức | 6.195 |
| `invalid_year` | Năm ngoài `cleaner.cutoff_scores.valid_years` = [2010, 2026] | 1 |
| `non_positive_mark` | Điểm ≤ 0 | 6.336 |
| `duplicate_row` | Trùng một dòng hợp lệ trước đó theo (trường, mã chương trình, tập tổ hợp, điểm, năm, phương thức) | 3.423 |
| hợp lệ | | 131.716 |

*Minh chứng:* [clean_audit.json](../../reports/clean_audit.json) (`clean_issue`, `admission_method_repairs` 14 biến thể, `valid_weighted_subject` 2.412, `valid_major_mapping_method`).

Dòng **trùng lặp** là dòng giống hệt một dòng hợp lệ trước đó ở cả sáu trường khóa; nó không thêm thông tin, chỉ làm
mức điểm đó bị tính hai lần khi lấy trung bình để tính nhãn (mục 5.2).

Chuẩn hóa trên dòng hợp lệ:
- **Văn bản:** xuống dòng thành khoảng trắng, cắt khoảng trắng, chuỗi rỗng thành null. Nhờ vậy `"Kế toán "` và `"Kế toán"` được
  coi là một.
- **Tên phương thức hỏng mã hóa** (ký tự U+FFFD, ví dụ `Đi���m thi THPT`): sửa về tên lành **duy nhất** khớp mẫu, mỗi cụm
  U+FFFD thay cho một ký tự. 14 biến thể được sửa. U+FFFD là ký tự "không đọc được" mà máy chèn vào khi văn bản bị đọc sai
  bảng mã. `Đi���m thi THPT` khớp với `Điểm thi THPT` (cụm hỏng thay cho chữ `ể`), nên được sửa. Nếu một tên hỏng khớp với
  hai tên lành trở lên thì không sửa, để không đoán bừa.
- **Tổ hợp** (`blocks_listed`): tách theo `;` và `,`, bỏ khoảng trắng trong mã (`A 00` thành `A00`), sửa lỗi gõ chữ O, I, L
  thay cho số 0, 1 (`COO`, `DOI`, `A0l`) **chỉ khi** mã đã sửa có trong danh mục tổ hợp. Mã tổ hợp kiểu cũ (khối `A`, `A1`,
  `D1`…) chỉ xuất hiện trước 2016, ngoài phạm vi, nên không quy đổi. Ví dụ: người nhập gõ `COO` (chữ O) thay cho `C00` (số 0);
  `C00` có trong danh mục nên được sửa. Điều kiện "có trong danh mục" ngăn việc sửa nhầm một chuỗi vốn không phải mã tổ hợp.
- **Cờ `weighted_subject`:** phần mô tả chứa "thang điểm 40", "hệ số 2" hoặc "nhân 2". **Không quy đổi điểm**: với điểm ≤ 30
  không xác định được trường đã quy về thang 30 hay chưa (ví dụ "Toán nhân 2" với 18,87 điểm). 2.412 dòng hợp lệ có cờ. Khi
  Toán nhân 2, tổng điểm tối đa là 40. Điểm 18,87 có thể là 18,87/40 (khá thấp) hoặc đã quy về 18,87/30 (trung bình); hai
  cách hiểu cho phân vị rất khác nhau, nên Cleaner chỉ gắn cờ và để Modeler quyết định (mục 5.2).
- **Phân giải ngành** (`major_name`, `major_group_name`, `major_mapping_method`) bằng quy tắc của mục 4.3. Mã chương trình
  không có trong danh mục **vẫn được giữ** (`code_not_in_catalog`) vì nhãn vẫn tính được: nhãn chỉ cần điểm chuẩn, năm và tổ
  hợp, không cần tên ngành.

### 4.3 Danh mục ngành, tổ hợp → `silver/majors`, `silver/score_blocks`

Hai bảng này là "từ điển" để hiểu các dòng điểm chuẩn ở mục 4.2: tra mã chương trình sang ngành, và tra mã tổ hợp sang ba môn.

- `majors`: 506 ngành; `score_codes` thành mảng mã chương trình, tức danh sách các mã chương trình mà ngành đó bao gồm.
- `score_blocks`: 279 tổ hợp (một dòng `V10` lặp nguyên trong dữ liệu thô); tên môn được chuẩn hóa ("hoá" thành "Hóa học").
- **Mục đích của phân giải ngành.** Quan hệ giữa mã chương trình và ngành là n:n: một mã có thể nằm trong nhiều ngành. Mục đích của thao tác này là gắn **một nhãn ngành** cho mỗi
  dòng điểm chuẩn ở mục 4.2, vì Modeler cần một nhãn để tính đặc trưng theo ngành và nhóm ngành (`features.py`). Ở mức
  chương trình-năm, nhãn ngành chỉ được gán khi các dòng phân giải được của chương trình đó cùng về một ngành (`labels.py`;
  dòng không phân giải được bị bỏ qua, mục 5.2); ngược lại để trống và đếm vào `program_years_major_unknown`.
- Nhãn này là phép gán theo quy tắc, không phải dữ liệu gốc. Các dòng `ambiguous` và `code_not_in_catalog` không có ngành.
  Các dòng `exact_title` và `longest_title_phrase` có thể không đúng ngành thật; *độ chính xác của bước này chưa được đo*.
- **Lập danh sách ứng viên.** Với một mã chương trình `score_code` , tìm mọi ngành có mã đó trong `score_codes`. Mỗi ngành tìm được là một ứng viên. Một mã có thể có một, nhiều hoặc không có ứng viên nào.
- **Phân giải ngành** (`resolve_major`): Khi có nhiều ứng viên, hệ thống dùng tên chương trình trong dòng điểm chuẩn để chọn, theo năm quy tắc:
  1. Không có ứng viên nào: `code_not_in_catalog`.
  2. Đúng một ứng viên: `unique_code`.
  3. Nhiều ứng viên, tên chương trình trùng tuyệt đối với đúng một tên ngành: `exact_title`.
  4. Nhiều ứng viên, cụm tên ngành dài nhất nằm trong tên chương trình là duy nhất: `longest_title_phrase`.
  5. Còn lại: `ambiguous`.

  Quy tắc 3 và 4 được thử trên hai dạng tên, theo thứ tự: tên đã bỏ phần trong ngoặc đơn, rồi tên đầy đủ. Phần trong ngoặc
  có thể là ghi chú như "(chất lượng cao)", "(tiếng Anh)", không phải tên ngành, nên thử bỏ đi trước.

  *Ví dụ minh họa.* Mã X nằm trong hai ngành "Kế toán" và "Kiểm toán", tên chương trình là "Kế toán (chất lượng cao)". Bỏ
  ngoặc còn "Kế toán", trùng đúng một tên ngành, nên kết quả là `exact_title` với ngành "Kế toán". Nếu tên chương trình là
  "Kế toán và Kiểm toán", cả hai tên ngành đều nằm trong tên và dài bằng nhau, không chọn được, nên kết quả là `ambiguous`.

  **Vì sao có cả `ambiguous` lẫn `code_not_in_catalog`.** Đây là hai lỗi khác nhau. `code_not_in_catalog` là lỗi **tra
  cứu**: mã không có trong danh mục nên không có ứng viên nào để chọn. `ambiguous` là lỗi **phân xử**: mã có nhiều ứng viên
  nhưng tên chương trình không đủ để chọn một.
  
  Trên dòng hợp lệ: 75.400 `unique_code`, 9.434 `exact_title`, 1.651 `longest_title_phrase`, 24.958 `ambiguous`,
  20.273 `code_not_in_catalog`.

*Minh chứng:* [clean_audit.json](../../reports/clean_audit.json) (`valid_major_mapping_method`); [spec_verification.json](../../reports/spec_verification.json) (`majors_rows` 506, `raw_rows` 280, `raw_duplicate_rows` 1, `silver_rows` 279).

### 4.4 Google Trends → `silver/trend_*`

`trends.json` được đọc với **schema tường minh** (một mảng luôn rỗng trong một lần thu thập sẽ bị Spark tự suy sai kiểu) và
tách thành các bảng dưới.

**Các khái niệm cần biết trước.** Google Trends không trả về số lượt tìm kiếm thật, mà trả về một *chỉ số quan tâm* từ 0
đến 100. Để đọc được các bảng dưới, cần phân biệt bốn khái niệm.

- **Từ khóa (keyword)** là thực thể tuyển sinh mà hệ thống muốn đo mức quan tâm: một trường, một ngành, một khối thi…
  Có 927 từ khóa. Chia theo loại (`keyword_type`): ngành 422, trường 268, khối 135, môn 65, nhóm ngành 32, phương thức xét
  tuyển 5. Từ khóa là thứ *mình muốn biết*, chưa phải thứ gửi cho Google.
- **Truy vấn (query)** là thứ *thực sự được gửi* cho Google Trends để đại diện cho một từ khóa. Mỗi truy vấn là một dòng của
  `trend_queries`, định danh bằng `query_id`, tổng cộng 879 truy vấn. Có hai loại (`query_kind`):

  | Loại | Số truy vấn | Gửi đi cái gì | Ví dụ trong dữ liệu |
  | --- | --- | --- | --- |
  | `topic_mid`: chủ đề | 559 | Mã một thực thể trong kho tri thức của Google, dạng `/m/…` hoặc `/g/…` | `/m/0bwj_9k` → "Trường Đại học Kinh tế Quốc dân" |
  | `search_term`: cụm từ tìm kiếm | 320 | Nguyên văn một chuỗi chữ | "Trường Đại Học Giao Thông Vận Tải TPHCM" |

  Một **chủ đề** gộp mọi cách người dùng gõ cùng chỉ về một khái niệm. Ví dụ (*minh họa*), các cách gõ "NEU", "kinh tế quốc
  dân", "đh ktqd" đều được tính vào chủ đề Đại học Kinh tế Quốc dân. Vì vậy chuỗi số liệu của chủ đề đầy đủ và ổn định hơn. Một
  **cụm từ tìm kiếm** chỉ đếm những lần người dùng gõ đúng chuỗi đó. Fetcher chọn cho mỗi từ khóa một chủ đề đủ liên quan.
  Khi không tìm được chủ đề nào như vậy, nó gửi chính từ khóa dưới dạng cụm từ tìm kiếm, và lúc đó `mid` và `title` để trống.
- **Ánh xạ từ khóa → truy vấn** nằm ở `trend_keywords`. Ví dụ, từ khóa "Học Viện Cảnh Sát Nhân Dân" (loại trường) được
  ánh xạ sang chủ đề Google "Học viện Cảnh sát nhân dân (T02) Bộ Công an". Một truy vấn có thể đại diện cho nhiều từ khóa,
  vì nhiều từ khóa có thể trỏ về cùng một chủ đề Google: trung bình 1,05 từ khóa mỗi truy vấn, nhiều nhất 4. Vì
  vậy 927 từ khóa chỉ cần 879 truy vấn. Cột `topic_is_school` đánh dấu trường hợp chủ đề được chọn là một cơ sở đào tạo.
  Cột này dùng để phát hiện từ khóa ngành hoặc nhóm ngành bị ghép nhầm với chủ đề của một trường.
- **Nhóm gửi chung (`request_terms`).** Mỗi lần gọi, Google Trends nhận tối đa 5 truy vấn. Google chuẩn hóa *chung* cả 5
  về thang 0–100: tháng nào truy vấn đó có mức quan tâm cao nhất trong cả nhóm thì được 100, mọi giá trị khác tính theo tỷ lệ
  so với đỉnh này. `request_terms` liệt kê các truy vấn đã được gửi chung với truy vấn đang xét. Hệ quả là chỉ số 0–100
  của một truy vấn *phụ thuộc vào việc nó bị ghép nhóm với ai*. Ví dụ (*minh họa*), một trường nhỏ ghép chung với Kinh tế
  Quốc dân sẽ có chỉ số rất thấp, nhiều tháng bằng 0. Cùng trường đó ghép với các trường nhỏ khác thì có thể đạt 100. Vì thế
  không so sánh trực tiếp chỉ số giữa hai truy vấn khác nhóm. Mục 5.4 chỉ dùng biến động *theo năm của chính một truy vấn*.

Ngoài ra còn hai khái niệm dễ nhầm:

- **Truy vấn liên quan** (`trend_related_queries`) *không phải* truy vấn mình gửi đi. Đó là danh sách những gì *người dùng
  thật đã gõ* có liên quan tới truy vấn của mình, do Google trả về như một kết quả phụ. Danh sách có hai loại: `top` là các
  truy vấn phổ biến nhất, `rising` là các truy vấn tăng nhanh nhất. Một truy vấn `rising` có `is_breakout` khi mức tăng quá
  lớn, đến mức Google không ghi phần trăm cụ thể.
- **Trạng thái thu thập (`status`).** Fetcher chạy hai giai đoạn. Giai đoạn *interest* lấy chuỗi theo tháng cho mọi truy vấn.
  Giai đoạn *enrichment* lấy thêm dữ liệu theo tỉnh và truy vấn liên quan, nhưng chỉ cho các truy vấn có tín hiệu và nằm
  trong giới hạn số lượng (`--max-enrich`), để tránh bị Google chặn. Kết quả: 200 truy vấn có `status = success` (đủ cả hai
  giai đoạn) và 679 truy vấn `interest_only` (chỉ có chuỗi theo tháng). Vì vậy `trend_regions` và `trend_related_queries`
  chỉ chứa truy vấn `success`. Thực tế `trend_regions` có 196 truy vấn và `trend_related_queries` có 89, vì Google
  không trả về dữ liệu tỉnh hay truy vấn liên quan cho mọi truy vấn.

**Vì sao cần schema tường minh.** Khi đọc JSON mà không khai báo kiểu, Spark tự quét dữ liệu để đoán kiểu của từng trường.
Với một mảng như `regions: []`, Spark không thấy phần tử nào nên không biết phần tử có kiểu gì. Nếu trong một lần thu thập,
mọi truy vấn đều có mảng rỗng ở cùng một trường, Spark đoán sai kiểu hoặc bỏ luôn trường đó, và kết quả đọc thay đổi theo
từng lần thu thập. Khai báo schema trước (`RAW_TRENDS_SCHEMA` trong `cleaner/trends.py`) cố định kiểu của mọi trường, không
phụ thuộc dữ liệu.

**Vì sao tách thành nhiều bảng.** Mỗi truy vấn trong `trends.json` là một khối lồng nhau: chuỗi theo tháng, dữ liệu theo vùng,
truy vấn liên quan nằm chung một bản ghi. Tách ra thành bảng phẳng (mỗi dòng một tháng, một vùng…) để lọc, nối và tổng hợp
được bằng truy vấn thông thường.

| Bảng | Nội dung | Số dòng |
| --- | --- | --- |
| `trend_queries` | Một truy vấn đã thu thập; `max_interest`, `date_range`, `request_terms` (các truy vấn gửi chung một yêu cầu) | 879 |
| `trend_keywords` | Ánh xạ thực thể tuyển sinh → truy vấn; `topic_is_school`: chủ đề Google được chọn là một cơ sở đào tạo | 927 |
| `trend_timeline` | Chỉ số theo tháng, 2004-01 đến 2026-10 (274 tháng) | 240.846 |
| `trend_regions` | Chỉ số theo tỉnh, ảnh chụp toàn kỳ | 10.195 |
| `trend_related_queries` | Truy vấn liên quan, ảnh chụp toàn kỳ | 1.182 |

"Ảnh chụp toàn kỳ" nghĩa là một con số duy nhất tính trên cả khoảng 2004–2026, không chia theo năm. Ví dụ (*minh họa*): "tỉnh A quan
tâm ngành B ở mức 80" là trung bình của mọi năm, kể cả các năm sau năm cần dự báo (mục 5.4 giải thích vì sao không dùng được).

Bốn bảng `trend_timeline`, `trend_keywords`, `trend_regions`, `trend_related_queries` khớp tuyệt đối với kết quả của script
pandas cũ. Bảng tổng hợp theo năm (`trend_annual`) không còn ở Silver: tổng hợp là việc của Modeler.

*Minh chứng:* [clean_audit.json](../../reports/clean_audit.json) (`rows`: `trend_timeline` 240.846, `trend_regions` 10.195, `trend_related_queries` 1.182); [spec_verification.json](../../reports/spec_verification.json) (mục Trends: `timeline_first`, `timeline_last`). Đối chiếu với script pandas cũ không tái kiểm được trong lần rà soát này.

**Sửa lỗi (bản 5.1).** Schema cũ khai báo `max_interest` kiểu số nguyên, trong khi tệp thô ghi số thực (`100.0`), nên Spark
đọc toàn bộ cột thành null. Spark không báo lỗi khi giá trị không khớp kiểu khai báo, mà âm thầm trả null; đây là mặt trái
của schema tường minh, nên kiểu khai báo phải khớp đúng cách tệp thô ghi số. Schema mới đọc `max_interest` kiểu số thực và thêm `request_terms`. Lỗi này là nguồn của nhận định
sai "mọi chuỗi có đỉnh 100" trong bản 5.0 (mục 5.4).

## 5. Modeler

Modeler đọc các bảng Silver, áp phạm vi bài toán, dựng phổ điểm, nhãn `cutoff_rank`, tín hiệu Trends và đặc trưng (Gold),
rồi huấn luyện, hiệu chỉnh và đánh giá mô hình. Mục này trình bày theo **từng loại dữ liệu nguồn**. Mỗi loại gồm ba phần:
*Đặc điểm của dữ liệu*, *Đặc trưng dự đoán* (giả thuyết trước khi kiểm nghiệm) và *Kết quả kiểm nghiệm thực tế*: mô tả từng
đặc trưng (`feature-analysis.ipynb`) và mức lợi của nó so với mốc lag-1 ở vòng đầu của bước chọn đặc trưng (mục 6.2). Phương
pháp chung ở mục 5.5.

> **Cài đặt.** Modeler bằng Spark nằm ở [src/admission_core/modeler/](../../src/admission_core/modeler/) (lệnh
> `python -m admission_core data` và `train`). Đây là cài đặt duy nhất (D28): hai notebook đọc bảng Gold trong lakehouse và
> gọi hàm của gói, không dựng lại phổ điểm, nhãn hay đặc trưng. Bảng Gold `program_features` có 26.675 dòng, 52 cột, gồm 38
> đặc trưng ứng viên.
>
> *Minh chứng:* [spec_verification.json](../../reports/spec_verification.json) (`gold_rows` 26.675, `gold_columns` 52); [feature_analysis.json](../../reports/feature_analysis.json) (`features`: 38 mục).

### 5.0 Phạm vi bài toán

Modeler gán cho mỗi dòng điểm chuẩn hợp lệ (`clean_issue` null) một `scope_reason`, lấy điều kiện đầu tiên thỏa; null nghĩa
là trong phạm vi. Cách làm giống `clean_issue` ở mục 4.2, nhưng câu hỏi khác: dòng đã hợp lệ, giờ xét xem nó có thuộc bài
toán này không. Ví dụ, dòng xét học bạ hay dòng của trường cao đẳng là dữ liệu đúng, nhưng không thuộc bài toán "đại học, xét
điểm thi THPT".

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

Kết quả: 38.819 chương trình-năm có nhãn (2016–2025).

*Minh chứng:* [modeler_audit.json](../../reports/modeler_audit.json) (`scope_reason`, `labelled_program_years` 38.819, `program_years_major_unknown` 11.252); [clean_audit.json](../../reports/clean_audit.json).

**Phạm vi mô hình** (`model_scope`, mục 1). Mỗi chương trình-năm có nhãn (và mỗi dòng năm dự báo, chép từ danh sách chương
trình năm cuối có nhãn) nhận `history_scope` theo điều kiện đầu tiên thỏa; null nghĩa là được dự báo.

Đây là lớp lọc thứ hai. `scope_reason` lọc **dòng điểm chuẩn** (dòng này có thuộc bài toán không); `history_scope` lọc
**chương trình-năm** (chương trình này có đủ lịch sử để dự báo năm đó không). Một chương trình có nhãn hợp lệ năm 2022 vẫn có
thể không được dự báo năm 2022 nếu nó không có nhãn năm 2021.

| `history_scope` | Điều kiện | Lý do |
| --- | --- | --- |
| `no_latest_cutoff` | Chương trình không có nhãn năm $\text{year}-1$ | Không có bản ghi mới nhất để lấy thuộc tính và mức quán tính |
| `short_history` | Số năm có nhãn trước $\text{year}$ (`prog_history_years`) < `scope.min_history_years` = 2 | Một bản ghi không đủ để ước lượng biến động |

| Năm | Được dự báo | `no_latest_cutoff` | `short_history` |
| --- | --- | --- | --- |
| 2017 | 0 | 1.389 | 1.650 |
| 2018 | 1.422 | 765 | 1.073 |
| 2019 | 2.371 | 873 | 471 |
| 2020 | 2.548 | 717 | 331 |
| 2021 | 2.816 | 849 | 428 |
| 2022 | 3.088 | 766 | 342 |
| 2023 | 3.177 | 921 | 364 |
| 2024 | 3.428 | 1.023 | 403 |
| 2025 | 3.526 | 1.027 | 615 |
| 2026 (dự báo) | 4.299 | 0 | 869 |

Năm 2017 chỉ có một năm trước (2016) nên mọi chương trình đều thiếu lịch sử; năm huấn luyện đầu tiên là 2018. Cách đọc
bảng: năm 2018 có 1.422 chương trình-năm đủ điều kiện dự báo; 765 không có nhãn năm 2017; 1.073 có nhãn 2017 nhưng tổng số
năm có nhãn trước 2018 chưa đủ 2. Gold có 26.675
dòng: 22.376 chương trình-năm có nhãn 2018–2025 và 4.299 dòng năm dự báo 2026. Ở năm holdout, 29–32% chương trình-năm
có nhãn nằm ngoài phạm vi mô hình (2024: 1.426/4.854; 2025: 1.642/5.168); nhóm này được ghi trong mục 9.2 (#11, #18).

*Minh chứng:* [modeler_audit.json](../../reports/modeler_audit.json) (`model_scope_by_year`, `gold_by_year`); [feature_analysis.json](../../reports/feature_analysis.json) (`model_scope_by_year`).

### 5.1 Phổ điểm (`silver/exam_scores`)

**Đặc điểm của dữ liệu.**
- Số thí sinh mỗi năm khoảng 0,85–1,15 triệu. Năm 2025 gồm 1.130.984 thí sinh CT2018 và 22.088 thí sinh tự do CT2006, hai quần
  thể không trùng nhau, được gộp thành một phổ điểm.
- **Điểm gãy cấu trúc 2025.** Theo CT2018 thí sinh tự chọn hai môn ngoài Toán và Văn, nên số thí sinh có đủ ba môn của tổ hợp
  giảm mạnh. Tỷ lệ 2025/2024: A00 0,481; A01 0,452; **A02 0,017**; B00 0,136; C00 0,440; C01 1,024; D01 0,396; **D07 0,077**.
  Phân vị 2025 được tính trên quần thể tự chọn, khác các năm trước.
- **Độ khó đề thay đổi mạnh giữa các năm.** Tỷ lệ thí sinh đạt từ 24 điểm (trong ngoặc: năm, số thí sinh có đủ khối):
  - khối A00: 3,9% (2016, 247.746); 7,6% (2017, 399.962); 0,8% (2018, 382.744); 3,2% (2019, 333.194);
    23,7% (2020, 295.539); 17,5% (2021, 347.671); 19,0% (2022, 323.673); 13,9% (2023, 325.902); 19,0% (2024, 343.800);
    17,6% (2025, 165.467);
  - khối D01: 0,4% (2016, 652.688); 2,7% (2017, 736.163); 0,3% (2018, 811.678); 1,6% (2019, 788.567);
    6,4% (2020, 778.030); 14,2% (2021, 875.676); 7,9% (2022, 866.730); 9,5% (2023, 878.007); 11,8% (2024, 908.866);
    3,8% (2025, 360.248).

  Đây là căn cứ để giải bài toán trên thang phân vị.
- Đợt `20-2` trùng hoàn toàn đợt `20` và đã bị Cleaner loại (mục 4.1).
- *Minh chứng:* [clean_audit.json](../../reports/clean_audit.json) (`rows_written_by_year_program`: 2025 có 1.130.984 CT2018 và 22.088 CT2006); [feature_analysis.json](../../reports/feature_analysis.json) (`population_2025_over_2024`, `duplicate_rounds`); [spec_verification.json](../../reports/spec_verification.json) (tỷ lệ thí sinh đạt 24 điểm, `A00_*`, `D01_*`).

**Định nghĩa.** Tổng điểm tổ hợp được tính lại từ điểm môn, chỉ khi thí sinh có đủ ba môn:

$$\text{score}_{\text{student},\text{block},\text{year}} = \sum_{\text{subject} \in \text{block}} \text{subject\_score}_{\text{student},\text{subject}}$$

Trên $\text{total\_candidates}_{\text{block},\text{year}}$ thí sinh, hàm phân phối thực nghiệm và hàm phân vị là

$$
\begin{align*}
\widehat{\text{CDF}}_{\text{block},\text{year}}(\text{score\_value})
&= P(\text{score}\leq\text{score\_value})\\
&= \boxed{\frac{1}{\text{total\_candidates}_{\text{block},\text{year}}}
\sum_{\text{student}} \mathbb{1}\left(\text{score}_{\text{student},\text{block},\text{year}} \le \text{score\_value}\right)}
\end{align*}
$$

$$
\begin{align*}
\text{rank}_{\text{block},\text{year}}(\text{score\_value})
&=\frac{1}{\text{total\_candidates}_{\text{block},\text{year}}}
\sum_{\text{student}} \mathbb{1}\left(\text{score}_{\text{student},\text{block},\text{year}} \ge \text{score\_value}\right)\\
&= \boxed{1 - \widehat{\text{CDF}}_{\text{block},\text{year}}(\text{score\_value}^-)}\\
&= 1 - \frac{1}{\text{total\_candidates}}\sum_{\text{student}}
\mathbb{1}(\text{score} < \text{score\_value})
\end{align*}
$$

**Đọc công thức bằng lời.**
- $\widehat{\text{CDF}}(\text{score\_value})$: tỷ lệ thí sinh có điểm **không quá** $\text{score\_value}$.
- $\text{rank}(\text{score\_value})$: tỷ lệ thí sinh có điểm **từ** $\text{score\_value}$ trở lên, tức "mức điểm này thuộc top
  bao nhiêu phần trăm". Ví dụ (*minh họa*): tổ hợp có 1.000 thí sinh, 120 người đạt từ 24 điểm thì $\text{rank}(24) = 0{,}12$:
  24 điểm là mức top 12%.
- $\text{rank}$ nhỏ nghĩa là mức điểm cao (ít người đạt); $\text{rank}$ gần 1 nghĩa là gần như ai cũng đạt.

Trong đó $\widehat{\text{CDF}}(\text{score\_value}^-)$ là giới hạn trái: tỷ lệ thí sinh có điểm **nhỏ hơn hẳn**
$\text{score\_value}$. **Vì sao phải dùng giới hạn trái.** Trường A công bố điểm chuẩn 24,0. Thí sinh có đúng 24,0 điểm thì
đỗ (24,0 ≥ 24,0). Vì vậy tỷ lệ thí sinh đỗ phải tính cả những người có đúng 24,0:
- Đúng: $\text{rank} = 1 - \widehat{\text{CDF}}(24^-)$ = tỷ lệ có điểm ≥ 24,0.
- Sai: $1 - \widehat{\text{CDF}}(24) = P(\text{score} > 24)$ = tỷ lệ có điểm > 24,0, tức coi như người đúng 24,0 bị trượt.

Vì điểm thi là số rời rạc (chấm theo bước cố định) nên nhiều thí sinh có cùng một tổng điểm; hai cách tính trên lệch nhau đúng bằng số thí sinh ở
mức điểm đó, không phải sai số nhỏ có thể bỏ qua.

**Đặc trưng dự đoán.** Phổ điểm năm $\text{year}$ được công bố trước điểm chuẩn, nên được phép dùng. Năm
dự báo chưa có phổ điểm: dùng năm gần nhất, $\text{cdf\_year} = \min(\text{year}, \text{năm cuối có phổ điểm})$, cờ
`score_prior_proxy_cdf = 1`.

| Đặc trưng | Công thức | Giả thuyết |
| --- | --- | --- |
| `score_prior` | $\frac{1}{\lvert\text{Blocks}_{\text{program},\text{year}}\rvert}\sum_{\text{block}} \text{rank}_{\text{block},\text{cdf\_year}}(\text{cutoff\_lag1})$ | "Giữ nguyên điểm chuẩn thô năm ngoái thì năm nay lấy top bao nhiêu %": bắt độ khó đề, nhất là ở các chương trình đứng ở ngưỡng sàn |
| `score_prior_delta` | $\text{score\_prior} - \text{cutoff\_rank}_{\text{program},\text{year}-1}$ | Mức thay đổi phân vị chỉ do độ khó đề |
| `score_density_at_prior` | $\frac{1}{\lvert\text{Blocks}\rvert}\sum_{\text{block}} \left[\text{rank}(\text{cutoff\_lag1} - 0.5) - \text{rank}(\text{cutoff\_lag1} + 0.5)\right]$ | Mật độ thí sinh quanh điểm chuẩn 0,5 điểm: vùng dày (`score_density_at_prior` cao) thì phân vị nhạy với thay đổi nhỏ của điểm |
| `block_population_ratio` | $\frac{1}{\lvert\text{Blocks}\rvert}\sum_{\text{block}} \ln\frac{\text{total\_candidates}_{\text{block},\text{cdf\_year}}}{\text{total\_candidates}_{\text{block},\text{cdf\_year}-1}}$ | Tổng số lượng thí sinh thay đổi thế nào so với năm trước? |

**Giải thích các đặc trưng.**
- `score_prior` trả lời câu hỏi: "nếu trường giữ nguyên điểm chuẩn thô của năm ngoái, thì năm nay mức đó là top bao nhiêu
  phần trăm?". Ví dụ (*minh họa*): năm ngoái điểm chuẩn 24 là top 10%; năm nay đề dễ hơn, 24 điểm là top 18%. Đặc trưng này
  dùng được vì phổ điểm năm nay có trước khi biết điểm chuẩn.
- `score_prior_delta` tách riêng phần thay đổi do độ khó đề: trong ví dụ trên là 0,18 − 0,10 = 0,08.
- `score_density_at_prior` đếm tỷ lệ thí sinh trong khoảng ±0,5 điểm quanh điểm chuẩn năm ngoái. Ở vùng đông thí sinh, điểm
  chuẩn chỉ nhích 0,5 điểm cũng làm phân vị đổi nhiều.
- `block_population_ratio` đo số thí sinh của tổ hợp tăng hay giảm so với năm trước, theo thang log (0 là không đổi).
- Khi chương trình xét nhiều tổ hợp, các đặc trưng có dạng $\frac{1}{\lvert\text{Blocks}\rvert}\sum_{\text{block}}$ được tính
  riêng trên phổ điểm của từng tổ hợp rồi lấy trung bình.

**Kết quả kiểm nghiệm thực tế.** (Định nghĩa các cột ở mục 5.5; số in đậm: khoảng tin cậy không chứa 0.)

*Cách đọc nhanh các bảng kết quả* (chi tiết ở mục 5.5): "Spearman với nhãn" cho biết đặc trưng đi cùng chiều với nhãn đến đâu;
"Spearman với phần dư" cho biết đặc trưng có giải thích được phần mà "năm nay giống năm ngoái" chưa giải thích không. Cột cuối
là kết quả **vòng 1 của bước chọn đặc trưng** (mục 6.2): RMSE giảm bao nhiêu khi mô hình chỉ dùng đặc trưng đó, so với mốc
lag-1. Số dương là tốt hơn lag-1, số âm là kém hơn. Đây là cùng một phép đo, cùng một mốc với quyết định chọn đặc trưng (D21).

| Đặc trưng | Khuyết | Spearman với nhãn | Spearman với phần dư | Vòng 1: hơn lag-1 bao nhiêu khi dùng một mình [CI 95%] |
| --- | --- | --- | --- | --- |
| `score_prior` | 0,0% | 0,890 | 0,035 | **−0,0317 [−0,0612; −0,0016]** |
| `score_prior_delta` | 0,0% | 0,107 | 0,319 | −0,0064 [−0,0281; 0,0174] |
| `score_density_at_prior` | 0,0% | −0,199 | 0,007 | −0,0119 [−0,0342; 0,0078] |
| `block_population_ratio` | 0,0% | −0,045 | −0,358 | 0,0046 [−0,0168; 0,0254] |

*Minh chứng:* [feature_analysis.json](../../reports/feature_analysis.json) (`features`, nhóm `score_distribution`); [evaluation.json](../../reports/evaluation.json) (`feature_selection.steps[1].candidates`).

- `block_population_ratio` là **đặc trưng duy nhất của cả bể có mức lợi điểm dương khi dùng một mình** (0,0046), nhưng CI
  [−0,0168; 0,0254] chứa 0 nên không được nhận (mục 6.2). Nó là đặc trưng theo năm: mỗi tổ hợp một năm chỉ có một giá trị. Mức
  lợi đổi dấu giữa các năm phát triển, và ở năm 2025 (điểm gãy chương trình 2018, tỷ lệ thí sinh A02 là 0,017) mô hình dùng nó
  dự báo sai nặng (bản 5.4, số lịch sử; mục 9.2, #24). Bootstrap theo năm (D23) đưa đúng dao động này vào CI.
- `score_prior_delta` có tương quan lớn nhất với phần dư (0,319), tức phổ điểm năm nay có chứa thông tin độ khó đề, nhưng
  dùng nó không hơn lag-1 (−0,0064 [−0,0281; 0,0174]). Nguyên nhân là **ngoại suy theo năm** (mục 9.2, #21): đặc trưng này
  gần như hằng trong một năm (trung bình 2018 là −0,105, 2019 là +0,159, 2020 là +0,212), nên cây học từ các năm trước không có
  nhánh cho mức của năm mới. Học phần thay đổi so với lag-1 (D19) chưa khắc phục được điều này.

  *Giải thích "ngoại suy theo năm".* Mô hình cây (LightGBM) chia dữ liệu thành các nhóm theo ngưỡng của đặc trưng và chỉ trả về
  các giá trị đã thấy khi huấn luyện. Vì `score_prior_delta` gần như bằng nhau cho mọi chương trình trong cùng một năm, mỗi năm
  huấn luyện chỉ cho cây thấy một mức. Khi năm mới có mức chưa từng gặp (ví dụ đề dễ bất thường), cây xếp nó vào nhóm gần nhất
  đã thấy và trả về mức thay đổi của năm đó, thường là sai. Vì thế đặc trưng tương quan với phần dư nhưng dùng vào mô hình lại
  không giúp.
- `score_prior` kém lag-1 chắc chắn (−0,0317 [−0,0612; −0,0016]), nhiều nhất cả bể: khi mục tiêu đã là phần thay đổi so với `prog_prior`, nó gần như chỉ lặp
  lại `prog_prior` (Spearman 0,942) nên mô hình học thêm nhiễu.

### 5.2 Điểm chuẩn và nhãn (`silver/cutoff_scores`)

**Đặc điểm của dữ liệu.**
- Đa số chương trình-năm có nhãn có một dòng điểm chuẩn: 36.434/38.819. Số còn lại (2.385) có 2–31 dòng (mỗi dòng một nhóm tổ hợp
  hoặc một mức điểm). *Minh chứng:* [spec_verification.json](../../reports/spec_verification.json) (mục 4.2: `programs_single_cutoff_row`,
  `programs_multi_cutoff_rows`, `programs_multi_cutoff_rows_max`).
- **Điểm chuẩn tập trung ở ngưỡng sàn tròn.** Tám mức phổ biến nhất trong 42.852 dòng phạm vi: 15 (7.985 dòng), 16 (2.510), 14 (2.054), 17 (1.665), 15,5 (1.572),
  18 (1.524), 19 (1.416), 20 (963). Tỷ lệ điểm chuẩn ≤ 16 giảm từ 47,3% (2016) xuống 28,7% (2025). *Minh chứng:* [spec_verification.json](../../reports/spec_verification.json) (`in_scope_top8_score_mark`, `in_scope_share_le_16_*`).
- **Quán tính mạnh, một bậc (tương quan mạnh với năm liền trước đó).** PACF của nhãn (chương trình trong phạm vi mô hình, năm ≤ 2023): bậc 1 là 0,878, bậc 2 là 0,111, bậc 3 là 0,116 (khoảng tin
  cậy 95% ± 0,016 đến ± 0,019; số mẫu 15.422, 14.528, 10.192). Hai dự báo ngây thơ có RMSE tương đương theo năm (2018–2025): lag-1 phân vị 0,142–0,179; điểm
  chuẩn năm trước tra phổ năm nay 0,143–0,195. Không cách nào thắng ở mọi năm. *Minh chứng:* [feature_analysis.json](../../reports/feature_analysis.json) (`pacf`, `persistence`).

  *Giải thích.* PACF (tự tương quan riêng phần) bậc $k$ đo mức nhãn năm nay liên quan đến nhãn $k$ năm trước, **sau khi đã
  tính** ảnh hưởng của các năm gần hơn. Bậc 1 là 0,878 nghĩa là năm ngoái gần như quyết định năm nay; bậc 2, 3 chỉ khoảng 0,11,
  tức các năm xa hơn thêm rất ít thông tin. Đây là căn cứ để dùng lag-1 làm mốc và làm nền của mô hình. Hai dự báo ngây thơ là
  (1) giữ nguyên phân vị năm trước, và (2) giữ nguyên điểm thô năm trước rồi tra trên phổ điểm năm nay; chúng ngang nhau, không
  cách nào luôn thắng.
- **Năm dự báo có trong dữ liệu thô:** 1.636 dòng THPT đại học năm 2026, của 1.238 chương trình. Các dòng này không làm nhãn
  mà dùng để đối chiếu dự báo (mục 6.6). *Minh chứng:* [feature-analysis.ipynb](../../scripts-processing/notebooks/feature-analysis.ipynb) (ô 2: 1.636 dòng, 1.238 chương trình).
- **Dòng có môn hệ số hoặc thang 40** (`weighted_subject`): 1.769 dòng THPT đại học, trong đó 385 dòng có điểm > 30 và 1.384
  dòng ≤ 30. Không xác định được điểm ≤ 30 đã được trường quy về thang 30 hay chưa. *Minh chứng:* [feature-analysis.ipynb](../../scripts-processing/notebooks/feature-analysis.ipynb) (ô 2: 1.769 dòng, 385 dòng > 30, 1.384 dòng ≤ 30); [feature_analysis.json](../../reports/feature_analysis.json).

**Định nghĩa nhãn.** Năm $\text{year}$, chương trình công bố các dòng $\text{cutoff\_row} \in
\text{CutoffRows}_{\text{program},\text{year}}$. Mỗi dòng có mức điểm $\text{cutoff}_{\text{cutoff\_row}}$ và danh sách tổ
hợp; $\text{Blocks}_{\text{cutoff\_row}}$ là phần thuộc tám tổ hợp được hỗ trợ. Các cặp (dòng điểm chuẩn, tổ hợp) là

$$\text{CutoffPairs}_{\text{program},\text{year}} = \left\{(\text{cutoff\_row}, \text{block}) \;:\;
\begin{cases}
\text{cutoff\_row} &\in \text{CutoffRows}_{\text{program},\text{year}}\\
\ \text{block} &\in \text{Blocks}_{\text{cutoff\_row}}
\end{cases}
\right\}$$

và biến mục tiêu là trung bình $\text{rank}$ trên mọi cặp:

$$\boxed{\text{cutoff\_rank}_{\text{program},\text{year}} = \frac{1}{|\text{CutoffPairs}_{\text{program},\text{year}}|}
\sum_{(\text{cutoff\_row}, \text{block}) \in \text{CutoffPairs}_{\text{program},\text{year}}}
\text{rank}_{\text{block},\text{year}}(\text{cutoff}_{\text{cutoff\_row}})}$$

Trường hợp đặc biệt: một dòng, một tổ hợp thì nhãn là $\text{rank}$ của chính mức điểm đó; một dòng, nhiều tổ hợp thì nhãn là
trung bình $\text{rank}$ của cùng một mức điểm trên phổ điểm các tổ hợp. Tổ hợp ngoài tám tổ hợp (ví dụ C03) không tạo cặp.

*Ví dụ minh họa.* Chương trình X năm 2023 công bố một dòng: 24 điểm, xét A00 và A01. Trên phổ điểm 2023, 24 điểm là top 10%
ở A00 ($\text{rank} = 0{,}10$) và top 14% ở A01 ($\text{rank} = 0{,}14$). Có hai cặp, nên
$\text{cutoff\_rank} = (0{,}10 + 0{,}14)/2 = 0{,}12$. Nếu X công bố thêm dòng thứ hai, 22 điểm cho D01 với
$\text{rank}_{\text{D01}}(22) = 0{,}20$, thì có ba cặp và $\text{cutoff\_rank} = (0{,}10 + 0{,}14 + 0{,}20)/3 = 0{,}147$.

**Vì sao lấy trung bình.** Mô hình dự báo một con số cho mỗi chương trình-năm, nên cần gộp các dòng, tổ hợp thành một nhãn.
Trung bình trên cặp coi mỗi tổ hợp xét tuyển là một "cửa vào" ngang nhau. Cái giá là nhãn không phản ánh riêng tổ hợp nào
(mục 8.1, #9).

Đại lượng phụ của chương trình-năm (không phải nhãn):
- $\text{cutoff\_mean}$: trung bình điểm chuẩn thô trên **các dòng** $\text{CutoffRows}_{\text{program},\text{year}}$;
- $\text{Blocks}_{\text{program},\text{year}} = \bigcup_{\text{cutoff\_row}} \text{Blocks}_{\text{cutoff\_row}}$;
- `major_name`, `major_group_name`: chỉ gán khi các dòng **phân giải được** của chương trình-năm cùng về đúng một ngành (và
  một nhóm ngành); ngược lại để khuyết. Dòng không phân giải được (`ambiguous`, `code_not_in_catalog`, ngành null) bị bỏ qua
  khi xét, vì code gom ngành bằng `collect_set`, hàm này bỏ giá trị null (`modeler/labels.py`). Ví dụ:
  - hai dòng, một ra "Kế toán", một ra "Kiểm toán": hai ngành khác nhau, để khuyết;
  - hai dòng, một ra "Kế toán", một `ambiguous`: chỉ còn một ngành, gán "Kế toán";
  - mọi dòng đều không phân giải được: không có ngành nào, để khuyết.

**Năm dự báo.** Danh sách chương trình năm $\text{forecast\_year}$ được chép từ năm cuối có nhãn; nhãn và điểm chuẩn để
trống. Dữ liệu đề án năm dự báo không được dùng (mục 1).

**Thuộc tính lấy từ bản ghi mới nhất.** Khi dự báo năm $\text{year}$ (kể cả khi tái hiện năm quá khứ để huấn luyện và đánh
giá), `school_name`, `program_name`, `province_name`, `major_name`, `major_group_name` và $\text{Blocks}$ của chương trình là
của năm $\text{year}-1$ (`LATEST_ATTRIBUTES`, `modeler/features.py`). Ví dụ: chương trình năm 2023 xét A00, A01 và năm 2024
thêm D01; khi dự báo 2024, đặc trưng phổ điểm chỉ tính trên A00, A01. Nhờ vậy dữ liệu huấn luyện có đúng thông tin như lúc
dự báo thật.

**Quyết định dữ liệu: loại dòng có môn hệ số.**
- *Vấn đề:* Có 1.769 dòng điểm chuẩn chứa môn nhân hệ số hoặc thang 40 (không phải thang 30): 385 dòng có điểm > 30, 1.384 dòng ≤ 30. Không xác định được điểm ≤ 30 đã quy về thang 30 chưa, nên không dùng được.
- *Phương pháp so sánh:* Hai phương án trên cùng tập đánh giá (14.000 chương trình-năm phát triển không có dòng hệ số; nhãn trên tập chung trùng nhau):
  - **A (Giữ):** dùng dòng hệ số ≤ 30 làm nhãn và tính đặc trưng trễ
  - **B (Loại):** loại bỏ chúng hoàn toàn
- *Kết quả:*
  - $\text{RMSE}_{\text{loại}} - \text{RMSE}_{\text{giữ}} = −0,00011$, CI 95% $[−0,00165;\ 0,00134]$ (bootstrap trường × năm; bản 5.2; `reports/feature_analysis.json`, `weighted_subject_test`, trên 14.000 chương trình-năm phát triển không có dòng hệ số). Điểm ước lượng âm nhưng **CI chứa 0**: chưa có bằng chứng thống kê rằng loại dòng hệ số làm giảm sai số.
  - Lịch sử: bản 5.1 cho −0,00089 [−0,00144; −0,00035], và các lần chạy của bản 5.0 cho ước lượng âm. Các số này không còn trong tệp kết quả hiện tại nên không tái lập được, và không được dùng làm căn cứ.
  - Dòng có hệ số là nhiễu: lag-1 trên 66 chương trình-năm có dòng hệ số RMSE 0,263, so với 0,170 ở nhóm còn lại. Dùng chúng làm đặc trưng trễ làm hại các chương trình khác.
- *Quyết định:* Bản phát hành **loại** các dòng này (`scope_reason = weighted_subject`, 608 dòng sau các lý do trước đó). Quyết định dựa trên việc thang điểm của dòng hệ số không xác định được (mục 4.2). Căn cứ kiểm nghiệm yếu, vì CI chứa 0 (xem trên).
- *Tóm tắt bằng lời:* Giữ hay loại các dòng này cho sai số gần như bằng nhau, nên thí nghiệm không phân định được. Quyết định
  loại dựa vào lý do logic: một con số mà không biết nó thuộc thang 30 hay thang 40 thì không thể đổi ra phân vị đúng. "CI chứa
  0" nghĩa là khoảng giá trị hợp lý của chênh lệch có cả số âm lẫn số dương, tức chưa biết phương án nào tốt hơn.

**Đặc trưng dự đoán.**
- Khi dự đoán năm $\text{year}$, mọi đặc trưng dựa trên nhãn chỉ dùng năm $\text{year}-1$ trở về trước.
- $\text{cutoff\_rank}_{\text{year}-\text{lag}}$ là nhãn của cùng chương trình `(school_id, score_code)` 
ở năm $\text{year}-\text{lag}$ theo lịch, khuyết (null) nếu năm đó không có nhãn.

| Nguồn | Đặc trưng | Công thức | Giả thuyết |
| --- | --- | --- | --- |
| lịch sử nhãn | `prog_prior` | $\text{cutoff\_rank}_{\text{year}-1}$ (luôn có, do phạm vi mô hình) | Quán tính bậc 1 |
| lịch sử nhãn | `prog_lag2`, `prog_lag3` | $\text{cutoff\_rank}_{\text{year}-2}$, $\text{cutoff\_rank}_{\text{year}-3}$ | PACF bậc 2, 3 khác 0 |
| lịch sử nhãn | `prog_mean_lag13` | trung bình các giá trị có của $\text{cutoff\_rank}_{\text{year}-1..3}$ | Mức nền dài hạn, giảm nhiễu một năm |
| lịch sử nhãn | `prog_change_lag12` | $\text{cutoff\_rank}_{\text{year}-1} - \text{cutoff\_rank}_{\text{year}-2}$ | Xu hướng |
| lịch sử nhãn | `prog_std_lag13` (mới) | độ lệch chuẩn mẫu của các giá trị có của $\text{cutoff\_rank}_{\text{year}-1..3}$ (cần ít nhất 2) | Chương trình biến động thì khó dự báo |
| lịch sử nhãn | `prog_history_years` (mới) | số năm trước $\text{year}$ chương trình có nhãn | Độ "chín" của chương trình |
| dòng điểm chuẩn | `cutoff_lag1` | $\text{cutoff\_mean}_{\text{year}-1}$ | Mức điểm thô năm trước |
| dòng điểm chuẩn | `cutoff_floor_lag1` (mới) | $\mathbb{1}\{\text{cutoff\_lag1} \le 18 \text{ và phần lẻ} \in \{0; 0{,}5\}\}$ | Chương trình đứng ở ngưỡng sàn: điểm thô đứng yên, phân vị chạy theo độ khó đề |
| dòng điểm chuẩn | `cutoff_rows_lag1` (mới) | $\lvert\text{CutoffRows}_{\text{year}-1}\rvert$ | Nhiều mức điểm theo tổ hợp |

**Giải thích các đặc trưng.**
- Hậu tố `lag1`, `lag2`, `lag3` nghĩa là giá trị của 1, 2, 3 năm trước. Ví dụ khi dự báo năm 2024: `prog_prior` là nhãn 2023,
  `prog_lag2` là nhãn 2022.
- `prog_mean_lag13` lấy trung bình ba năm gần nhất để giảm ảnh hưởng của một năm bất thường; `prog_change_lag12` cho biết
  chương trình đang đi lên hay đi xuống; `prog_std_lag13` cho biết chương trình ổn định hay dao động.
- `cutoff_floor_lag1` đánh dấu chương trình "đứng ở ngưỡng sàn": điểm chuẩn năm trước ≤ 18 và là số tròn hoặc nửa (15; 15,5;
  16…). Giả thuyết: các chương trình này đặt điểm theo ngưỡng sàn nên **điểm thô** đứng yên, còn **phân vị** chạy theo độ
  khó đề, khác với chương trình cạnh tranh. Mục 5.2 cho thấy 15 điểm là mức điểm chuẩn phổ biến nhất (7.985 dòng).

**Đặc trưng đã bỏ (bản 5.1).** Bản 5.0 có năm đặc trưng lấy từ đề án tuyển sinh năm $\text{year}$: `is_new_program`,
`num_blocks`, `num_blocks_listed`, `weighted_subject`, `block_science_share`. Đề án năm nay không có tại thời điểm dự báo
(mục 1), nên các đặc trưng này bị bỏ; `is_new_program` luôn bằng 0 trong phạm vi mô hình mới. Bể ứng viên còn 38 đặc trưng.

**Kết quả kiểm nghiệm thực tế.**

| Đặc trưng | Khuyết | Spearman với nhãn | Spearman với phần dư | Vòng 1: hơn lag-1 bao nhiêu khi dùng một mình [CI 95%] |
| --- | --- | --- | --- | --- |
| `prog_prior` | 0,0% | 0,881 | −0,096 | **−0,0141 [−0,0273; −0,0028]** |
| `prog_lag2` | 5,8% | 0,800 | −0,048 | −0,0058 [−0,0312; 0,0179] |
| `prog_lag3` | 29,3% | 0,733 | −0,004 | −0,0071 [−0,0354; 0,0190] |
| `prog_mean_lag13` | 0,0% | 0,856 | −0,056 | −0,0079 [−0,0310; 0,0125] |
| `prog_change_lag12` | 5,8% | 0,297 | −0,025 | −0,0102 [−0,0320; 0,0111] |
| `prog_std_lag13` | 1,1% | 0,237 | 0,005 | −0,0118 [−0,0377; 0,0120] |
| `prog_history_years` | 0,0% | 0,066 | −0,222 | −0,0083 [−0,0370; 0,0176] |

| Đặc trưng | Khuyết | Spearman với nhãn | Spearman với phần dư | Vòng 1: hơn lag-1 bao nhiêu khi dùng một mình [CI 95%] |
| --- | --- | --- | --- | --- |
| `cutoff_lag1` | 0,0% | −0,824 | −0,159 | −0,0110 [−0,0352; 0,0163] |
| `cutoff_floor_lag1` | 0,0% | 0,723 | 0,155 | −0,0051 [−0,0268; 0,0168] |
| `cutoff_rows_lag1` | 0,0% | −0,172 | 0,012 | −0,0058 [−0,0306; 0,0161] |

*Minh chứng:* [evaluation.json](../../reports/evaluation.json) (`feature_selection.steps`: Gain vòng 1 và CI của từng ứng viên), [feature_analysis.json](../../reports/feature_analysis.json) (`features`: khuyết, Spearman).

- Quán tính là nguồn thông tin chính, nay nằm sẵn trong mục tiêu: mọi mô hình học phần thay đổi so với lag-1 (D19). Tức là
  mô hình không đoán thẳng phân vị năm nay, mà đoán "năm nay lệch so với năm ngoái bao nhiêu"; dự báo cuối cùng là phân vị
  năm ngoái cộng phần lệch đó. Không có đặc trưng nào thì phần lệch bằng 0, chính là mốc lag-1 (RMSE 0,1693 trên năm phát
  triển), điểm xuất phát của mọi quyết định (D21). Dùng `prog_prior` làm đặc trưng **kém lag-1** (−0,0141 [−0,0273; −0,0028]):
  mô hình học quan hệ "mức thay đổi theo mức phân vị" từ các năm trước, nhưng quan hệ đó không lặp lại giữa các năm (mục 9.2,
  #21).
- Không đặc trưng lịch sử nhãn nào hơn lag-1 khi dùng một mình (mức lợi điểm đều âm). Trong phạm vi mô hình, mọi chương trình đều có ít nhất hai năm
  lịch sử, nên các trễ xa gần như trùng `prog_prior` (`prog_prior`–`prog_mean_lag13` Spearman 0,948). Bản 5.0 có tín hiệu chủ
  yếu nhờ phân biệt chương trình mới (khuyết trễ) với chương trình cũ. Thử cả nhóm 9 đặc trưng quanh `prog_prior` như một khối
  cũng không hơn lag-1 (−0,0021 [−0,0140; 0,0117]; mục 5.5).
- `cutoff_floor_lag1` tương quan với phần dư 0,155 nhưng không hơn lag-1 (−0,0051 [−0,0268; 0,0168]). Ở bản 5.2, khi đo so với nền
  {`prog_prior`}, nó là đặc trưng duy nhất có tín hiệu và vào mô hình phát hành; tín hiệu đó chủ yếu là sửa lỗi của nền
  {`prog_prior`} (số lịch sử; mục 9.2, #23).

### 5.3 Trường, ngành và nhóm ngành (`silver/majors`, phân giải ngành trong `silver/cutoff_scores`)

**Đặc điểm của dữ liệu.**
- Phân giải ngành của 42.852 dòng trong phạm vi: 26.607 `unique_code`, 3.645 `exact_title`, 443 `longest_title_phrase`,
  8.108 `ambiguous`, 4.049 `code_not_in_catalog`. 11.252 chương trình-năm có nhãn không xác định được ngành. *Minh chứng:* [spec_verification.json](../../reports/spec_verification.json) (`in_scope_mapping`); [modeler_audit.json](../../reports/modeler_audit.json) (`program_years_major_unknown`).
- 53/451 tên ngành xuất hiện ở nhiều nhóm ngành trong danh mục; 426/562 mã `ambiguous` có mọi ứng viên **cùng một tên ngành**,
  chỉ khác nhóm. Phần lớn trường hợp mơ hồ là mơ hồ về nhóm, không phải về ngành. *Minh chứng:* [spec_verification.json](../../reports/spec_verification.json) (`distinct_major_names` 451, `names_in_more_than_one_group` 53, `in_scope_ambiguous_codes` 562, `ambiguous_codes_all_candidates_same_name` 426).
- Trong phạm vi mô hình, mỗi trường-năm có trung vị 10 chương trình có nhãn, tối đa 99. *Minh chứng:* [spec_verification.json](../../reports/spec_verification.json) (`labelled_programs_per_school_year_median`, `labelled_programs_per_school_year_max`).

*Giải thích.* Một dòng điểm chuẩn chỉ dùng được cho đặc trưng ngành khi biết nó thuộc ngành nào (mục 4.3). Trong 562 mã
`ambiguous` trong phạm vi, 426 mã là "cùng tên ngành, khác nhóm ngành": biết chắc ngành, chỉ không biết nhóm. Hiện hệ thống
vẫn để khuyết cả ngành ở các trường hợp này (phương án khác ở mục 9.2, #8).

**Đại lượng dùng chung.** $\text{Peers}_{\text{level}}$ là các chương trình có nhãn năm $\text{year}-1$ cùng
$\text{level} \in \{\text{school}, \text{major}, \text{group}\}$ với $\text{program}$ (cùng `school_id`, `major_name` hoặc
`major_group_name`), kể cả chính $\text{program}$. Các thống kê
$\operatorname{mean}, \operatorname{median}, \min, \max, \operatorname{std}$ (mẫu số $n-1$) và $\lvert\cdot\rvert$ lấy trên
$\{\text{cutoff\_rank}_{p,\text{year}-1} : p \in \text{Peers}_{\text{level}}\}$. Hậu tố `_lag2` là cùng thống kê ở năm
$\text{year}-2$.

*Ví dụ minh họa.* Khi dự báo chương trình Kế toán của trường A năm 2024: $\text{Peers}_{\text{school}}$ là mọi chương trình
của trường A có nhãn năm 2023; `school_mean_lag1` là trung bình phân vị của chúng, cho biết "trường A nhìn chung lấy top bao
nhiêu". $\text{Peers}_{\text{major}}$ là mọi chương trình Kế toán trên cả nước có nhãn năm 2023; `major_mean_lag1` cho biết
mặt bằng ngành Kế toán. `delta_prog_school` = phân vị năm trước của chương trình trừ `school_mean_lag1`: số âm nghĩa là chương
trình khó vào hơn mức chung của trường.

Trường, ngành, nhóm ngành của $\text{program}$ là của bản ghi năm $\text{year}-1$ (mục 5.2). Bản 5.1 bỏ
$\text{cold\_start}$ (gán `prog_prior` cho chương trình mới bằng mặt bằng trường, ngành): chương trình không có nhãn năm trước
không được dự báo (mục 5.0).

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

| Đặc trưng | Khuyết | Spearman với nhãn | Spearman với phần dư | Vòng 1: hơn lag-1 bao nhiêu khi dùng một mình [CI 95%] |
| --- | --- | --- | --- | --- |
| `school_mean_lag1` | 0,0% | 0,752 | −0,067 | −0,0136 [−0,0331; 0,0036] |
| `school_median_lag1` | 0,0% | 0,741 | −0,073 | −0,0108 [−0,0275; 0,0055] |
| `school_min_lag1` | 0,0% | 0,617 | 0,066 | −0,0096 [−0,0298; 0,0120] |
| `school_max_lag1` | 0,0% | 0,550 | −0,247 | **−0,0149 [−0,0311; −0,0003]** |
| `school_std_lag1` | 0,8% | −0,040 | −0,123 | **−0,0201 [−0,0394; −0,0016]** |
| `school_n_lag1` | 0,0% | −0,127 | −0,078 | −0,0108 [−0,0317; 0,0105] |
| `school_change_lag12` | 3,5% | 0,216 | 0,055 | −0,0182 [−0,0392; 0,0025] |
| `school_major_city` | 0,0% | −0,321 | −0,039 | −0,0056 [−0,0297; 0,0160] |
| `delta_prog_school` | 0,0% | 0,526 | −0,043 | −0,0104 [−0,0356; 0,0127] |
| `inter_prior_school` | 0,0% | 0,862 | −0,074 | −0,0127 [−0,0325; 0,0082] |

| Đặc trưng | Khuyết | Spearman với nhãn | Spearman với phần dư | Vòng 1: hơn lag-1 bao nhiêu khi dùng một mình [CI 95%] |
| --- | --- | --- | --- | --- |
| `major_mean_lag1` | 25,6% | 0,569 | −0,088 | −0,0111 [−0,0367; 0,0125] |
| `major_median_lag1` | 25,6% | 0,538 | −0,118 | −0,0111 [−0,0370; 0,0133] |
| `major_n_lag1` | 25,6% | 0,083 | 0,004 | −0,0092 [−0,0333; 0,0118] |
| `major_std_lag1` | 27,2% | 0,007 | −0,207 | −0,0097 [−0,0291; 0,0097] |
| `major_change_lag12` | 25,8% | 0,124 | 0,066 | −0,0127 [−0,0364; 0,0070] |
| `group_mean_lag1` | 25,6% | 0,486 | −0,107 | −0,0118 [−0,0394; 0,0146] |
| `group_n_lag1` | 25,6% | −0,197 | −0,107 | −0,0176 [−0,0401; 0,0017] |
| `delta_prog_major` | 25,6% | 0,676 | −0,059 | −0,0079 [−0,0292; 0,0119] |
| `delta_major_group` | 25,6% | 0,281 | 0,012 | −0,0113 [−0,0329; 0,0100] |
| `inter_school_major` | 25,6% | 0,811 | −0,069 | −0,0081 [−0,0349; 0,0169] |

*Minh chứng:* [feature_analysis.json](../../reports/feature_analysis.json) (`features`, các nhóm `school`, `major`); [evaluation.json](../../reports/evaluation.json) (`feature_selection.steps[1].candidates`).

- Mặt bằng trường và ngành có tương quan cao với nhãn (0,5–0,9) nhưng gần như **không tương quan với phần dư**: thông tin của
  chúng phần lớn đã có trong `prog_prior`. Nói cách khác: trường tốt thì chương trình khó vào, nhưng điều đó đã thể hiện ngay
  trong phân vị năm ngoái của chính chương trình, nên biết thêm "trường tốt" không giúp đoán năm nay lệch bao nhiêu.
- Tỷ lệ khuyết 25,6% ở đặc trưng ngành, nhóm ngành đến từ các chương trình-năm không xác định được ngành (mục 4.3, 5.2):
  $\text{Peers}$ luôn chứa chính chương trình, nên khi đã biết ngành thì nhóm so sánh không rỗng. `major_std_lag1` khuyết thêm
  (27,2%) khi ngành chỉ có một chương trình, vì độ lệch chuẩn cần ít nhất 2 giá trị; `major_change_lag12` (25,8%) cần thêm số
  liệu năm $\text{year}-2$.
- Mẫu hình chung: **cả 20 đặc trưng** của nhóm này có mức lợi điểm âm khi dùng một mình; không đặc trưng nào hơn lag-1.
  Khối {`major_mean_lag1`, `major_median_lag1`} cũng không hơn (−0,0094 [−0,0351; 0,0139]).
- Các thống kê quy mô và phân tán ở cấp trường (`school_std_lag1`, `school_change_lag12`) và `group_n_lag1` kém lag-1 nhiều
  nhất (từ −0,0176 đến −0,0201); `school_std_lag1` và `school_max_lag1` kém chắc chắn (CI nằm dưới 0).

### 5.4 Google Trends (`silver/trend_*`)

**Đặc điểm của dữ liệu.**
- Chuỗi $\text{interest}_{\text{entity},\text{month}}$ theo tháng, có từ 2004 (240.846 điểm), của 268 trường, 422 ngành và
  32 nhóm ngành. Google chuẩn hóa mỗi lần thu thập về $[0, 100]$ theo đỉnh, nên dữ liệu quan sát là

  $$\text{interest}_{\text{entity},\text{month}} = \text{scale}_{\text{entity}} \cdot \text{true\_interest}_{\text{entity},\text{month}}$$

  với hằng số $\text{scale}_{\text{entity}} > 0$ chưa biết. Nói cách khác: Google không cho biết số lượt tìm kiếm thật, chỉ cho
  một chỉ số 0–100 trong đó tháng cao nhất được đặt là 100. Nếu thu thập riêng, một trường lớn và một ngành nhỏ đều có đỉnh 100, nên con số
  tuyệt đối của hai chuỗi khác nhau không so sánh được với nhau. **80,0% chuỗi có đỉnh nhỏ hơn 100**: Fetcher gửi 5 truy vấn một yêu cầu và Google chuẩn hóa chung
  các chuỗi trong một yêu cầu, nên mỗi yêu cầu có đúng một chuỗi đạt 100 (176/176 yêu cầu). Các chuỗi không dẫn đầu có đỉnh
  trung vị 4 (54,3% có đỉnh ≤ 5), và 19,1% chuỗi bằng 0 toàn bộ: độ phân giải bị mất do làm tròn về số nguyên. Bản 5.0 ghi
  "mọi chuỗi có đỉnh 100" là sai, do Cleaner đọc `max_interest` thành null (đã sửa, mục 4.4); con số 80% của bản 4.0 là đúng.
  $\text{scale}_{\text{entity}}$ vẫn khác nhau giữa các thực thể nên mức tuyệt đối không so sánh được; $\text{yoy}$ (so một
  thực thể với chính nó) không bị ảnh hưởng bởi $\text{scale}$ khi $\text{smoothing} = 0$.
- **Tính mùa vụ rõ.** Hồ sơ theo tháng (chuẩn hóa về trung bình của từng chuỗi): tháng 1–2 thấp nhất (0,72; 0,66), đỉnh tháng
  7 (1,45), tháng 8 (1,41) và tháng 12 (1,02); đủ 12 tháng từ tháng 1: 0,72; 0,66; 1,06; 0,94; 0,91; 0,92; 1,45; 1,41; 1,08; 0,95;
  0,90; 1,02. Tính trên 694 chuỗi có trung bình dương, năm 2004–2025. *Minh chứng:* [spec_verification.json](../../reports/spec_verification.json) (`seasonality_profile_2004_2025`, `seasonality_peak_month`).
- **Thưa.** Tỷ lệ năm có tổng cửa sổ bằng 0: ngành 57,5%, nhóm ngành 63,4%, trường 27,7% (năm 2016–2025); tỷ lệ `yoy` khuyết tương ứng 55,1%,
  60,9%, 25,2%. *Minh chứng:* [spec_verification.json](../../reports/spec_verification.json) (`zero_window_share_pct`, `yoy_missing_share_pct`). Tỷ lệ này tính trên dòng entity-năm; tỷ lệ khuyết của đặc trưng ở bảng dưới tính trên chương trình-năm nên khác.
- **Ghép nhầm chủ đề.** 10 từ khóa ngành và 3 từ khóa nhóm ngành được Google ghép với chủ đề là một trường (`topic_is_school`). *Minh chứng:* [spec_verification.json](../../reports/spec_verification.json) (`topic_is_school_by_type`).
- Dữ liệu theo vùng (196 truy vấn) và truy vấn liên quan (89 truy vấn) là **ảnh chụp toàn kỳ** (`date_range = all`), chứa
  thông tin của các năm sau năm dự báo. Dùng chúng làm đặc trưng là rò rỉ, nên chúng không vào bể ứng viên. Ví dụ: khi tái
  hiện dự báo năm 2019, một con số trung bình 2004–2026 đã "biết" mức quan tâm của 2020–2026, điều không thể có vào năm 2019.

*Minh chứng:* [feature_analysis.json](../../reports/feature_analysis.json) (`trends_batches`: 879 truy vấn, 176 yêu cầu, 79,98% chuỗi có đỉnh dưới 100, 19,11% chuỗi bằng 0, đỉnh trung vị của chuỗi không dẫn đầu là 4, 54,34% có đỉnh ≤ 5); [spec_verification.json](../../reports/spec_verification.json) (`regions_queries` 196, `related_queries` 89, `keyword_type_counts`, `topic_is_school_by_type`).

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

*Ví dụ minh họa.* Ngành B có tổng chỉ số tháng 1–6 là 200 năm 2023 và 300 năm 2024. Với $\text{smoothing} = 1$:
$\text{yoy}_{2024} = \ln(301/201) \approx 0{,}40$, tức mức quan tâm tăng khoảng 50%. $\text{yoy}$ dương là tăng, âm là giảm,
0 là không đổi. Ý tưởng của đặc trưng: ngành được tìm kiếm nhiều hơn năm trước thì có thể nhiều thí sinh đăng ký hơn, và điểm
chuẩn lấy top cao hơn.

**Vì sao chỉ dùng tháng 1–6.** Người ta tìm kiếm nhiều nhất vào tháng 7–8 (mục trên), sau kỳ thi. Nếu
dùng cả tháng 7–8, đặc trưng có thể chứa phản ứng của người dùng **sau khi** đã biết điểm thi hay điểm chuẩn, tức là rò rỉ.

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

| Đặc trưng | Khuyết | Spearman với nhãn | Spearman với phần dư | Vòng 1: hơn lag-1 bao nhiêu khi dùng một mình [CI 95%] |
| --- | --- | --- | --- | --- |
| `trend_school_yoy` | 22,3% | −0,030 | −0,125 | −0,0154 [−0,0388; 0,0066] |
| `trend_major_yoy` | 57,7% | 0,001 | 0,009 | −0,0093 [−0,0337; 0,0128] |
| `trend_group_yoy` | 56,6% | 0,018 | −0,058 | −0,0112 [−0,0327; 0,0109] |
| `trend_major_yoy_clean` | 59,8% | 0,007 | 0,021 | −0,0093 [−0,0335; 0,0132] |

*Minh chứng:* [feature_analysis.json](../../reports/feature_analysis.json) (`features`, nhóm `trends`); [evaluation.json](../../reports/evaluation.json) (`feature_selection.steps[1].candidates`).

- **Nghiên cứu cho thấy Google Trends không có đóng góp.** Tương quan của cả bốn đặc trưng với nhãn không quá 0,03 về độ lớn
  (gần như không liên quan); cả bốn có mức lợi điểm âm khi dùng một mình, và bước chọn đặc trưng không nhận đặc trưng nào. Kết
  luận giống các bản trước (0/4 đặc trưng có ích).
- Bỏ các từ khóa ghép nhầm chủ đề không thay đổi kết luận (`trend_major_yoy` và bản `_clean` có Spearman 1,000 với nhau; khối
  hai đặc trưng này: −0,0096 [−0,0332; 0,0116]).
- Dữ liệu Trends **vẫn được giữ**: Cleaner làm sạch, Modeler tính `trends_yoy`, giao diện Trends mô tả (ghi rõ không dùng trong
  mô hình), và bể ứng viên giữ bốn đặc trưng để kiểm nghiệm lại. Một nguyên nhân khả dĩ là cách thu thập (5 truy vấn chuẩn hóa
  chung, làm tròn mất độ phân giải); đề xuất thu thập lại ở [side-problem-plan.md](side-problem-plan.md), mục 5.

### 5.5 Phương pháp kiểm nghiệm đặc trưng

*Tóm tắt bằng lời.* Mỗi đặc trưng được nhìn qua đúng **một câu hỏi**: "thêm nó vào thì dự báo có tốt hơn trạng thái hiện tại
một cách chắc chắn không?". Trạng thái xuất phát là mốc lag-1 (năm nay giống năm ngoái). Câu hỏi này chính là bước 1 của chuỗi
quyết định ở mục 6 (D21): kết quả ở các bảng mục 5.1–5.4 là **vòng đầu** của bước đó, nên phần mô tả đặc trưng và quyết định
chọn đặc trưng dùng cùng một phép đo, cùng một mốc. Phần mô tả còn lại (tỷ lệ khuyết, tương quan) không quyết định gì.

**Giao thức.** Năm phát triển 2019–2023 (15.422 chương trình-năm có nhãn đến 2023 dùng cho mô tả; 14.000 chương trình-năm
đánh giá), cửa sổ mở rộng theo năm (dự báo năm $\text{year}$ bằng mô hình học từ các năm $< \text{year}$), tham số LightGBM
mặc định của `model.params` (`n_estimators` 400, `learning_rate` 0,03, `num_leaves` 15, `min_child_samples` 40, `subsample`
và `colsample_bytree` 0,8).

**Mục tiêu học** (bản 5.2, D19): mọi mô hình học phần thay đổi so với lag-1, $\text{cutoff\_rank} - \text{prog\_prior}$, và
dự báo $\text{prog\_prior} + \hat f$. Không có đặc trưng nào thì $\hat f = 0$ (lớp `NoChange`), tức chính là mốc lag-1.

**Mỗi "mô hình" là trung bình dự báo của 5 LightGBM chỉ khác `random_state`** (`model.seeds` = 42–46, lớp `SeedEnsemble`).
Lý do: lấy mẫu con dòng và cột làm một lần huấn luyện đơn lẻ dao động theo seed, và khoảng tin cậy bootstrap không đo được
dao động đó. Nói đơn giản: LightGBM mỗi lần huấn luyện chọn ngẫu nhiên 80% dòng và 80% cột (`subsample`,
`colsample_bytree`), nên đổi "hạt giống ngẫu nhiên" (seed) là kết quả đổi theo. Nếu một đặc trưng làm RMSE giảm 0,0005 trong
khi riêng việc đổi seed đã làm RMSE lệch 0,0008, thì không phân biệt được tác dụng thật với may rủi. Lấy trung bình 5 lần
huấn luyện với 5 seed làm phần may rủi nhỏ đi; ứng viên được nhận còn phải đạt lại với hai bộ seed khác (`model.check_seeds`,
mục 6.1). Độ dao động đo trực tiếp:

| Mô hình | RMSE trung bình 5 seed | RMSE từng seed (min – max) | Độ lệch chuẩn giữa các seed |
| --- | --- | --- | --- |
| {`prog_prior`} | 0,18340 | 0,18300 – 0,18367 | 0,00027 |
| toàn bể | 0,16791 | 0,16759 – 0,16945 | 0,00076 |

*Minh chứng:* [feature_analysis.json](../../reports/feature_analysis.json) (`seed_check`).

Độ lệch chuẩn giữa các seed của một mô hình đơn lẻ (0,0003–0,0008) cùng cỡ với tác dụng của nhiều đặc trưng; trung bình 5 seed
giảm độ lệch chuẩn này khoảng $\sqrt{5}$ lần.

| Phép đo | Định nghĩa |
| --- | --- |
| Khuyết | Tỷ lệ giá trị khuyết |
| Spearman với nhãn | Tương quan hạng với `cutoff_rank` |
| Spearman với phần dư | Tương quan hạng với `cutoff_rank − prog_prior`: phần nhãn quán tính chưa giải thích |
| Vòng 1: hơn lag-1 bao nhiêu | $\text{RMSE}(\text{lag-1}) - \text{RMSE}(\text{mô hình chỉ có đặc trưng đó})$ trên năm phát triển |
| Ứng viên khối | Nhóm đặc trưng nối với nhau bởi \|Spearman\| > `model.group_threshold` = 0,9, được thử như một ứng viên |
| CI 95% | Bootstrap hai chiều theo trường và theo năm, 500 lần (D23) |

**Giải thích các phép đo.**
- **Spearman** là tương quan theo thứ hạng, từ −1 đến 1: gần 1 là đặc trưng lớn thì nhãn lớn, gần 0 là không liên quan.
  "Spearman với phần dư" quan trọng hơn: phần dư là phần nhãn mà "năm nay giống năm ngoái" chưa giải thích; đặc trưng tương
  quan với phần dư mới có khả năng cải thiện dự báo. Tương quan chỉ để mô tả: một đặc trưng tương quan với phần dư vẫn có thể
  không giúp mô hình (ví dụ `score_prior_delta`, mục 5.1).
- **Vòng 1** hỏi: "dùng riêng đặc trưng này thì có hơn lag-1 không?". Số dương là tốt hơn lag-1. Đặc trưng được nhận khi cận
  dưới CI > 0 (quy tắc chung, mục 6.1). Các vòng sau hỏi cùng câu hỏi nhưng so với mô hình đã có các đặc trưng được nhận trước
  đó (mục 6.2).
- **Ứng viên khối.** Chọn tiến dần thêm từng ứng viên một, nên có thể bỏ sót những đặc trưng chỉ có ích khi đi cùng nhau. Thử
  cả nhóm đặc trưng tương quan mạnh như một ứng viên kiểm tra đúng chỗ yếu này, bằng chính quy tắc nhận, không cần một phép đo
  riêng.
- **CI 95% bằng bootstrap hai chiều.** Lấy ngẫu nhiên có hoàn lại các **trường** (không phải từng chương trình) và, độc lập,
  các **năm**; tính lại mức chênh RMSE, lặp 500 lần; 95% kết quả nằm giữa hai cận của CI. Lấy theo trường vì các chương trình
  cùng trường thường lên xuống cùng nhau; lấy theo năm vì một đặc trưng có thể giúp ở năm này mà hại ở năm khác, và năm dự báo
  là một năm mới. Nếu bỏ một trong hai, CI hẹp giả tạo. CI không chứa 0 nghĩa là chênh lệch (tốt hơn hay kém hơn) đủ chắc chắn.

**Kết quả vòng 1** (41 ứng viên: 38 đặc trưng lẻ và 3 khối). *Minh chứng:* [evaluation.json](../../reports/evaluation.json) (`feature_selection.steps[1].candidates`, `feature_selection.groups`).
- **Không ứng viên nào hơn lag-1 chắc chắn.** Chỉ `block_population_ratio` có mức lợi điểm dương: 0,0046 [−0,0168; 0,0254].
- **36 ứng viên không phân biệt được với lag-1** (CI chứa 0), mức lợi điểm đều âm, kể cả ba khối (khối 9 đặc trưng quanh
  `prog_prior`: −0,0021 [−0,0140; 0,0117]).
- **4 ứng viên kém lag-1 chắc chắn** (CI nằm dưới 0): `score_prior`, `school_std_lag1`, `school_max_lag1`, `prog_prior`.

| Nguồn | Số đặc trưng | Hơn lag-1 chắc chắn | Kém lag-1 chắc chắn |
| --- | --- | --- | --- |
| Điểm chuẩn: lịch sử nhãn (`program_history`, mục 5.2) | 7 | 0 | 1 |
| Điểm chuẩn: dòng điểm chuẩn (`cutoff_rows`, mục 5.2) | 3 | 0 | 0 |
| Phổ điểm (`score_distribution`, mục 5.1) | 4 | 0 | 1 |
| Trường (`school`, mục 5.3) | 10 | 0 | 2 |
| Ngành, nhóm ngành (`major`, mục 5.3) | 10 | 0 | 0 |
| Google Trends (`trends`, mục 5.4) | 4 | 0 | 0 |
| **Tổng** | **38** | **0** | **4** |

Với bootstrap chỉ theo trường (bản 5.4, số lịch sử), bảng này là 1 đặc trưng hơn và 37 đặc trưng kém lag-1 chắc chắn *(minh chứng: [spec_verification.json](../../reports/spec_verification.json), `lịch sử 5.4 (vòng 1, bootstrap chỉ theo trường)`, tính lại bằng hàm hiện tại vì Gold và mô hình vòng 1 không đổi)*. Lấy mẫu
cả năm làm hầu hết các kết luận "chắc chắn" mất đi: chênh lệch giữa các năm lớn hơn chênh lệch giữa các đặc trưng. Kết luận
đúng với năm phát triển: **không đặc trưng nào hơn lag-1 ổn định qua các năm**; 37/38 đặc trưng có mức lợi điểm âm.

Đa số đặc trưng có mức lợi điểm âm khi dùng một mình, vì hai nguyên nhân: (1) phạm vi mô hình bỏ chương trình mới và chương trình một năm
lịch sử, là nhóm mà các đặc trưng trễ xa, mặt bằng trường, ngành từng giúp nhiều nhất; (2) năm phát triển đầu tiên (2019) chỉ có
một năm huấn luyện (2018), nên mọi đặc trưng mang mức riêng của năm (độ khó đề, số thí sinh) bị ngoại suy sai (mục 5.1; mục
9.2, #21).

**Các nhóm tương quan** (|Spearman| > 0,9 trên tập có nhãn năm ≤ 2023): `trend_major_yoy`–`trend_major_yoy_clean` 1,000;
`school_mean_lag1`–`school_median_lag1` 0,978; `prog_lag2`–`prog_mean_lag13` 0,967; `prog_prior`–`inter_prior_school` 0,966;
`major_mean_lag1`–`major_median_lag1` 0,957; `prog_prior`–`prog_mean_lag13` 0,948; `prog_prior`–`score_prior` 0,942. Các cặp
nối thành 3 khối: {`prog_prior`, `prog_lag2`, `prog_lag3`, `prog_mean_lag13`, `score_prior`, `school_mean_lag1`,
`school_median_lag1`, `inter_prior_school`, `inter_school_major`}, {`major_mean_lag1`, `major_median_lag1`},
{`trend_major_yoy`, `trend_major_yoy_clean`}. *Minh chứng:* [spec_verification.json](../../reports/spec_verification.json) (mục 5.5, cặp đặc trưng có |Spearman| > 0,9); [feature_analysis.json](../../reports/feature_analysis.json) (`groups`); [evaluation.json](../../reports/evaluation.json) (`feature_selection.groups`).

**So với các bản trước** (số lịch sử, không còn trong `reports/`). Đến bản 5.3, mục này trình bày bốn nhãn ("đóng góp riêng",
"gây hại", "có tín hiệu, trùng lặp", "không đo được tác dụng") từ hai phép đo: *thêm một* (so với mô hình rỗng, lag-1 cộng mức
thay đổi trung bình) và *bỏ một* (so với mô hình đủ 38 đặc trưng), cộng *bỏ một theo nhóm*. Hai phép đo dùng hai mốc khác nhau,
và khác mốc của quyết định chọn đặc trưng, nên nhãn có thể nói ngược với quyết định: bản 5.3 có 29 đặc trưng "gây hại" và 6
"đóng góp riêng", nhưng chỉ chọn `block_population_ratio`, đặc trưng mang nhãn "có tín hiệu, trùng lặp". Ở bản 5.2, nhãn còn
dùng để lọc ứng viên và đã loại nhầm `block_population_ratio` (#23). Bản 5.4 bỏ bốn nhãn và các phép đo đó; còn lại một phép đo
dùng chung với quyết định (D21). Bản 5.5 giữ phép đo đó và thêm lấy mẫu theo năm vào CI (D23).

### 5.6 Mô hình phân phối và xác suất

*Tóm tắt bằng lời.* Mô hình không chỉ đưa ra một con số "điểm chuẩn năm nay là top 12%", mà đưa ra một **phân phối**: giá
trị khả dĩ nhất ($\mu$) và mức không chắc chắn ($\sigma$). Từ phân phối đó mới tính được xác suất đỗ của từng thí sinh. Mục
này mô tả cách dựng phân phối và cách đổi nó ra xác suất.

**Không gian mô hình.** Hai phương án, chọn bằng dữ liệu (mục 6.4):
- **raw:** $\text{cutoff\_rank} \mid \mathbf{features} \sim \mathcal{N}(\mu, \sigma^2)$, cắt về $[0, 1]$;
- **logit:** $\operatorname{logit}(\text{cutoff\_rank}) = \ln\frac{\text{cutoff\_rank}}{1 - \text{cutoff\_rank}} \mid \mathbf{features}
  \sim \mathcal{N}(\mu, \sigma^2)$, với $\text{cutoff\_rank}$ được kẹp vào $[10^{-4}, 1 - 10^{-4}]$ trước khi biến đổi.

Bước hiệu chỉnh của bản 5.2 chọn **logit** (mục 6.4). Ký hiệu $g$ là phép biến đổi của không gian đã chọn.

*Vì sao có phương án logit.* Phân vị luôn nằm trong $[0, 1]$, nhưng phân phối chuẩn trải ra vô hạn hai phía. Với chương
trình top 2%, phân phối chuẩn quanh 0,02 sẽ đặt một phần xác suất vào vùng âm, vô nghĩa. Phép logit kéo giãn $[0, 1]$ thành
toàn trục số, nên phân phối chuẩn trên thang logit luôn cho phân vị hợp lệ khi đổi ngược lại. Hệ quả thêm: gần hai đầu (top
rất cao hoặc gần như ai cũng đỗ), một khoảng nhỏ trên thang phân vị tương ứng một khoảng lớn trên thang logit, nên mô hình
phân biệt tốt hơn ở hai đầu. Ví dụ: $g(0{,}02) \approx -3{,}89$, $g(0{,}2) \approx -1{,}39$, $g(0{,}5) = 0$, $g(0{,}8) \approx
1{,}39$, $g(0{,}98) \approx 3{,}89$; khoảng 0,02–0,2 trên thang phân vị rộng 2,51 trên thang logit, còn khoảng 0,2–0,5 chỉ
rộng 1,39.

**Thành phần** (mỗi thành phần là một `SeedEnsemble` 5 seed).
- **Mục tiêu học** (D19): mọi thành phần học phần thay đổi so với lag-1, $g(\text{cutoff\_rank}) - g(\text{prog\_prior})$, rồi
  cộng lại $g(\text{prog\_prior})$ (`predict_model`). Mô hình rỗng chính là lag-1.
- $\hat\mu = g(\text{prog\_prior}) + \hat f$: LightGBM hồi quy bình phương sai số trên phần thay đổi.
- $\widehat{\text{quantile}}_{0.1}, \widehat{\text{quantile}}_{0.5}, \widehat{\text{quantile}}_{0.9}$: LightGBM hồi quy phân vị
  (pinball loss) trên phần thay đổi, cộng $g(\text{prog\_prior})$, sắp xếp lại nếu cắt nhau.
- **Hiệu chỉnh conformal (CQR, chuẩn hóa theo độ rộng, D22).** Gọi
  $\text{width} = \widehat{\text{quantile}}_{0.9} - \widehat{\text{quantile}}_{0.1}$. Trên dự báo ngoài mẫu năm
  $\text{year}-1$, mỗi mẫu có điểm phù hợp

  $$\text{conformity}_{\text{sample}} = \frac{\max\left(\widehat{\text{quantile}}_{0.1,\text{sample}} - g(\text{cutoff\_rank}_{\text{sample}}),\
  g(\text{cutoff\_rank}_{\text{sample}}) - \widehat{\text{quantile}}_{0.9,\text{sample}}\right)}{\text{width}_{\text{sample}}}$$

  $\widehat{\text{correction}}$ là phần tử thứ $\lceil (\text{sample\_count}+1)\cdot 0{,}8\rceil$ của $\text{conformity}$ đã
  sắp xếp, và khoảng năm $\text{year}$ là

  $$[\text{lower}, \text{upper}] = g^{-1}\!\left([\widehat{\text{quantile}}_{0.1} - \widehat{\text{correction}}\cdot\text{width},\
  \widehat{\text{quantile}}_{0.9} + \widehat{\text{correction}}\cdot\text{width}]\right)$$

  Mức nới tính theo tỷ lệ độ rộng, không theo đơn vị tuyệt đối: năm hiệu chỉnh có khoảng rộng hay hẹp thì mức nới vẫn
  dùng được cho năm sau. $\text{conformity} \ge -0{,}5$ (thấp nhất khi điểm nằm đúng giữa khoảng), nên
  $\widehat{\text{correction}} \ge -0{,}5$ và khoảng không bao giờ bị lật (#25).

  Giả định: sai số của hai năm liền kề hoán đổi được; giả định này được kiểm tra bằng độ bao phủ từng năm (mục 6.5).

  *Giải thích CQR bằng lời.* Mô hình phân vị đưa ra khoảng $[\widehat{\text{quantile}}_{0.1}, \widehat{\text{quantile}}_{0.9}]$
  với mục tiêu chứa điểm chuẩn thật 80% số lần. Thực tế khoảng này thường quá hẹp hoặc quá rộng. CQR sửa bằng cách nhìn lại
  năm trước: với mỗi chương trình năm $\text{year}-1$, đo xem điểm chuẩn thật nằm ngoài khoảng dự báo bao xa
  ($\text{conformity}$ dương là nằm ngoài, âm là nằm trong, đo bằng số lần độ rộng khoảng). Lấy mức
  $\widehat{\text{correction}}$ sao cho nới mọi khoảng thêm đúng tỷ lệ đó thì 80% chương trình năm trước được chứa trọn ($\widehat{\text{correction}}$ âm nghĩa là thu hẹp khoảng, khi khoảng
  gốc quá rộng). Rồi áp cùng mức đó cho năm $\text{year}$. Cách này đúng nếu năm
  nay "giống" năm trước về mức sai số; năm có cú sốc (đề dễ bất thường, đổi chương trình học) thì không đúng.
- $\sigma$: một trong hai cách, chọn bằng dữ liệu (mục 6.4):
  - `interval`: $\sigma = \left(g(\text{upper}) - g(\text{lower})\right) / \left(2\,\Phi^{-1}(0{,}9)\right)$, riêng cho từng chương trình
    khi mô hình phân vị có đặc trưng; với lag-1 (không đặc trưng) mô hình phân vị trả một phân vị chung của phần thay đổi
    (`NoChange`), nên trên thang logit mọi chương trình trong năm có cùng độ rộng và cùng $\sigma$ (trên thang raw, khoảng bị
    cắt về $[0, 1]$ nên chỉ chương trình chạm biên có độ rộng khác) (#27);
  - `residual`: RMSE (căn của trung bình bình phương) của sai số ngoài mẫu năm trước trong không gian $g$, chung cho mọi
    chương trình: $\sigma_{\text{year}} = \sqrt{\frac{1}{n}\sum_{\text{program}}\left(g(\text{cutoff\_rank}_{\text{program},\text{year}-1}) - \hat\mu_{\text{program},\text{year}-1}\right)^2}$
    (`residual_sd_prev` trong `calibrate`; không trừ trung bình sai số).

  Bước hiệu chỉnh của bản 5.2 chọn `residual` (mục 6.4). Mốc lag-1 (chỉ để so sánh) dùng `interval` trên khoảng conformal
  đối xứng.

  *Giải thích.* $\sigma$ là độ "rộng" của phân phối dự báo. Cách `interval` suy $\sigma$ từ độ rộng khoảng 80% của từng chương
  trình: với phân phối chuẩn, khoảng 80% rộng đúng $2 \times 1{,}2816\,\sigma$ ($\Phi^{-1}(0{,}9) \approx 1{,}2816$), nên chia
  ngược lại ra $\sigma$. Mỗi chương trình có $\sigma$ riêng khi mô hình phân vị có đặc trưng; ở bản phát hành hiện tại (lag-1)
  $\sigma$ `interval` cũng chung trong năm, nên hai cách chỉ khác nhau ở mức $\sigma$ (#27). Cách `residual` dùng một $\sigma$
  chung cho mọi chương trình, bằng RMSE của sai số dự báo năm trước.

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

*Đọc công thức bằng lời.* Đổi phân vị của thí sinh sang cùng thang $g$ với dự báo, đo xem nó cách giá trị dự báo $\mu$ bao
nhiêu lần $\sigma$, rồi tra bảng phân phối chuẩn. Thí sinh có phân vị nhỏ hơn hẳn $\mu$ (giỏi hơn hẳn mức điểm chuẩn dự báo)
thì xác suất gần 1; bằng đúng $\mu$ thì xác suất 0,5; lớn hơn hẳn thì gần 0.

*Ví dụ minh họa* (trên thang raw cho dễ hình dung, $g$ là phép đồng nhất): chương trình có $\mu = 0{,}12$, $\sigma = 0{,}04$.
Thí sinh ở top 8% ($\text{student\_rank} = 0{,}08$): $\Phi((0{,}12 - 0{,}08)/0{,}04) = \Phi(1) \approx 0{,}84$, xếp "cạnh
tranh" (chưa tới ngưỡng an toàn 0,91). Thí sinh ở top 12%: $\Phi(0) = 0{,}5$, xếp "cạnh tranh". Thí sinh ở top 16%: $\Phi(-1) \approx 0{,}16$, xếp "rủi ro
cao".

- Nhiều tổ hợp: $\text{probability}_{\text{student},\text{program},\text{year}} = \max_{\text{block}}
  \text{probability}_{\text{student},\text{program},\text{block},\text{year}}$ trên các tổ hợp của chương trình mà thí sinh có điểm.
  BE, FE hiện chỉ tính cho một tổ hợp thí sinh chọn; phép $\max$ chưa được cài đặt (#28).
- Phân tầng chỉ dựa trên $\text{probability}$: an toàn $\ge 0{,}91$; cạnh tranh $[0{,}31;\ 0{,}91)$; rủi ro cao $< 0{,}31$ (D24, mục 6.7).
- Năm chưa có phổ điểm: $\text{student\_rank}$ tính trên phổ điểm gần nhất, kết quả có cờ `rank_from_proxy_cdf` và phải hiển
  thị cho người dùng.

**Hậu kiểm xác suất bằng nhãn thay thế.** Không có dữ liệu đỗ/trượt của thí sinh. Với mỗi chương trình-năm có nhãn, sinh thí
sinh ảo ở các mức $\text{student\_rank}$ của một lưới, và gán $\text{proxy\_admitted} = \mathbb{1}\{\text{student\_rank} \le
\text{cutoff\_rank}_{\text{program},\text{year}}\}$. Xác suất dự báo ngoài mẫu được đối chiếu với nhãn này bằng Brier score,
log loss và sai số hiệu chỉnh kỳ vọng (ECE, 10 bin).

*Giải thích.* Vì không có danh sách ai đỗ ai trượt, hệ thống tự tạo các "student_rank ảo" ở mọi mức phân vị (lưới
`RANK_GRID`) và dùng cutoff_rank thật để biết mỗi mức đó đỗ hay trượt. Ví dụ (*minh họa*): chương trình có $\text{cutoff\_rank}$ thật là 0,12; student_rank ảo 0,05 và 0,10
được tính là đỗ, ở 0,15 là trượt. Sau đó so xác suất mô hình đưa ra với kết quả này:
- **Brier score:** trung bình bình phương của (xác suất − kết quả 0/1). Càng nhỏ càng tốt.
- **Log loss:** phạt rất nặng khi mô hình tự tin mà sai (ví dụ nói 99% đỗ nhưng thực tế trượt). Càng nhỏ càng tốt.
- **ECE:** chia các dự báo thành 10 nhóm theo xác suất, so xác suất trung bình với tỷ lệ đỗ thực tế trong mỗi nhóm. Mô hình
  "hiệu chỉnh tốt" thì trong nhóm được dự báo 70% đỗ, khoảng 70% thực sự đỗ.

Hai lưới:
- `RANK_GRID`: $\{0{,}01;\ 0{,}02;\ \dots;\ 0{,}99\}$, 99 điểm cách đều. Không dùng 0 và 1 vì ở hai đầu nhãn luôn là 1 hoặc 0, chỉ
  làm đẹp chỉ số;
- `LOG_RANK_GRID`: 60 điểm cách đều theo thang log từ $10^{-4}$ đến 0,99, nhấn vào vùng thí sinh điểm cao.

## 6. Chuỗi quyết định và đánh giá mô hình (`python -m admission_core train`)

### 6.1 Mục đích và giao thức

Bước huấn luyện của pipeline (`python -m admission_core train`, hàm `run_training` của `modeler/run.py`) ra mọi quyết định
của mô hình (đặc trưng, siêu tham số, phân phối) với ứng viên là `CANDIDATE_FEATURES` của `modeler/features.py`, đánh giá kết
quả và ghi vào `reports/evaluation.json` cùng một bản phát hành mới (D28). Không có notebook nào tính lại chuỗi này. Hai phép
kiểm tra không thuộc huấn luyện (K-fold ngẫu nhiên, đối chiếu năm dự báo) nằm trong `scripts-processing/verify_spec_numbers.py`.

*Tóm tắt bằng lời.* Mục 5 mô tả từng đặc trưng; mục 6 chốt cấu hình cuối cùng của mô hình. Mọi lựa chọn đi qua **cùng một
quy tắc**, giống một chuỗi cửa kiểm tra: xuất phát từ mốc lag-1, mỗi bước đề xuất một thay đổi, và thay đổi chỉ được giữ khi
nó làm dự báo tốt hơn **một cách chắc chắn**, kể cả khi tính tới việc năm này khác năm kia. Sau khi chốt mới "thi" một lần
trên năm holdout.

**Quy tắc quyết định chung** (bản 5.4, D21; bản 5.5 thêm lấy mẫu theo năm, D23):

> Trạng thái xuất phát là **mốc lag-1**. Mỗi quyết định so "ứng viên với trạng thái hiện tại" trên năm phát triển 2019–2023,
> bằng sai số ngoài mẫu theo năm và **bootstrap hai chiều theo trường và theo năm** (500 lần). Ứng viên được nhận **chỉ khi
> cận dưới CI 95% của mức lợi > 0**. Ở bước có huấn luyện lại (bước 1, 2), điều kiện này còn phải đúng khi huấn luyện lại với
> từng bộ seed của `model.check_seeds` (47–51 và 52–56). Không nhận thì giữ trạng thái hiện tại.

```
lag-1 ──(1) thêm đặc trưng?──(2) đổi siêu tham số?──(3) đổi phân phối?──► bản phát hành
```

| Bước | Quyết định | Ứng viên | Mức lợi đo bằng | Không nhận thì |
| --- | --- | --- | --- | --- |
| 1 | Đặc trưng (chọn tiến dần) | 38 đặc trưng lẻ và 3 khối đặc trưng tương quan (mục 5.5) | RMSE | dừng thêm |
| 2 | Siêu tham số | bộ đơn giản nhất của lưới `model.search_space` không kém bộ có RMSE thấp nhất quá một sai số chuẩn (D26) | RMSE | giữ `model.params` |
| 3 | Phân phối | phương án tốt nhất trong {raw, logit} × {interval, residual} | log loss | giữ phân phối của mốc lag-1 |

**Mốc lag-1 là một mô hình như mọi mô hình khác** (D23). Khi không có đặc trưng, mô hình điểm cho phần thay đổi bằng 0 (dự
báo chính là `prog_prior`), còn ba mô hình phân vị cho phần thay đổi bằng phân vị thực nghiệm 10%, 50%, 90% của phần thay đổi
trên các năm huấn luyện, đúng giá trị LightGBM học được khi không có đặc trưng. Nhờ vậy lag-1 có khoảng CQR, có hai cách tính
$\sigma$, đi qua bước 3 và được phát hành bằng cùng một đường mã. "Phân phối của mốc lag-1" ở bước 3 là phương án raw /
interval của mô hình này.

Sau chuỗi quyết định: ablation (mục 6.3), độ bao phủ khoảng 80% và đánh giá holdout một lần (mục 6.5, chỉ báo cáo), đối chiếu
với điểm chuẩn thật năm dự báo (mục 6.6), phân tích bổ sung (mục 6.7).

Nguyên tắc:
1. **Cửa sổ mở rộng theo năm.** Dự báo năm $\text{year}$ bằng mô hình học từ các năm $< \text{year}$. Mỗi năm được đánh giá
   cần một mô hình riêng.
2. **Năm phát triển** 2019–2023 (`evaluation.development_years`) dùng cho mọi quyết định; **năm holdout** 2024–2025
   (`evaluation.holdout_years`) chỉ dùng để báo cáo. Đổi năm holdout sau khi đã xem kết quả holdout làm mất tính độc lập của
   đánh giá.
3. **Một mốc cho mọi phép so:** lag-1 (`prog_prior`) là điểm xuất phát của chuỗi quyết định và là mốc của đánh giá holdout. Mô
   hình học phần thay đổi so với lag-1 (D19), nên không có đặc trưng nào thì mô hình chính là lag-1.
4. **Suy luận thống kê: bootstrap hai chiều** (`cluster_bootstrap`, D23). Mỗi lần lấy mẫu lại chọn có hoàn lại các trường và,
   độc lập, các năm; mỗi ô (trường, năm) có trọng số bằng tích số lần trường và năm đó được chọn. Lấy theo trường giữ tương
   quan giữa các chương trình cùng trường; lấy theo năm đưa dao động giữa các năm vào khoảng tin cậy. Đến bản 5.4 chỉ lấy theo
   trường, nên CI bỏ qua việc mức lợi đổi dấu giữa các năm (#24). Với 4–5 năm phát triển, phần theo năm làm CI rộng ra nhiều;
   đây là độ bất định thật khi chỉ có ít năm, không phải nhiễu của phương pháp. *Minh chứng:* [evaluation.json](../../reports/evaluation.json) (`protocol`); [pipeline.yaml](../../config/pipeline.yaml).
5. **Mỗi mô hình LightGBM là `SeedEnsemble` 5 seed** (mục 5.5), cả khi đánh giá lẫn khi phát hành.
6. **Tái lập được:** thứ tự dòng cố định theo `(school_id, score_code, score_year)` (lấy mẫu con của LightGBM phụ thuộc thứ
   tự dòng) và Gold làm tròn 10 chữ số thập phân (mục 9.1, D9), nên hai lần chạy cho cùng một bảng huấn luyện.

**Vì sao không dùng K-fold ngẫu nhiên.** Trên toàn bể đặc trưng, RMSE năm phát triển là 0,1145 với K-fold ngẫu nhiên và
0,1679 với cửa sổ theo năm. K-fold lạc quan hơn 32% vì cùng một chương trình ở năm sau lọt vào tập huấn luyện: khi chấm dự báo
của chương trình X năm 2021, mô hình có thể đã học chính X năm 2022, tức đã "thấy tương lai". *Minh chứng:* [spec_verification.json](../../reports/spec_verification.json) (mục 6.1: `kfold_random_rmse` 0,11447, `expanding_window_rmse` 0,16791, 14.000 dòng).

**Mục tiêu học: phần dư hay trực tiếp** (D19). Cùng 38 đặc trưng, cùng cửa sổ mở rộng và 5 seed, so hai cách đặt mục tiêu:
học phần dư $\text{cutoff\_rank} - \text{prog\_prior}$ rồi dự báo $\text{prog\_prior} + \hat f$, hay học thẳng
`cutoff_rank`. RMSE trên 14.000 chương trình-năm phát triển:

| Mục tiêu | 2019 | 2020 | 2021 | 2022 | 2023 | Toàn bộ |
| --- | --- | --- | --- | --- | --- | --- |
| lag-1 (mốc) | 0,1691 | 0,1749 | 0,1714 | 0,1741 | 0,1581 | 0,1693 |
| phần dư | 0,1951 | 0,1568 | 0,1686 | 0,1718 | 0,1491 | **0,1679** |
| trực tiếp | 0,2190 | 0,1926 | 0,1768 | 0,1735 | 0,1500 | 0,1814 |

Trực tiếp trừ phần dư: 0,0135 [0,0017; 0,0274] (bootstrap hai chiều), phần dư tốt hơn chắc chắn. Phần dư hơn lag-1 ở bốn
trong năm năm nhưng kém năm 2019 (chỉ học từ 2018). *Minh chứng:* [target-parametrization.ipynb](../../scripts-processing/notebooks/target-parametrization.ipynb)
(notebook gọi `fit_model`, `predict_model`, `SeedEnsemble`, `cluster_bootstrap` của gói).

**Sổ quyết định** (kết quả của ba bước; chi tiết ở mục 6.2–6.4). *Minh chứng:* [evaluation.json](../../reports/evaluation.json) (`decisions`).

| Bước | Ứng viên tốt nhất | Mức lợi so với trạng thái hiện tại [CI 95%] | Kết quả |
| --- | --- | --- | --- |
| 1, vòng 1 | `block_population_ratio` | RMSE 0,0046 [−0,0168; 0,0254] | không nhận, dừng |
| 2 | 7 / 80 / 200 (mọi bộ của lưới cho cùng dự báo lag-1) | RMSE 0 [0; 0] | không nhận, giữ `model.params` |
| 3 | logit / residual | log loss 0,0643 [0,0269; 0,1256] | **nhận** |

**Cấu hình phát hành:** mốc lag-1 (không đặc trưng), phân phối logit / residual.

### 6.2 Bước 1: đặc trưng

**Chọn tiến dần** từ mốc lag-1. Mỗi vòng thử thêm lần lượt từng ứng viên còn lại (đặc trưng lẻ hoặc khối) và lấy ứng viên làm
RMSE giảm nhiều nhất; ứng viên đó được nhận theo quy tắc chung, nếu không thì dừng. Khi một khối hay đặc trưng được nhận, các
ứng viên đã nằm trọn trong tập đã chọn bị bỏ khỏi danh sách. *Minh chứng:* [evaluation.json](../../reports/evaluation.json) (`feature_selection.steps`).

| Vòng | Kết quả | Mức lợi [CI 95%] | RMSE |
| --- | --- | --- | --- |
| xuất phát | mốc lag-1 | | 0,1693 |
| 1 | dừng: ứng viên tốt nhất `block_population_ratio` | 0,0046 [−0,0168; 0,0254] | |

Không ứng viên nào trong 41 ứng viên (38 đặc trưng, 3 khối) có cận dưới CI > 0; 4 ứng viên kém lag-1 chắc chắn (`prog_prior`,
`school_max_lag1`, `school_std_lag1`, `score_prior`, mục 5.5). Ứng viên đứng thứ hai là khối 9 đặc trưng quanh `prog_prior`
(−0,0021 [−0,0140; 0,0117]). Mô hình dùng toàn bộ 38 đặc trưng cũng không hơn lag-1 (0,0014 [−0,0127; 0,0124]) *(minh
chứng: [spec_verification.json](../../reports/spec_verification.json), mục 5.5)*.

`block_population_ratio` vẫn có mức lợi điểm cao nhất, như bản 5.4, nhưng mức lợi này đổi dấu giữa các năm (bản 5.4: 2020
+0,0336, 2021 +0,0172, 2022 −0,0317, 2023 −0,0029; số lịch sử). Bootstrap theo trường của bản 5.4 cho CI [0,0012; 0,0079] nên
nhận đặc trưng; khi lấy mẫu cả năm, CI là [−0,0168; 0,0254]. Holdout của bản 5.4 cho thấy kết luận "không nhận" là đúng: mô
hình có đặc trưng này kém lag-1 −0,0313 [−0,0356; −0,0263] (số lịch sử, mục 10).

**So với các bản trước** (số lịch sử). Bản 5.4 nhận `block_population_ratio` với bootstrap theo trường. Bản 5.3 chọn cùng đặc
trưng nhưng xuất phát từ mô hình rỗng (lag-1 cộng mức thay đổi trung bình, RMSE 0,1751, kém lag-1). Bản 5.2 xuất phát từ nền
{`prog_prior`} (0,1834) với 7 ứng viên lọc theo nhãn của mục 5.5 và chọn {`prog_prior`, `cutoff_floor_lag1`} (0,1774), kém
lag-1 (#23).

### 6.3 Bước 2: siêu tham số, và ablation

Lưới `model.search_space`: `num_leaves` ∈ {7, 15, 31}, `min_child_samples` ∈ {20, 40, 80}, `n_estimators` ∈ {200, 400, 800};
`learning_rate` 0,03, `subsample` 0,8, `colsample_bytree` 0,8, `reg_lambda` 1.

*Ý nghĩa các siêu tham số.* `num_leaves`: số nhóm tối đa mỗi cây chia dữ liệu ra, nhiều lá thì cây phức tạp hơn.
`min_child_samples`: số chương trình-năm tối thiểu trong một lá, lớn thì mỗi lá dựa trên nhiều dữ liệu hơn, ít học theo
trường hợp lẻ. `n_estimators`: số cây cộng dồn. Lưới thử mọi tổ hợp 3 × 3 × 3 = 27 cấu hình; bộ chọn theo một sai số chuẩn là ứng viên (D26),
trạng thái hiện tại là `model.params` (15 lá, `min_child_samples` 40, 400 cây; không nằm trong lưới).

Quy tắc chọn trong lưới là **một sai số chuẩn** (D26). Gọi $b$ là bộ có RMSE thấp nhất. Mỗi bộ $c$ được so với $b$ bằng
bootstrap ghép cặp theo trường × năm (500 lần, như D23): hiệu $\text{RMSE}(c) - \text{RMSE}(b)$ và sai số chuẩn của hiệu
lấy từ phân phối bootstrap. Bộ đủ điều kiện khi hiệu $\le$ sai số chuẩn. Trong các bộ đủ điều kiện, chọn bộ có
(số lá, số cây) nhỏ nhất, tie-break bằng `min_child_samples` lớn nhất (điều hòa mạnh hơn). Bộ được chọn là ứng viên, rồi
được so với `model.params` theo quy tắc chung (D21).

Bước 1 không nhận đặc trưng nào, nên không có LightGBM để tinh chỉnh: mọi cấu hình cho cùng dự báo lag-1 (RMSE 0,1693), hiệu
bằng 0, sai số chuẩn bằng 0. Mọi bộ đều đủ điều kiện, và quy tắc chọn bộ đơn giản nhất (7 lá, 200 cây, `min_child_samples`
80), không phải bộ RMSE thấp nhất (7 / 20 / 200) vì hòa. Mức lợi so với `model.params` bằng 0 và bước 2 **không nhận**.
Bước này vẫn chạy để chuỗi quyết định không có nhánh riêng.

*Minh chứng:* [evaluation.json](../../reports/evaluation.json) (`tuning`: 27 `trials` cùng RMSE 0,16933, `best` 7 / 80 / 200, `argmin` 7 / 20 / 200, `accepted` false).

*Số lịch sử (bản 5.4, với {`block_population_ratio`}).* Cấu hình tốt nhất 7 / 20 / 200 hơn `model.params` 0,0006 [−0,0005;
0,0015], không được nhận *(minh chứng: [spec_verification.json](../../reports/spec_verification.json), `lịch sử 5.4 (bước 2, bootstrap chỉ theo trường)`: 0,00056
[−0,00048; 0,00153], `model.params` đọc từ `metadata.json` của bản phát hành 5.4)*.

**Ablation.** Bỏ từng thay đổi đã nhận khỏi mô hình cuối, đo trên năm phát triển bằng cùng phép so. Bước 1 và 2 không nhận thay
đổi nào, nên bảng ablation rỗng. *Minh chứng:* [evaluation.json](../../reports/evaluation.json) (`ablation`).

### 6.4 Bước 3: phân phối

Đánh giá trên năm phát triển, lưới `RANK_GRID`, với mô hình điểm là mốc lag-1:

| Phương án | Brier | Log loss | ECE |
| --- | --- | --- | --- |
| **logit / residual** | **0,0789** | **0,2663** | **0,0169** |
| logit / interval | 0,0795 | 0,2747 | 0,0205 |
| raw / residual | 0,0842 | 0,2935 | 0,0343 |
| raw / interval (phân phối của mốc lag-1) | 0,0822 | 0,3306 | 0,0323 |

*Minh chứng:* [evaluation.json](../../reports/evaluation.json) (`distribution.development`, `distribution.vs_lag1`).

Phương án tốt nhất là **logit / residual** (tốt nhất ở cả ba chỉ số, giống các bản trước). Trạng thái hiện tại của bước này là
**phân phối của mốc lag-1** (raw / interval). Mức lợi là log loss của lag-1 trừ log loss của logit / residual, bootstrap hai
chiều trên log loss từng chương trình: 0,0643 [0,0269; 0,1256], **được nhận**. Không gian logit tốt hơn vì phân vị gần 0 thì
sai số nhỏ và phân vị ở giữa thì sai số lớn (sai số tuyệt đối trung vị của lag-1 trên năm phát triển: 0,014 với phân vị ≤ 0,1; 0,074 với 0,1–0,3; 0,179 với 0,3–0,7; 0,034 với > 0,7; *Minh chứng:* [spec_verification.json](../../reports/spec_verification.json), `mục 6.5 (sai số lag-1 theo vùng phân vị)`); thang logit giãn hai đầu, nên một $\sigma$ chung trên thang logit hợp với cả hai
vùng (mục 5.6). Log loss phạt nặng nhất khi mô hình tự tin mà sai (mục 5.6), ví dụ báo "an toàn 95%" mà thực tế trượt, là loại
lỗi gây hại nhiều nhất cho thí sinh.

### 6.5 Độ bao phủ và đánh giá holdout

**Độ bao phủ khoảng 80%** của bộ dự báo đã phát hành (lag-1, không gian logit; năm 2019 không có vì CQR cần dự báo ngoài mẫu
của năm trước):

*Cách đọc.* "Bao phủ" là tỷ lệ chương trình có điểm chuẩn thật nằm trong khoảng 80% dự báo. Lý tưởng là 0,80. Thấp hơn nghĩa
là khoảng quá hẹp (mô hình quá tự tin), cao hơn là khoảng quá rộng. "Bao phủ thô" là trước khi sửa bằng CQR (mục 5.6), "sau
CQR" là sau khi sửa. "Phân vị cắt nhau" là trường hợp dự báo mức 10% lại lớn hơn mức 90%, vô lý; tỷ lệ này bằng 0.

| Năm | Tập | Bao phủ thô | Bao phủ sau CQR | Độ rộng TB | Tỷ lệ phân vị cắt nhau |
| --- | --- | --- | --- | --- | --- |
| 2020 | phát triển | 0,529 | 0,718 | 0,306 | 0,000 |
| 2021 | phát triển | 0,572 | 0,722 | 0,299 | 0,000 |
| 2022 | phát triển | 0,795 | 0,912 | 0,451 | 0,000 |
| 2023 | phát triển | 0,828 | 0,836 | 0,290 | 0,000 |
| 2024 | holdout | 0,859 | 0,821 | 0,231 | 0,000 |
| 2025 | holdout | 0,699 | 0,580 | 0,198 | 0,000 |

*Minh chứng:* [evaluation.json](../../reports/evaluation.json) (`development.interval_by_year`, `holdout.lightgbm.interval_by_year`, `crossing_rate` = 0).

Khoảng thô của lag-1 là $g^{-1}(g(\text{prog\_prior}) + c_{10})$ đến $g^{-1}(g(\text{prog\_prior}) + c_{90})$, với $c_{10}, c_{90}$
là phân vị của phần thay đổi trên các năm trước. Độ rộng trung vị trên thang logit ổn định giữa các năm (1,51 đến 2,30), nên
CQR không còn gặp tình huống năm hiệu chỉnh rộng gấp ba năm áp dụng như bản 5.4 (#25, D22); không khoảng nào bị lật hay có độ
rộng 0. Năm có cú sốc (2020: đề dễ; 2025: điểm gãy CT2018) vẫn thiếu bao phủ (mục 6.7): CQR lấy mức sai số của năm trước để
nới khoảng năm nay; năm nay sai nhiều bất thường thì mức nới đó không đủ. *Minh chứng:* [spec_verification.json](../../reports/spec_verification.json) (mục 6.5: `conformal_q`, `raw_width_median`, `inverted`, `zero_width`).

**Đánh giá holdout (6.954 chương trình-năm trong phạm vi mô hình).** Holdout đã được xem ở các bản 5.0–5.4. Quy tắc chung (D21,
D23) được thiết kế để các quyết định nhất quán với nhau, không dựa trên số holdout, nhưng D23 được viết sau khi đã thấy bản 5.4
kém lag-1 trên holdout, nên kết quả holdout dưới đây không còn là đánh giá độc lập hoàn toàn.

Dự báo điểm của bản phát hành chính là lag-1, nên RMSE và MAE trùng lag-1:

| Phần | n | RMSE | MAE |
| --- | --- | --- | --- |
| tổng | 6.954 | 0,1617 | 0,0972 |
| 2024 | 3.428 | 0,1416 | 0,0747 |
| 2025 | 3.526 | 0,1791 | 0,1192 |

*Minh chứng:* [evaluation.json](../../reports/evaluation.json) (`holdout`).

Bản 5.4 (LightGBM {`block_population_ratio`}, số lịch sử) trên cùng các dòng: RMSE 0,1930, MAE 0,1315; năm 2024 RMSE 0,1417,
MAE 0,0768; năm 2025 RMSE 0,2323, MAE 0,1846. *Minh chứng:* [backtest.parquet](../../models/releases/20261215-022843-057080/backtest.parquet) (cột `mu`, `cutoff_rank`, năm 2024–2025).

- *RMSE và MAE khác nhau thế nào.* RMSE bình phương sai số trước khi lấy trung bình nên nhạy với các dự báo sai lớn; MAE lấy
  trung bình trị tuyệt đối nên coi mọi sai số như nhau.
- **Phần đóng góp của đề tài nằm ở phân phối.** Xác suất trên holdout, `RANK_GRID`:

  | Phân phối | Brier | Log loss | ECE |
  | --- | --- | --- | --- |
  | **Bản phát hành (logit / residual)** | **0,0742** | **0,2612** | **0,0332** |
  | Phân phối của mốc lag-1 (raw / interval) | 0,0778 | 0,3482 | 0,0505 |
  | *Bản 5.4, LightGBM {`block_population_ratio`} (lịch sử)* | *0,0872* | *0,3137* | *0,0592* |

  Trên `LOG_RANK_GRID`: bản phát hành 0,0302 / 0,1091 / 0,0060, lag-1 raw / interval 0,0441 / 0,1759 / 0,0505. Bước 3 dự đoán
  đúng trên holdout: logit / residual tốt hơn phân phối lag-1 ở cả ba chỉ số. *Minh chứng:* [evaluation.json](../../reports/evaluation.json) (`holdout.probability`).
  Tách theo năm (bản phát hành, `RANK_GRID`):

  | Phần | n | Brier | Log loss | ECE | Bao phủ 80% |
  | --- | --- | --- | --- | --- | --- |
  | tổng | 6.954 | 0,0742 | 0,2612 | 0,0332 | 0,699 |
  | 2024 | 3.428 | 0,0611 | 0,2150 | 0,0280 | 0,821 |
  | 2025 | 3.526 | 0,0869 | 0,3061 | 0,0556 | 0,580 |

  Mọi chỉ số đều kém đi ở 2025 (điểm gãy CT2018). *Minh chứng:* [spec_verification.json](../../reports/spec_verification.json) (`mục 6.5 (xác suất holdout theo năm)`; dòng tổng trùng `holdout.probability` của [evaluation.json](../../reports/evaluation.json)).
- Độ bao phủ khoảng 80% trên holdout: 0,699 (khoảng logit của bản phát hành); 0,754 với khoảng raw của mốc lag-1.

**Bản phát hành là kết quả của chuỗi quyết định** (D21, D23; thay D18). Không có bước nào xem holdout. Bản 5.1 có cổng chất
lượng trên holdout và khi không đạt thì phát hành mốc lag-1; bản 5.2–5.3 bỏ cổng và luôn phát hành LightGBM (D18); bản 5.4 phát
hành kết quả của chuỗi quyết định nhưng dừng với lỗi nếu bước 1 không nhận gì. Từ bản 5.5, mốc lag-1 được phát hành như mọi mô
hình (`predictor` = `lag1` trong `metadata.json`, mô hình không đặc trưng lưu dưới dạng hằng số trong `model_files`). Mỗi dự
báo kèm **lịch sử dự báo ngoài mẫu** của chính chương trình đó (mục 7) để người dùng tự đánh giá.

**Bản phát hành `20261216-142111-63b5ea`:** mốc lag-1, phân phối logit / residual, kèm dự báo ngoài mẫu 2020–2025 (18.583
chương trình-năm) làm lịch sử dự báo. Các bản trước (`20261215-085609-fac391` của bản 5.5, `20261215-022843-057080` của bản
5.4, `20261215-002537-d2148d` của bản 5.3, `20261211-122640-21a7e2` của bản 5.2) vẫn còn trong `models/releases/`. *Minh chứng:* [backtest.parquet](../../models/releases/20261216-142111-63b5ea/backtest.parquet) (18.583 dòng); [metadata.json](../../models/releases/20261216-142111-63b5ea/metadata.json) (`predictor`, `model_files`, `holdout_summary`).

### 6.6 Đối chiếu với điểm chuẩn thật năm dự báo 2026

Dữ liệu thô có điểm chuẩn THPT năm 2026 của 1.177 chương trình trong phạm vi; 596 chương trình ghép được với dòng dự báo trong
phạm vi mô hình (4.299 dòng). Chưa có phổ điểm 2026, nên dự báo phân vị (`verify_spec_numbers.forecast_year_check`) được đổi ra điểm bằng phổ điểm 2025 và so
với mốc "lấy nguyên điểm chuẩn 2025".

| Dự báo | MAE (điểm) | Tỷ lệ sai ≤ 1 điểm | Độ lệch TB (điểm) |
| --- | --- | --- | --- |
| Bản phát hành (phân vị lag-1 → điểm qua phổ 2025) | 1,21 | 55,0% | 0,08 |
| Giữ nguyên điểm chuẩn 2025 | **1,19** | **59,7%** | 0,20 |

*Minh chứng:* [spec_verification.json](../../reports/spec_verification.json) (mục 6.6: `programs` 596, `actual_programs` 1.177, `forecast_rows` 4.299, `mae_model` 1,2076, `mae_lag1_raw` 1,1939).

*Cách đọc.* MAE là sai lệch trung bình tính bằng điểm; "tỷ lệ sai ≤ 1 điểm" là tỷ lệ chương trình dự báo lệch không quá 1
điểm; độ lệch trung bình âm nghĩa là dự báo thấp hơn điểm chuẩn thật.

Dự báo phân vị của bản phát hành chính là phân vị năm 2025 của chương trình. Đổi phân vị đó ra điểm bằng phổ 2025 cho lại gần
đúng điểm chuẩn 2025, nên hai dòng gần nhau (MAE 1,21 so với 1,19). Phần chênh nhỏ còn lại là sai số của phép quy đổi (trung
bình trên nhiều tổ hợp, lưới điểm rời rạc), không phải của mô hình. Điều này trả lời một nửa #1: bản 5.4 (MAE 2,27, số lịch sử)
kém mốc vì mô hình phân vị dịch dự báo sai, không phải vì phép quy đổi. Muốn biết dự báo phân vị có đúng hay không vẫn cần phổ
điểm 2026 (mục 9.2, #1).

### 6.7 Phân tích bổ sung (#4, #12, #13, #14, #16)

Mọi số trong mục này tính trên dự báo ngoài mẫu của bản phát hành bằng
[verify_spec_numbers.py](../../scripts-processing/verify_spec_numbers.py); CI 95% là bootstrap hai chiều như mục 6.1. *Minh
chứng:* [spec_verification.json](../../reports/spec_verification.json) (các khóa `mục 6.7`).

**Ngưỡng phân tầng (#16, D24).** Nhãn tầng là một lời hứa với từng thí sinh ("an toàn" nghĩa là khả năng trượt thấp), nên
ngưỡng được chọn theo **tỷ lệ đỗ thực tế** (nhãn thay thế) của các student_rank ảo có xác suất quanh ngưỡng, không theo một con số
tròn. Mục tiêu chốt trước khi tính: tầng An toàn có tỷ lệ đỗ ≥ 0,90, tầng Rủi ro cao có tỷ lệ đỗ ≤ 0,50. Trên năm phát triển,
chia xác suất thành các dãy rộng 0,05; ngưỡng An toàn là mức nhỏ nhất mà **mọi** dãy từ đó trở lên có cận dưới CI ≥ 0,90; ngưỡng
Rủi ro cao là mức lớn nhất (≤ 0,5) mà mọi dãy dưới nó có cận trên CI ≤ 0,50. Dãy trượt: $[t, t + 0{,}05)$ với $t$ bước 0,01, nên
ngưỡng không nhất thiết trùng mốc của bảng dưới (bảng chỉ liệt kê các dãy bắt đầu ở bội của 0,05; dãy 0,90–0,95 có cận dưới
0,895 nhưng mọi dãy từ 0,91 trở lên đạt).

| Dãy xác suất | Tỷ lệ đỗ | CI 95% |
| --- | --- | --- |
| 0,00–0,05 | 0,017 | [0,008; 0,026] |
| 0,05–0,10 | 0,067 | [0,028; 0,101] |
| 0,10–0,15 | 0,123 | [0,043; 0,221] |
| 0,15–0,20 | 0,175 | [0,053; 0,335] |
| 0,20–0,25 | 0,217 | [0,073; 0,413] |
| 0,25–0,30 | 0,263 | [0,092; 0,490] |
| 0,30–0,35 | 0,304 | [0,120; 0,540] |
| 0,35–0,40 | 0,348 | [0,156; 0,595] |
| 0,40–0,45 | 0,406 | [0,228; 0,648] |
| 0,45–0,50 | 0,488 | [0,300; 0,705] |
| 0,50–0,55 | 0,566 | [0,385; 0,763] |
| 0,55–0,60 | 0,639 | [0,483; 0,811] |
| 0,60–0,65 | 0,715 | [0,587; 0,857] |
| 0,65–0,70 | 0,762 | [0,652; 0,887] |
| 0,70–0,75 | 0,801 | [0,706; 0,911] |
| 0,75–0,80 | 0,842 | [0,757; 0,934] |
| 0,80–0,85 | 0,873 | [0,806; 0,949] |
| 0,85–0,90 | 0,905 | [0,851; 0,961] |
| 0,90–0,95 | 0,934 | [0,895; 0,972] |
| 0,95–1 | 0,982 | [0,970; 0,992] |

Kết quả: **An toàn ≥ 0,91, Cạnh tranh [0,31; 0,91), Rủi ro cao < 0,31** (`DECISION_TIERS`). Ngưỡng cũ 0,8 đặt An toàn cho
dãy 0,80–0,85, nơi tỷ lệ đỗ chỉ 0,873. Một cách tính khác (tỷ lệ đỗ trung bình của cả tầng ≥ 0,90) cho ngưỡng 0,64, vì các cặp
xác suất gần 1 kéo trung bình lên; cách này bị loại vì một thí sinh có xác suất 0,65 sẽ bị gọi là "an toàn" dù khả năng trượt
khoảng 35%. Kiểm chứng trên holdout (chỉ báo cáo): tầng An toàn có tỷ lệ đỗ 0,979 (2024) và 0,939 (2025); tầng Rủi ro cao
0,032 và 0,044; tầng Cạnh tranh 0,663 và 0,482.

**Lưới hậu kiểm xác suất (#14).** Phân rã Brier (Murphy): Brier = độ tin cậy − độ phân giải + độ bất định.

| Tập | Lưới | Brier | Độ tin cậy | Độ phân giải | Độ bất định |
| --- | --- | --- | --- | --- | --- |
| phát triển | `RANK_GRID` | 0,0789 | 0,0008 | 0,1699 | 0,2485 |
| phát triển | `LOG_RANK_GRID` | 0,0314 | 0,0003 | 0,0864 | 0,1178 |
| holdout | `RANK_GRID` | 0,0742 | 0,0021 | 0,1771 | 0,2500 |
| holdout | `LOG_RANK_GRID` | 0,0302 | 0,0001 | 0,0949 | 0,1254 |

Hai lưới chênh nhau gần gấp đôi ở Brier, nhưng phần độ tin cậy (độ lệch hiệu chỉnh) nhỏ ở cả hai; chênh lệch nằm ở độ bất định
và độ phân giải, tức ở thành phần thí sinh mà mỗi lưới đặt trọng số. Vậy hiệu chỉnh xác suất không phụ thuộc lưới. Quyết định
(D25): `RANK_GRID` (trọng số theo thí sinh) là chỉ số chính, dùng ở bước 3 và mọi bảng; `LOG_RANK_GRID` chỉ để phân tích độ nhạy
cho nhóm điểm cao. Chỉ số **vùng quyết định** (student_rank ảo tại $g^{-1}(\mu + k\sigma)$, $k = -2, -1{,}5, \dots, 2$, nơi xác suất
nằm giữa 0,02 và 0,98): Brier 0,1083, log loss 0,3536 trên năm phát triển; 0,1226 và 0,3949 trên holdout. Ở vùng này dự báo khó
nhất, nên chỉ số cao hơn hẳn hai lưới; đây là sai số mà thí sinh đang cân nhắc thật sự gặp phải.

**MAE và RMSE (#12).** Dự báo điểm của bản phát hành là lag-1, nên MAE và RMSE trùng lag-1 và không còn kết luận ngược nhau.
Trung vị của phân phối phân vị ($g^{-1}(g(\text{prog\_prior}) + c_{50})$) kém lag-1 về MAE trên holdout: 0,1002 so với 0,0972,
mức lợi −0,0030 [−0,0055; −0,0006]. Vì vậy dự báo điểm hiển thị là $\mu$ (= lag-1), không phải trung vị phân vị.

**Năm có cú sốc (#4, #13).** Tách 2020 và 2025 khỏi các năm thường (2021–2024):

| Nhóm năm | n | RMSE (= lag-1) | Bao phủ khoảng 80% |
| --- | --- | --- | --- |
| năm sốc (2020, 2025) | 6.074 | 0,1773 | 0,638 |
| năm thường (2021–2024) | 12.509 | 0,1610 | 0,825 |

Năm thường đạt mức bao phủ mục tiêu; thiếu bao phủ tập trung ở năm sốc. Không có đặc trưng nào được nhận (mục 6.2), nên mô hình
không có tín hiệu để biết trước một năm sốc; nới khoảng theo dấu hiệu đổi phổ điểm (side-problem-plan mục 9, đề xuất 2–3) cần
một đặc trưng phổ điểm vượt qua quy tắc chung, điều mà dữ liệu hiện tại không cho (mục 8.4).

### 6.8 Tính tất định của pipeline

Pipeline là nơi duy nhất ra quyết định và phát hành (D28), nên kết quả phải tái lập được: chạy lại `train` trên cùng Gold phải
cho cùng mô hình. Hai lần chạy `train` liền nhau của bản 5.6 cho hai bản phát hành `20261216-141619-ee9e1e` và
`20261216-142111-63b5ea`. `metadata.json` của hai bản chỉ khác ở `version` và `created_at`; `backtest.parquet` (18.583 dòng)
trùng nhau hoàn toàn. Lần chạy đầu đo RMSE năm phát triển trên 11.629 dòng (thiếu năm 2019), lần sau trên 14.000 dòng như
bước 2 (D29); các số khác của `evaluation.json` không đổi. *Minh chứng:* [metadata.json](../../models/releases/20261216-142111-63b5ea/metadata.json); [evaluation.json](../../reports/evaluation.json) (`development.model.n` 14.000).

## 7. BE và FE

BE (backend) là máy chủ trả lời các yêu cầu dự báo; FE (frontend) là giao diện web người dùng thao tác. Cả hai chỉ đọc bản
phát hành đã huấn luyện sẵn trong `models/releases/`, không tự huấn luyện. Luồng của một lần dự báo: người dùng gửi tổng điểm
tổ hợp (`total_score`, trong $[0, 30]$) hoặc phân vị (`rank`) → BE tra phân vị của thí sinh trên phổ điểm nếu cần → áp công
thức xác suất (mục 5.6) với $\mu$, $\sigma$ của chương trình → FE hiển thị xác suất, phân tầng và lịch sử.

- **BE** (`python -m admission_core serve`): nạp bản phát hành trong `models/current.json`, kiểm tra `manifest.json`, tra
  $\text{student\_rank}$ trên phổ điểm và áp công thức xác suất của mục 5.6 với $\mu$, $\sigma$, $[\text{lower}, \text{upper}]$
  của bản phát hành. Các endpoint `/api/v1`: `health`, `model`, `evaluation`, `schools`, `programs`, `cdf`, `trends`,
  `trends/keywords`, `predict`, `predict/batch`. BE không huấn luyện và không cần Spark.
- **FE** (Next.js, `frontend/`): giao diện thí sinh (xác suất, phân tầng, kịch bản), giáo viên, Trends (mô tả, ghi rõ không
  dùng trong mô hình) và MLOps (kết quả đánh giá, phạm vi dữ liệu theo `scope_reason`). Không có dữ liệu dự phòng: khi API chưa
  chạy, giao diện báo lỗi kết nối.
- Tên biến mục tiêu trong API và giao diện là `cutoff_rank`. Bản phát hành chứa `score_distribution.parquet`,
  `trends_yoy.parquet` (bản sao bảng Gold) và `cutoff_history.parquet` (lịch sử điểm chuẩn từng chương trình), cùng 5 tệp mô
  hình cho mỗi thành phần (một tệp mỗi seed).
- **Luôn hiển thị lịch sử và điểm dự đoán.** Kết quả `predict` có `cutoff_history` (điểm chuẩn thô, `cutoff_rank`, tổ hợp
  của mọi năm trước năm dự báo) và `cutoff_score_forecast`: trung vị và khoảng 80% của phân vị dự báo được đổi ra điểm trên
  phổ điểm `cdf_year` (mức điểm thấp nhất có $\text{rank} \le$ phân vị dự báo; `from_proxy_cdf` khi phổ điểm là của năm
  trước). Giao diện thí sinh và MLOps hiển thị bảng lịch sử kèm dòng dự báo. Dự báo của mô hình không bị thay bằng giá trị gán;
  chương trình ngoài phạm vi mô hình không có dự báo.
- **Luôn hiển thị lịch sử dự báo** (bản 5.2, D18). Kết quả `predict` có `prediction_history`: với mỗi năm trước năm được hỏi có
  dự báo ngoài mẫu (2020–2025), dự báo của mô hình chỉ học từ các năm trước năm đó (trung vị phân vị, khoảng 80%, quy ra điểm
  trên phổ điểm cùng năm của tổ hợp được hỏi), đặt cạnh điểm chuẩn thật và cờ `inside_interval`. Bản phát hành lưu các dự báo
  này trong `backtest.parquet` (cột `holdout` phân biệt năm holdout với năm phát triển; năm phát triển đã được dùng để chọn đặc
  trưng và siêu tham số nên không phải kiểm chứng sạch). Giao diện thêm cột "Mô hình đã dự báo" vào bảng lịch sử và đếm số năm
  điểm chuẩn thật rơi vào khoảng 80%.
- **Phân tầng** (bản 5.5, D24): An toàn khi xác suất ≥ 0,91, Cạnh tranh trong [0,31; 0,91), Rủi ro cao dưới 0,31
  (`DECISION_TIERS`; căn cứ ở mục 6.7). `GET /api/v1/evaluation` có thêm khóa `predictor` (`lag1` hoặc `lightgbm`) để giao diện
  MLOps ghi đúng tên bộ dự báo đang phục vụ.

## 8. Hạn chế của đề tài

Mục này tổng hợp các khiếm khuyết đã biết của dữ liệu, phạm vi, phương pháp, đánh giá và hệ thống. Mỗi ý dẫn về mục chứa số
liệu gốc và về điểm nghi vấn tương ứng ở mục 9.2 (ký hiệu #). Đề xuất xử lý (nếu có) nằm ở [side-problem-plan.md](side-problem-plan.md).

### 8.1 Dữ liệu

- **Thiếu các biến quyết định điểm chuẩn.** Không có chỉ tiêu, số hồ sơ đăng ký, dữ liệu lọc ảo hay điểm ưu tiên khu vực, đối
  tượng. Mô hình chỉ thấy điểm chuẩn các năm trước và phổ điểm; mọi biến động do cung, cầu của từng chương trình dồn vào
  $\sigma$.
- **Điểm gãy cấu trúc năm 2025.** Năm đầu của chương trình 2018 làm số thí sinh theo tổ hợp thay đổi đột ngột (tỷ lệ 2025/2024:
  A02 0,017; D07 0,077; mục 5.1; [feature_analysis.json](../../reports/feature_analysis.json), `population_2025_over_2024`). Phổ điểm CT2006 và CT2018 được gộp làm một, nên phân vị 2025 không tương đương các năm trước.
  2025 vừa là năm cuối có nhãn (năm học gần nhất của mô hình phát hành) vừa là năm holdout (#4, #5).
- **Năm dự báo chưa có phổ điểm.** Phân vị thí sinh và việc quy dự báo ra điểm năm 2026 dùng phổ điểm 2025, với giả định độ khó
  đề và quần thể thí sinh không đổi (`rank_from_proxy_cdf`, `from_proxy_cdf`; mục 5.1, 6.6, #1).
- **Nhãn của chương trình nhiều dòng điểm chuẩn** là trung bình trên các dòng (2.385 chương trình-năm có 2–31 dòng; [spec_verification.json](../../reports/spec_verification.json), mục 4.2: `programs_multi_cutoff_rows`, `programs_multi_cutoff_rows_max`), không phản
  ánh riêng từng tổ hợp (#9, #10).
- **Dòng có môn nhân hệ số bị loại** (1.769 dòng THPT đại học; 608 dòng sau các lý do loại trước): không xác định được thang
  điểm, nên các chương trình này không có nhãn và không được dự báo (mục 5.2, D2). *Minh chứng:* [feature_analysis.json](../../reports/feature_analysis.json) (`weighted_subject_test`).
- **Phân giải ngành không đầy đủ.** 11.252 chương trình-năm có nhãn không xác định được ngành; 426/562 mã mơ hồ chỉ khác nhóm
  ngành. Đặc trưng ngành, nhóm ngành để khuyết ở các dòng này (mục 5.3, #8). *Minh chứng:* [spec_verification.json](../../reports/spec_verification.json) (`in_scope_ambiguous_codes`, `ambiguous_codes_all_candidates_same_name`).
- **Google Trends kém chất lượng và không có đóng góp.** Truy vấn được gửi 5 truy vấn một yêu cầu nên được chuẩn hóa chung:
  80,0% chuỗi có đỉnh dưới 100 và mất độ phân giải. Không đặc trưng Trends nào hơn lag-1 khi dùng một mình (mục 3, 5.4; #6, #7). *Minh chứng:* [feature_analysis.json](../../reports/feature_analysis.json) (`trends_batches`). Dữ liệu vẫn được
  giữ để mô tả (D16).
- **Fetcher chưa đáng tin cậy.** Vùng mặc định `VI` thay vì `VN`; `get_trends.py` đọc Parquet bằng bộ đọc CSV; `get_topics.py`
  đọc thư mục `data-cleaned/` không còn tồn tại (mục 3; #19, #20). Dữ liệu hiện có được giả định đúng; chưa thể thu thập lại
  bằng chính các script này.

### 8.2 Phạm vi bài toán

- **Gần một phần ba chương trình không được dự báo.** Chỉ dự báo chương trình có nhãn năm trước và ít nhất 2 năm nhãn (D13).
  Ở năm holdout, 29–32% chương trình-năm có nhãn nằm ngoài phạm vi (2024: 1.426/4.854; 2025: 1.642/5.168); năm 2026 có 869
  dòng thiếu lịch sử. Chương trình mới hoàn toàn không có dự báo; phương án cho nhóm này chưa có (mục 5.0; #11, #18).
- **Danh sách chương trình năm dự báo chép từ năm 2025**, nên chương trình mở mới năm 2026 không có mặt: 1.177 chương trình
  2026 có điểm chuẩn thật trong phạm vi, chỉ 596 ghép được với dòng dự báo (mục 6.6, #18). *Minh chứng:* [spec_verification.json](../../reports/spec_verification.json) (mục 6.6).
- **Thuộc tính chương trình lấy từ năm trước** (D12). Nếu năm nay chương trình đổi tổ hợp, đổi ngành, đặc trưng phổ điểm và mặt
  bằng ngành vẫn tính theo năm trước.
- **Chỉ một phương thức xét tuyển** (điểm thi THPT), tám tổ hợp có đủ dữ liệu, trường đại học (mục 5.0).

### 8.3 Phương pháp và mô hình

- **Mô hình không hơn được quán tính** (#21). Không đặc trưng nào của bể hơn lag-1 ổn định qua các năm phát triển (mục 5.5,
  6.2), nên dự báo điểm của bản phát hành chính là lag-1; đóng góp của đề tài chỉ nằm ở phân phối (mục 6.4, 6.5). Bản 5.4 (số
  lịch sử) dùng `block_population_ratio`: hơn lag-1 trên năm phát triển nhưng kém rõ trên holdout (RMSE 0,1930 so với 0,1617).
  *Minh chứng:* [evaluation.json](../../reports/evaluation.json) (`feature_selection`, `holdout`).
- **Cây quyết định không ngoại suy được đặc trưng mức năm.** Độ khó đề và số thí sinh gần như hằng trong một năm; năm mới có mức
  chưa gặp thì rơi vào lá ngoài cùng. `score_prior_delta` tương quan với phần dư mạnh nhất bể (0,319) nhưng dùng vào mô hình
  lại không hơn lag-1; `block_population_ratio` đổi dấu mức lợi giữa các năm và ở bản 5.4 sai nặng ở năm 2025, khi số thí sinh
  nhiều tổ hợp đổi rất mạnh (mục 5.1; #21, #24).
- **Ít năm huấn luyện.** Năm huấn luyện đầu tiên là 2018; năm phát triển 2019 chỉ học từ 1.422 chương trình-năm của 2018 *(minh chứng: [modeler_audit.json](../../reports/modeler_audit.json), `model_scope_by_year`)*.
  Toàn bộ quy trình dựa trên 5 năm phát triển và 2 năm holdout (mục 5.0, 6.1).
- **Chỉ có 4–5 năm để lấy mẫu năm** (#24, D23). Bootstrap hai chiều lấy mẫu lại cả năm, nhưng bước 1, 2 chỉ có 5 năm
  (2019–2023) và bước 3 chỉ có 4 năm (2020–2023, vì CQR cần dự báo ngoài mẫu của năm trước). Bootstrap trên ít cụm thường cho CI hẹp hơn thực tế, nên CI
  theo năm là cận dưới của độ bất định thật, không phải số chính xác.
- **Chọn ứng viên tốt nhất rồi mới kiểm định.** Mỗi vòng của bước 1 thử 40–41 ứng viên, lấy ứng viên tốt nhất rồi mới xét
  khoảng tin cậy của nó; bước 2 làm tương tự với 27 cấu hình. Khoảng tin cậy của ứng viên được chọn vì vậy lạc quan (thiên lệch
  do chọn), và quy tắc chung không hiệu chỉnh cho nhiều phép so. Holdout là phép kiểm tra độc lập duy nhất (mục 6.5).
- **Bể đặc trưng nghèo tín hiệu.** 40/41 ứng viên vòng 1 có mức lợi điểm âm, 4 kém lag-1 chắc chắn, không ứng viên nào hơn
  *(minh chứng: [evaluation.json](../../reports/evaluation.json), `feature_selection.steps[1].candidates`)*; bước chọn đặc
  trưng không nhận đặc trưng nào (mục 5.5, 6.2).
- **Quyết định sát ranh giới vẫn có thể đổi khi dữ liệu đổi rất ít** (#2). Trung bình 5 seed và hai bộ seed kiểm tra giảm
  nhưng không triệt tiêu dao động. Ở bản 5.4, `block_population_ratio` được nhận với CI theo trường [0,0012; 0,0079]; thêm
  lấy mẫu năm (D23) thì CI thành [−0,0168; 0,0254] và quyết định đổi.
- **Bước 2 không có tác dụng khi không có đặc trưng** (mức lợi 0, mục 6.3). `model.params` vốn được chọn tay chỉ dùng lại khi
  một bản sau nhận được đặc trưng.
- **$\sigma$ chung cho mọi chương trình trong năm** (phương án `residual` trong không gian logit, mục 6.4): độ bất định không
  riêng theo mức biến động lịch sử của từng chương trình. Khi không có đặc trưng, phương án `interval` cũng cho $\sigma$ chung
  (#27), nên bước 3 chưa thật sự so một $\sigma$ riêng từng chương trình.

### 8.4 Đánh giá và kiểm định

- **Holdout không còn độc lập hoàn toàn.** Holdout 2024–2025 đã được xem ở các bản 5.0–5.4; thay đổi của các bản 5.2–5.5
  (kể cả D23) được quyết định sau khi đã thấy holdout của bản trước (mục 6.5).
- **Dự báo điểm chỉ bằng lag-1.** Holdout RMSE 0,1617, MAE 0,0972, trùng lag-1 (bản 5.4, LightGBM: 0,1930 và 0,1315, số lịch
  sử) *(minh chứng: [evaluation.json](../../reports/evaluation.json), `holdout`)*. Đề tài không đưa ra được dự báo điểm tốt hơn quán tính.
- **Năm 2026 chưa kiểm được trên thang phân vị.** Đổi ra điểm bằng phổ 2025, bản phát hành có MAE 1,21 điểm so với 1,19 của mốc
  giữ nguyên điểm chuẩn 2025 (bản 5.4: 2,27, số lịch sử); phần chênh là sai số quy đổi. Muốn kiểm dự báo phân vị cần phổ điểm
  2026 (mục 6.6, #1) *(minh chứng: [spec_verification.json](../../reports/spec_verification.json), mục 6.6)*.
- **Xác suất chỉ được hậu kiểm bằng nhãn thay thế.** Không có dữ liệu đỗ, trượt thật của thí sinh. Brier phụ thuộc lưới hậu
  kiểm (holdout 0,0742 trên `RANK_GRID` so với 0,0302 trên `LOG_RANK_GRID`), nhưng phần độ tin cậy nhỏ ở cả hai (0,0021 và
  0,0001; mục 6.7, D25, #14) *(minh chứng: [evaluation.json](../../reports/evaluation.json), `holdout.probability`; [spec_verification.json](../../reports/spec_verification.json), mục 6.7)*.
- **Khoảng 80% thiếu bao phủ ở năm có cú sốc** (2020: 0,718; 2025: 0,580; gộp hai năm 0,638 so với 0,825 ở năm thường) và trên
  holdout nói chung (0,699) *(minh chứng: [evaluation.json](../../reports/evaluation.json), `holdout.lightgbm.interval_by_year`; [spec_verification.json](../../reports/spec_verification.json), mục 6.7)*: giả định sai số hai năm liền kề hoán đổi được
  không đúng ở các năm này (mục 6.5, 6.7, #4, #13).
- **CQR chỉ hiệu chỉnh bằng một năm trước** (#25 đã xử lý bằng D22). CQR chuẩn hóa không còn cho khoảng lật, nhưng khi năm
  trước dễ đoán hơn năm nay thì CQR thu hẹp khoảng đúng lúc cần nới: năm 2025, $Q = -0{,}106$ (học từ 2024) làm bao phủ giảm
  từ 0,699 (thô) xuống 0,580 *(minh chứng: [spec_verification.json](../../reports/spec_verification.json), mục 6.5, `coverage`)*.

### 8.5 Phát hành và hiển thị

- **Holdout không chặn phát hành** (D21). Mọi quyết định, kể cả phát hành gì, chỉ dựa trên năm phát triển; bản 5.4 là trường
  hợp bản phát hành kém lag-1 trên holdout. Người dùng tự đánh giá qua lịch sử dự báo; trong lịch sử này, các năm 2020–2023 là
  năm phát triển, đã dùng để ra quyết định, nên trông tốt hơn thực tế (mục 7).
- **Ngưỡng phân tầng 0,91 / 0,31 dựa trên nhãn thay thế** (D24, #16): tỷ lệ đỗ tính trên student_rank ảo, không phải thí sinh
  thật; mỗi dãy xác suất 0,05 chỉ có vài chục cụm trường × năm nên CI rộng (mục 6.7).
- **Chương trình nhiều tổ hợp** có một dự báo phân vị chung (nhãn là trung bình trên các cặp dòng, tổ hợp; #9); theo định nghĩa
  lấy xác suất lớn nhất trên các tổ hợp, nhưng BE, FE hiện chỉ tính cho một tổ hợp thí sinh chọn (#28). Điểm quy đổi tính trên phổ điểm của tổ hợp thí sinh hỏi, nên có thể lệch điểm chuẩn công bố của
  tổ hợp đó (mục 5.6, 7).

### 8.6 Ngoài phạm vi

Dự báo trước khi có phổ điểm, CDF tiên nghiệm từ đề thi thử, xấp xỉ chuẩn theo định lý giới hạn trung tâm cho
tổ hợp thiếu dữ liệu (các môn trong tổ hợp tương quan với nhau), phương sai thay đổi theo tháng, các phương thức xét tuyển
khác, và các chương trình có môn nhân hệ số.

## 9. Quyết định đã thực hiện và điểm nghi vấn

### 9.1 Quyết định đã thực hiện (chờ rà soát)

Các quyết định dưới đây được thực hiện trong đợt tái cấu trúc, mỗi quyết định kèm căn cứ dữ liệu. Ký hiệu D1, D2… là mã
quyết định, được dẫn lại ở các mục khác (ví dụ "D19" ở mục 5.2). Ký hiệu #1, #2… là mã điểm nghi vấn ở mục 9.2.

| # | Quyết định | Căn cứ | Vị trí |
| --- | --- | --- | --- |
| D1 | Cleaner chỉ sửa và đánh dấu tính hợp lệ; Modeler áp phạm vi | Ranh giới module (mục 2) | `cleaner/`, `modeler/labels.py` |
| D2 | Loại dòng điểm chuẩn có môn hệ số khỏi phạm vi | Thang điểm của dòng hệ số không xác định được (mục 4.2); lag-1 RMSE 0,263 trên nhóm có dòng hệ số so với 0,170 (mục 5.2). Kiểm nghiệm bản 5.2: RMSE(loại) − RMSE(giữ) = −0,00011 [−0,00165; 0,00134] (bootstrap trường × năm), **không có ý nghĩa thống kê** *Minh chứng:* [feature_analysis.json](../../reports/feature_analysis.json). | `modeler.exclude_weighted_subject: true` |
| D3 | Mỗi mô hình là trung bình 5 seed (`SeedEnsemble`) | Kết luận kiểm nghiệm đổi khi dữ liệu đổi 5 dòng; độ lệch chuẩn giữa các seed cùng cỡ tác dụng đặc trưng (mục 5.5) *Minh chứng:* [feature_analysis.json](../../reports/feature_analysis.json). | `model.seeds` |
| D4 | Thứ tự dòng huấn luyện theo `(school_id, score_code, score_year)` | Cùng dữ liệu, thứ tự khác cho RMSE nền 0,22653 thay vì 0,22593 (lần chạy trước khi loại dòng hệ số) *(số lịch sử, không còn trong `reports/`)* | `modeler/run.py: load_gold` |
| D5 | Làm tròn mức điểm truy vấn 9 chữ số trước khi tra phổ điểm | Trung bình 24.050000000000004 tra sai mốc 24,05 (5 chương trình-năm) *(số lịch sử, không còn trong `reports/`)* | `rank_lookup`, `RankLookup.rank` |
| D6 | Chọn đặc trưng theo từng đặc trưng, ứng viên lấy từ kết luận kiểm nghiệm (thay bởi D20 ở bản 5.3) | Mục 5.5, 6.2 *(bản 5.2, lịch sử)* | — |
| D7 | Không dùng Google Trends trong mô hình; giữ trong Cleaner và giao diện | 0/4 đặc trưng có ích (mục 5.4) *Minh chứng:* [feature_analysis.json](../../reports/feature_analysis.json). | — |
| D10 | Giữ tập đặc trưng chọn với tham số mặc định, dù chọn lại với tham số đã tinh chỉnh cho tập khác (bản 5.4: bước 2 không nhận lưới, nên không còn chọn lại) (bản 5.0: RMSE phát triển 0,1864 so với 0,1867; bản 5.1: {`prog_prior`, `score_prior`, `school_min_lag1`} 0,1654 so với {`prog_prior`} 0,1794, cùng tham số tinh chỉnh 7 / 80 / 200, kiểm lại: [spec_verification.json](../../reports/spec_verification.json) `lịch sử 5.1 (mục tiêu trực tiếp, dựng lại)` `d10`; bản 5.2: thêm `school_major_city`; bản 5.3: chọn lại cho cùng tập) | Holdout đã được dùng một lần để đánh giá tập này; đổi tập rồi đánh giá lại trên chính holdout đó làm mất tính độc lập. Quy trình lặp (chọn, tinh chỉnh, chọn lại đến khi ổn định) phải được chốt trước lần đánh giá holdout kế tiếp *Minh chứng:* [evaluation.json](../../reports/evaluation.json) (`tuning`). *(số bản 5.0–5.3 là lịch sử)* | mục 6.3 |
| D9 | Làm tròn mọi cột số thực của Gold đến 10 chữ số thập phân | Spark và pandas cộng theo thứ tự khác nhau, lệch ~1e-15 ở 5.302 dòng `prog_prior`; lệch này đổi ngưỡng chia của LightGBM và làm vòng chọn cuối (gần hòa) cho kết quả khác. Sau khi làm tròn, Gold của hai bản trùng nhau từng bit *(số lịch sử, không còn trong `reports/`)*. Bản pandas đã xóa ở bản 5.6 (D28); làm tròn vẫn giữ để kết quả không phụ thuộc thứ tự cộng của Spark | `GOLD_DECIMALS` |
| D8 | Huấn luyện 5 seed **tuần tự** | Đã thử chạy song song (5 luồng × `n_jobs` 4): kết quả không đổi nhưng chậm gấp khoảng 3 lần (`feature-analysis` 2.688 s so với 876 s) do CPU quá tải *(số lịch sử, không còn trong `reports/`)* | `SeedEnsemble.fit` |
| D11 | Không dùng dữ liệu đề án năm dự báo; bỏ `is_new_program`, `num_blocks`, `num_blocks_listed`, `weighted_subject`, `block_science_share` | Đề án năm nay không có tại thời điểm dự báo (mục 1) | `FEATURE_SOURCES` |
| D12 | Thuộc tính chương trình (tên, tỉnh, ngành, nhóm ngành, tổ hợp) lấy từ bản ghi năm $\text{year}-1$ | Huấn luyện nhận đúng thông tin như lúc dự báo thật (mục 5.2) | `LATEST_ATTRIBUTES` |
| D13 | Chỉ dự báo chương trình có nhãn năm $\text{year}-1$ và ít nhất 2 năm nhãn; không gán (`cold_start`) cho nhóm còn lại | Quyết định của chủ dự án; phương án cho chương trình mới sẽ đề xuất sau (mục 5.0) | `scope.min_history_years`, `model_scope` |
| D14 | Luôn hiển thị lịch sử điểm chuẩn và điểm chuẩn dự đoán quy ra điểm; không thay dự báo bằng giá trị gán | Quyết định của chủ dự án (mục 7) | `cutoff_history.parquet`, `cutoff_score_forecast` |
| D15 | Sửa schema Cleaner: `max_interest` kiểu số thực, thêm `request_terms` | Schema cũ đọc toàn cột thành null, dẫn tới nhận định sai "mọi chuỗi có đỉnh 100" (mục 4.4, 5.4) *(số lịch sử, không còn trong `reports/`)* | `cleaner/trends.py` |
| D16 | Giữ dữ liệu Google Trends dù không có đóng góp | Quyết định của chủ dự án; giữ để mô tả và kiểm nghiệm lại sau khi thu thập lại (mục 5.4) | — |
| D17 | Bản phát hành 5.1 là mốc lag-1 (thay bởi D18 ở bản 5.2) | Cổng chất lượng không đạt: holdout RMSE lag-1 − LightGBM 0,0014, CI [−0,0009; 0,0037] *(số lịch sử; minh chứng: `holdout_summary.rmse_gain_bootstrap` trong [metadata.json](../../models/releases/20261211-064643-9ce61f/metadata.json) của bản phát hành 5.1)* | — |
| D18 | Bỏ cổng chất lượng: LightGBM luôn được phát hành; mỗi dự báo kèm lịch sử dự báo ngoài mẫu (`prediction_history`) (phần "luôn phát hành" thay bởi D21 ở bản 5.4; lịch sử dự báo giữ nguyên) | Quyết định của chủ dự án (#22): cổng chỉ xét dự báo điểm, và mốc lag-1 có xác suất kém hơn hẳn (holdout bản 5.2: log loss 0,4058 so với 0,2512, số lịch sử). Người dùng tự đánh giá qua lịch sử dự báo (mục 6.5, 7) *Minh chứng:* [evaluation.json](../../reports/evaluation.json). | `modeler/run.py`, `backtest.parquet`, `Predictor.prediction_history` |
| D19 | Mọi mô hình học phần thay đổi so với lag-1, $g(\text{cutoff\_rank}) - g(\text{prog\_prior})$, trong không gian $g$ của nó | Chủ dự án chấp nhận phương án của #21. Kiểm lại ở bản 5.6 (38 đặc trưng, cùng cửa sổ và 5 seed, 14.000 dòng năm phát triển): phần dư 0,1679, trực tiếp 0,1814, lag-1 0,1693; trực tiếp trừ phần dư 0,0135 [0,0017; 0,0274] (mục 6.1) *(minh chứng: [target-parametrization.ipynb](../../scripts-processing/notebooks/target-parametrization.ipynb))*; holdout bản 5.2: 0,1534 so với lag-1 0,1617 (số lịch sử; mục 5.5, 6.5) *Minh chứng:* [evaluation.json](../../reports/evaluation.json). | `lag1_offset`, `predict_model`; `target-parametrization.ipynb` |
| D20 | (Bản 5.3; thay một phần bởi D21: xuất phát từ lag-1, bỏ bốn nhãn và các phép đo *thêm một*, *bỏ một*, *bỏ một theo nhóm*, khóa đổi thành `model.check_seeds`; số trong ô này là lịch sử) Chọn tiến dần bắt đầu từ **mô hình rỗng** (lag-1 cộng mức thay đổi trung bình, `ConstantChange`), ứng viên là **cả 38 đặc trưng**; ứng viên được nhận phải có cận dưới CI 95% > 0 với bộ seed chính và với hai bộ seed kiểm tra (`model.selection_check_seeds`); kết luận của mục 5.5 chỉ để mô tả; *thêm một* đo so với mô hình rỗng; thêm *bỏ một theo nhóm* | #23: nền {`prog_prior`} cũ (0,1834) kém mô hình rỗng (0,1751), và bộ lọc theo kết luận đã loại `block_population_ratio`, đặc trưng giúp nhiều nhất khi so với mô hình rỗng (0,0104 [0,0064; 0,0142]). Tập chọn được {`block_population_ratio`} hơn lag-1 trên năm phát triển (0,0046 [0,0012; 0,0079]) nhưng kém trên holdout (−0,0269 [−0,0307; −0,0225]); vẫn phát hành theo D18 (#24) *Minh chứng (lịch sử):* holdout kiểm lại được từ bản phát hành `20261215-002537-d2148d` (`metadata.json`, `holdout_summary`). | `forward_feature_selection`, `ConstantChange`, `CANDIDATE_FEATURES`, `model.selection_check_seeds`; side-problem-plan mục 8 |
| D21 | **Một quy tắc quyết định cho cả hệ thống.** Xuất phát từ mốc lag-1; ba bước (đặc trưng, siêu tham số, phân phối) đều so ứng viên với trạng thái hiện tại trên năm phát triển và nhận chỉ khi cận dưới CI 95% (bootstrap theo trường) của mức lợi > 0, bước có huấn luyện lại phải đạt thêm với hai bộ seed kiểm tra; không nhận thì giữ trạng thái hiện tại. Bước 1 thêm 3 khối đặc trưng tương quan (\|Spearman\| > 0,9) làm ứng viên. Bản phát hành là kết quả của chuỗi quyết định. Phần mô tả đặc trưng chỉ còn tương quan và mức lợi vòng 1, bỏ bốn nhãn | Chủ dự án yêu cầu các quyết định phải nhất quán, có vai trò rõ: đến bản 5.3, mô tả đặc trưng dùng hai mốc (mô hình rỗng, mô hình đủ) khác mốc chọn đặc trưng; mô hình rỗng kém lag-1 (0,1751 so với 0,1693); lưới siêu tham số được dùng dù CI chứa 0; phân phối chọn không qua kiểm định; phát hành không có điều kiện (D18). Kết quả: bước 1 nhận `block_population_ratio` (0,0046 [0,0012; 0,0079]); bước 2 không nhận (0,0006 [−0,0005; 0,0015]); bước 3 nhận logit/residual (log loss 0,0672 [0,0476; 0,0868]; kiểm lại: [spec_verification.json](../../reports/spec_verification.json) `lịch sử 5.4 (D22 và bước 3, dựng lại)`) (số bản 5.4, lịch sử; bản 5.5 đổi CI thành bootstrap hai chiều và mốc lag-1 thành mô hình không đặc trưng, D23) *Minh chứng:* [evaluation.json](../../reports/evaluation.json) (`decisions`, `feature_selection`, `tuning`, `distribution`). | `accept`, `cluster_bootstrap`, `forward_feature_selection`, `tune`, `correlated_groups`, `NoChange`, `row_log_loss`; `model.check_seeds`, `model.group_threshold` |
| D22 | **CQR chuẩn hóa theo độ rộng** (sửa nguyên nhân gốc của #25). Điểm phù hợp $\max(q_{10} - y,\ y - q_{90})$ chia cho độ rộng $q_{90} - q_{10}$; khoảng là $[q_{10} - Q w,\ q_{90} + Q w]$; khoảng không bao giờ bị lật vì $Q \ge -0{,}5$. Không đi qua quy tắc D21 vì đây là sửa lỗi của phương án `interval`, không phải ứng viên mới | Độ rộng trung vị của khoảng thô trên thang logit đổi mạnh giữa hai năm liền kề (2021: 3,95; 2022: 1,39), nên một lượng nới cố định học từ năm 2021 ($Q = -0{,}968$) lớn hơn nửa độ rộng năm 2022 và làm 99,97% khoảng 2022 bị lật (số lịch sử). Sau khi chuẩn hóa (bản 5.4, số lịch sử), năm 2022: $Q = -0{,}245$, bao phủ 0,202 (trước: 0); holdout 0,639 (trước: 0,629); bản 5.5 (lag-1): không khoảng nào bị lật, $Q$ từ −0,106 đến 0,360. Bước 3 vẫn chọn logit / residual với cùng mức lợi (σ `residual` không dùng khoảng) Hai phương án `interval` đổi log loss trên năm phát triển (raw 0,4228 → 0,3920; logit 0,6550 → 0,4304), vẫn kém `residual`. *(Minh chứng: bao phủ 2022 0,202 và 0, 99,97% khoảng 2022 có độ rộng 0 trước D22: [spec_verification.json](../../reports/spec_verification.json), `lịch sử (bản phát hành cũ)` (bản 5.4 và 5.4 trước D22); holdout 0,639 và 0,629: `metadata.json` của `20261215-022843-057080` và `20261215-015130-16cf23`; $Q$ bản 5.5: mục 6.5 của spec_verification.json. $Q$, độ rộng và bao phủ thô của bản 5.4, log loss hai phương án `interval` trước và sau D22: `lịch sử 5.4 (D22 và bước 3, dựng lại)` (dự báo ngoài mẫu dựng lại bằng mã hiện tại với đặc trưng và tham số trong `metadata.json` của bản 5.4; khoảng dựng lại trùng `backtest.parquet` của cả hai bản phát hành 5.4, lệch tối đa 2e-16).)* | `cqr_scores`, `conformal_bounds`, `calibrate`, `run._fit_distribution` |
| D23 | **Bootstrap hai chiều theo trường × năm; mốc lag-1 là mô hình không đặc trưng.** (a) CI 95% của mọi bước lấy mẫu lại độc lập trường và năm (trọng số là tích số lần trường và số lần năm được rút). (b) Mô hình không đặc trưng: dự báo điểm là lag-1 (`NoChange`), mô hình phân vị là hằng số bằng phân vị thực nghiệm của phần thay đổi trên năm huấn luyện; "phân phối của mốc lag-1" ở bước 3 là raw / interval của mô hình này. (c) Khi bước 1 không nhận đặc trưng, bản phát hành là mốc lag-1 (`predictor` = `lag1`, mô hình lưu dạng hằng số) | #24: mức lợi của `block_population_ratio` đổi dấu giữa các năm (2020 +0,0336, 2022 −0,0317, bản 5.4) mà CI theo trường [0,0012; 0,0079] không phản ánh; năm dự báo là một năm mới nên đơn vị lấy mẫu phải gồm năm. Với CI hai chiều: [−0,0168; 0,0254], không nhận; 0/41 ứng viên vòng 1 hơn lag-1. Mốc lag-1 cũ của bước 3 (khoảng conformal đối xứng, `_baseline_frame`) không cùng họ với các phương án được so; mô hình không đặc trưng cho mốc cùng họ. Bước 3: logit/residual hơn phân phối lag-1, 0,0643 [0,0269; 0,1256], nhận. Không có bước nào xem holdout *Minh chứng:* [evaluation.json](../../reports/evaluation.json) (`feature_selection`, `distribution`, `predictor`). | `cluster_bootstrap`, `NoChange`, `fit_model`, `run.train`, `release.model_files` |
| D24 | **Ngưỡng phân tầng theo tỷ lệ đỗ từng dãy:** An toàn ≥ 0,91, Rủi ro cao < 0,31 (thay 0,8 / 0,5). Mục tiêu chốt trước: dãy An toàn có cận dưới CI tỷ lệ đỗ ≥ 0,90, dãy Rủi ro cao có cận trên ≤ 0,50 (hai mức 0,90 / 0,50 là lựa chọn thiết kế, không có nguồn); dãy rộng 0,05, CI hai chiều, năm phát triển | #16. Dãy 0,80–0,85 có tỷ lệ đỗ 0,873 [0,806; 0,949], không đạt; dãy 0,90–0,95 0,934 [0,895; 0,972]. Cách tính theo trung bình cả tầng cho 0,64 nhưng hứa sai với thí sinh ở biên tầng, bị loại. Holdout (chỉ báo cáo): tầng An toàn 0,979 / 0,939 *Minh chứng:* [spec_verification.json](../../reports/spec_verification.json) (mục 6.7). | `DECISION_TIERS`, `verify_spec_numbers.tier_thresholds` |
| D25 | `RANK_GRID` là lưới hậu kiểm chính; `LOG_RANK_GRID` chỉ để phân tích độ nhạy | #14. Phân rã Brier: phần độ tin cậy nhỏ ở cả hai lưới (năm phát triển 0,0008 và 0,0003); chênh lệch Brier giữa hai lưới nằm ở độ bất định và độ phân giải, tức ở trọng số thí sinh, không ở hiệu chỉnh. `RANK_GRID` đặt trọng số đều theo thí sinh, đúng với người dùng *Minh chứng:* [spec_verification.json](../../reports/spec_verification.json) (mục 6.7). | `RANK_GRID`, `verify_spec_numbers.brier_decomposition` |
| D26 | **Quy tắc một sai số chuẩn để chọn trong lưới siêu tham số.** Bộ đơn giản nhất có RMSE không kém bộ tốt nhất quá một sai số chuẩn của hiệu (bootstrap ghép cặp theo trường × năm, 500 lần); tie-break theo (số lá, số cây) nhỏ rồi `min_child_samples` lớn. Lý do: lưới chọn bộ thấp nhất trên năm phát triển dễ quá khớp, và cây tăng cường cần kiểm soát độ phức tạp (LightGBM docs, Parameters-Tuning: `num_leaves`, `min_data_in_leaf`); quy tắc một sai số chuẩn là lựa chọn của dự án, không có trong `phung2026`; `phung2026` chọn siêu tham số bằng rolling-origin cross-validation và số thành phần GMM bằng BIC. Bản phát hành không đổi: bước 1 không chọn đặc trưng nên mọi bộ của lưới cho cùng dự báo lag-1 (27 bộ cùng RMSE 0,16933), quy tắc chọn 7 / 80 / 200 do hòa và bước 2 không nhận *(minh chứng: [evaluation.json](../../reports/evaluation.json), `tuning`)*. | `one_se_best`, `tune` |
| D27 | **Lưới lá tối thiểu {20, 40, 80}** (27 cấu hình, thay {20, 80}). Thêm 40 để lưới chứa mặc định 15 / 40 / 400, nên mặc định được so trong cùng một lưới. Căn cứ dữ liệu: số dòng huấn luyện từ 1.422 (dự báo 2019, chỉ học từ 2018) đến 12.245 (dự báo 2023); với 1.422 dòng, lá tối thiểu 20 là 1,4% và 80 là 5,6%. Các giá trị cụ thể chưa có nguồn ngoài. Bản phát hành không đổi: bước 2 không nhận, dựa trên lag-1. | `config/pipeline.yaml` `model.search_space` |
| D28 | **Một nguồn kết quả: pipeline.** Mọi quyết định mô hình và mọi số đánh giá do `python -m admission_core train` sinh ra (`reports/evaluation.json`, bản phát hành). Xóa notebook `model-training.ipynb`, tệp report riêng của notebook đó và bản tham chiếu pandas/duckdb `prototype.py`. Hai notebook còn lại chỉ đọc Gold và gọi hàm của gói: `feature-analysis.ipynb` (khảo sát đặc trưng trước khi đưa vào huấn luyện) và `target-parametrization.ipynb` (so hai cách đặt mục tiêu, D19). K-fold ngẫu nhiên (mục 6.1) và đối chiếu năm dự báo (mục 6.6) chuyển vào `verify_spec_numbers.py` | Chủ dự án yêu cầu một cài đặt duy nhất: notebook và pipeline cho số khác nhau ở bước 2 (notebook tinh chỉnh với 38 đặc trưng, pipeline với tập rỗng), và một bản cài đặt thứ hai phải đối chiếu từng bit mới tin được. Sau khi chuyển: số holdout, phân phối và bước 1 của pipeline trùng các số đã ghi (mục 6.2–6.5) *Minh chứng:* [evaluation.json](../../reports/evaluation.json). | `run_training`, `verify_spec_numbers.kfold_check`, `verify_spec_numbers.forecast_year_check`; `scripts-processing/notebooks/` |
| D29 | **RMSE năm phát triển đo trên cùng các dòng với bước 2** (mọi năm phát triển 2019–2023, 14.000 dòng), thay dự báo ngoài mẫu dùng cho CQR (bắt đầu từ 2020, 11.629 dòng) | Trước khi sửa, `development.model` (0,16938, 11.629 dòng) khác RMSE của bước 1, 2 (0,16933, 14.000 dòng) dù cùng mô hình lag-1. Sau khi sửa hai số trùng nhau; số holdout không đổi *Minh chứng:* [evaluation.json](../../reports/evaluation.json) (`development.model.n` 14.000, `tuning.trials`). | `run_training` (`dev_point`) |

### 9.2 Điểm nghi vấn

Trạng thái theo quyết định của chủ dự án ở bản 5.1 và 5.2: **ghi chú** (giữ nguyên, chỉ ghi lại), **đề xuất** (giải pháp trong
[side-problem-plan.md](side-problem-plan.md)), **đã xử lý**.

| # | Điểm nghi vấn | Căn cứ | Trạng thái |
| --- | --- | --- | --- |
| 1 | **Dự báo kém mốc giữ nguyên điểm chuẩn trên dữ liệu 2026** | Bản 5.5 (lag-1): MAE 1,21 so với 1,19 điểm, lệch +0,08 (mục 6.6). Bản 5.4 (LightGBM, lịch sử): MAE 2,27, dự báo cao 1,68 điểm (bản 5.3: MAE 2,18; bản 5.2: MAE 1,46, thấp 0,49, số lịch sử). Có thể do phổ điểm 2026 khác 2025, hoặc do mô hình phân vị *Minh chứng:* [spec_verification.json](../../reports/spec_verification.json) (mục 6.6; số các bản cũ: `lịch sử (bản phát hành cũ)`, tính từ `forecast.parquet` của từng bản phát hành). | Đã xử lý một nửa (bản 5.5): bản phát hành lag-1 đổi ra điểm có MAE 1,21 so với 1,19, nên sai số quy đổi chỉ khoảng 0,02 điểm và phần lớn sai số của bản 5.4 là do mô hình (mục 6.6). Còn lại: kiểm dự báo phân vị khi có phổ điểm 2026 |
| 2 | Độ ổn định của kết luận kiểm nghiệm và của các vòng chọn cuối | Trung bình 5 seed giảm nhưng không triệt tiêu dao động (mục 5.5) *Minh chứng:* [feature_analysis.json](../../reports/feature_analysis.json). | Ghi chú (hạn chế, mục 8.3). Từ bản 5.4 không còn kết luận mô tả (D21); mọi bước có huấn luyện lại phải đạt thêm với hai bộ seed khác. Bản 5.5: dao động giữa các năm lớn hơn dao động seed (D23) |
| 3 | Quy tắc kết luận ưu tiên *bỏ một* | Bản 5.3: cả 6 đặc trưng "đóng góp riêng" có *thêm một* âm hoặc không đo được nhưng *bỏ một* dương (bản 5.1: 11) *Minh chứng:* [feature_analysis.json](../../reports/feature_analysis.json). | Không còn áp dụng: bản 5.4 bỏ bốn nhãn (D21) |
| 4 | Năm 2025 là năm có điểm gãy, lại là năm cuối có nhãn và nằm trong holdout | Tỷ lệ thí sinh A02 2025/2024 là 0,017, D07 là 0,077 (mục 5.1); độ bao phủ 2025 0,580 (bản 5.4: 0,395, lịch sử) *Minh chứng:* [feature_analysis.json](../../reports/feature_analysis.json), [evaluation.json](../../reports/evaluation.json) (`holdout.lightgbm.interval_by_year`), [spec_verification.json](../../reports/spec_verification.json) (`lịch sử (bản phát hành cũ)`). | Đã xử lý phần báo cáo (bản 5.5): tách năm sốc 2020, 2025 (RMSE 0,1773, bao phủ 0,638) khỏi năm thường (0,1610, 0,825) (mục 6.7). Phổ điểm CT2018 và CT2006 vẫn gộp; nới khoảng theo dấu hiệu sốc chưa làm vì không đặc trưng phổ điểm nào qua quy tắc chung |
| 5 | `block_population_ratio` chỉ biến thiên mạnh ở 2025 | Trên năm phát triển không có năm điểm gãy. Bản 5.3 và 5.4: đặc trưng này được chọn vào mô hình và năm 2025 là năm mô hình sai nặng nhất (mục 5.1, 6.5) *Minh chứng:* [feature_analysis.json](../../reports/feature_analysis.json), [evaluation.json](../../reports/evaluation.json). | Đã xảy ra ở bản 5.3–5.4; bản 5.5 không còn nhận (D23) |
| 6 | Google Trends không có đóng góp | 0/4 đặc trưng được chọn (mục 5.4) *Minh chứng:* [feature_analysis.json](../../reports/feature_analysis.json). | Giữ dữ liệu, ghi rõ không đóng góp (D16) |
| 7 | Đỉnh của chuỗi Trends | 80,0% chuỗi có đỉnh < 100 do chuẩn hóa theo lô 5 truy vấn *Minh chứng:* [feature_analysis.json](../../reports/feature_analysis.json). | Đã xử lý số liệu (D15); đề xuất thu thập lại: side-problem-plan mục 5 |
| 8 | Phân giải ngành mơ hồ | 426/562 mã mơ hồ chỉ khác nhóm ngành; 11.252 chương trình-năm không có ngành *Minh chứng:* [spec_verification.json](../../reports/spec_verification.json). | Để khuyết. Phương án khác: gán ngành khi mọi ứng viên cùng tên, để khuyết riêng nhóm ngành |
| 9 | Nhãn của chương trình nhiều dòng điểm chuẩn | 2.385 chương trình-năm có 2–31 dòng *Minh chứng:* [spec_verification.json](../../reports/spec_verification.json) (mục 4.2: `programs_multi_cutoff_rows`, `programs_multi_cutoff_rows_max`). | Ghi chú: trung bình trên cặp (dòng, tổ hợp) |
| 10 | `cutoff_mean` lấy trung bình trên dòng hay trên cặp | Bản 4.0 ghi "trên cặp"; bản hiện tại tính trên dòng | Ghi chú: trên dòng |
| 11 | Chương trình mới | Không còn gán `cold_start` | Đã xử lý bằng phạm vi mô hình (D13): tạm không dự báo; đề xuất: side-problem-plan mục 7 |
| 12 | MAE và RMSE cho kết luận ngược nhau | Holdout 5.2: RMSE LightGBM tốt hơn lag-1 0,0082 nhưng MAE vẫn kém hơn (0,0980 so với 0,0972), số lịch sử. Bản 5.3, 5.4: cả RMSE và MAE đều kém lag-1 *Minh chứng:* [evaluation.json](../../reports/evaluation.json). | Đã đóng (bản 5.5): dự báo điểm là lag-1 nên MAE và RMSE không còn ngược nhau; trung vị phân phối kém lag-1 về MAE (−0,0030 [−0,0055; −0,0006]) nên giữ $\mu$ (mục 6.7) |
| 13 | Độ bao phủ CQR năm có cú sốc | Bản 5.5: 2020: 0,718; 2025: 0,580 (bản 5.4: 2020 0,674, 2022 0,202, 2025 0,395, lịch sử) *Minh chứng:* [evaluation.json](../../reports/evaluation.json) (`development.interval_by_year`, `holdout.lightgbm.interval_by_year`); số bản 5.4: [spec_verification.json](../../reports/spec_verification.json) (`lịch sử (bản phát hành cũ)`, tính từ `backtest.parquet` của bản phát hành `20261215-022843-057080`). | Ghi chú, đã báo cáo tách (mục 6.7, #4); hạn chế mục 8.4 |
| 14 | Lưới hậu kiểm xác suất | Brier 0,0742 (`RANK_GRID`) so với 0,0302 (`LOG_RANK_GRID`) trên holdout (bản 5.4: 0,0872 và 0,0318, lịch sử) *Minh chứng:* [evaluation.json](../../reports/evaluation.json). | Đã xử lý (D25): phân rã Brier cho thấy hiệu chỉnh tốt ở cả hai lưới; `RANK_GRID` là chỉ số chính (mục 6.7) |
| 15 | Thứ tự chọn đặc trưng và siêu tham số | Bản 5.4: bước 2 không nhận lưới nên không chọn lại; bản 5.3: chọn lại với tham số đã tinh chỉnh cho cùng tập; bản 5.2: thêm `school_major_city`; bản 5.1: thêm `score_prior`, `school_min_lag1` | Ghi chú: giữ D10 |
| 16 | Ngưỡng phân tầng 0,8 / 0,5 | Đến bản 5.4 chưa có căn cứ dữ liệu; dãy 0,80–0,85 có tỷ lệ đỗ 0,873 *Minh chứng:* [spec_verification.json](../../reports/spec_verification.json) (mục 6.7). | Đã xử lý (D24): 0,91 / 0,31 |
| 17 | `school_major_city` là biến phân loại mã hóa số 0/1/2 | LightGBM xử lý như biến có thứ tự. Bản 5.5: mã hóa thành hai cờ nhị phân cho cùng mức lợi vòng 1, −0,0056 [−0,0297; 0,0160] *Minh chứng:* [spec_verification.json](../../reports/spec_verification.json) (mục 5.5, mã hóa `school_major_city`). | Đã đóng: giữ mã hóa hiện tại |
| 18 | Chương trình năm dự báo chép từ 2025 | 2026 có 1.177 chương trình trong phạm vi, 596 ghép được với dòng dự báo *Minh chứng:* [spec_verification.json](../../reports/spec_verification.json) (mục 6.6). | Đã xử lý bằng phạm vi mô hình (D13): chương trình mới của năm dự báo không được dự báo; đề xuất: side-problem-plan mục 7 |
| 19 | Hợp đồng dữ liệu và script của Fetcher | Vùng mặc định `VI`; đọc Parquet bằng bộ đọc CSV (mục 3) | Đề xuất: side-problem-plan mục 5 |
| 20 | Fetcher `get_topics.py` còn đọc `data-cleaned/` | Đường dẫn không còn; ghi CSV vào tệp `.parquet` | Đề xuất: side-problem-plan mục 5 |
| 21 | **Mô hình nền kém lag-1; ngoại suy theo năm** | Bản 5.1: LightGBM {`prog_prior`} 0,1830 so với lag-1 0,1693 trên năm phát triển (kiểm lại: [spec_verification.json](../../reports/spec_verification.json) `lịch sử 5.1 (mục tiêu trực tiếp, dựng lại)`). Bản 5.2 (sau D19): toàn bể 0,1679, holdout tốt hơn lag-1 0,0082; nhưng nền vẫn 0,1834, mô hình rỗng (lag-1 + thay đổi trung bình) 0,1751. Bản 5.3 (sau D20): bỏ nền {`prog_prior`}; bản 5.4 (D21): xuất phát từ lag-1; tập chọn được hơn lag-1 trên năm phát triển nhưng kém trên holdout (#24) (mục 5.1, 5.5, 6.5) *Minh chứng:* [evaluation.json](../../reports/evaluation.json), [feature_analysis.json](../../reports/feature_analysis.json). | Đã xử lý một phần: D19 (phương án 1), D20 (bỏ nền), D21 (xuất phát từ lag-1). Còn lại phương án 2 (tuyến tính cho đặc trưng mức năm) và 3 (năm phát triển từ 2020): side-problem-plan mục 6 |
| 22 | **Cổng chất lượng chỉ xét dự báo điểm** | Holdout bản 5.2: lag-1 có log loss xác suất 0,4058 so với 0,2512 của LightGBM (số lịch sử; bản 5.4: 0,4058 so với 0,3137; bản 5.5: phân phối lag-1 0,3482 so với 0,2612) *Minh chứng:* [evaluation.json](../../reports/evaluation.json). | Đã xử lý: bản 5.2 bỏ cổng (D18); bản 5.4 đưa xác suất vào chuỗi quyết định: bước 3 so phân phối với lag-1 bằng log loss trên năm phát triển (D21) |
| 23 | **Kiểm nghiệm đặc trưng phụ thuộc bối cảnh; bộ lọc ứng viên có thể loại nhầm** | Đến bản 5.2: *thêm một* đo so với nền {`prog_prior`} (RMSE 0,1834), kém mô hình rỗng (0,1751); danh sách 7 ứng viên lọc từ kết luận quyết định bước chọn được thử gì. Bản 5.3: so với mô hình rỗng, `block_population_ratio` (bị lọc ở bản 5.2) là đặc trưng giúp nhiều nhất (mục 5.5, 6.2) *Minh chứng:* [feature_analysis.json](../../reports/feature_analysis.json) (`seed_check`: {`prog_prior`} 0,1834; 0,1751 là số lịch sử), [evaluation.json](../../reports/evaluation.json) (`feature_selection.steps`). | Đã xử lý: D20 (bỏ bộ lọc), D21 (một mốc, một phép đo cho mô tả và quyết định) (side-problem-plan mục 8) |
| 24 | **Đặc trưng chọn được không ổn định theo năm; CI chọn đặc trưng không tính dao động giữa các năm** | `block_population_ratio`: so với lag-1, mức lợi trên năm phát triển là 2020 +0,0336, 2021 +0,0172, 2022 −0,0317, 2023 −0,0029; holdout −0,0313 [−0,0356; −0,0263], riêng 2025 0,2323 so với 0,1791 (bản 5.4). Bootstrap lấy mẫu theo trường, không theo năm (mục 6.2, 6.5) *Minh chứng:* [evaluation.json](../../reports/evaluation.json) (`development.by_year`, `holdout`). | Đã xử lý (D23): bootstrap hai chiều theo trường × năm; CI thành [−0,0168; 0,0254] và đặc trưng không còn được nhận. Còn hạn chế: chỉ 4–5 năm để lấy mẫu (mục 8.3) |
| 25 | **CQR có thể cho khoảng ngược** | Bản 5.3: năm 2022 có độ rộng trung bình −0,005, bao phủ 0,004 (số lịch sử). Bản 5.4 trước D22 (CQR cộng thêm, số lịch sử): $Q = -0{,}968$, 99,97% khoảng năm 2022 lẽ ra bị lật, sau khi khoảng thô năm 2021 quá rộng (bao phủ thô 0,955) (mục 6.5) *Minh chứng:* [spec_verification.json](../../reports/spec_verification.json) (mục 6.5; số bản 5.4: `lịch sử 5.4 (D22 và bước 3, dựng lại)`). | Đã xử lý (D22): nguyên nhân gốc là CQR cộng một lượng cố định trong khi độ rộng khoảng thô đổi mạnh giữa hai năm (2021: 3,95; 2022: 1,39 trên thang logit). CQR chuẩn hóa theo độ rộng: $Q \ge -0{,}5$ nên không khoảng nào bị lật; năm 2022 $Q = -0{,}245$, bao phủ 0,202 |
| 26 | **Video `video/` theo bản 5.2** | Lời thoại, giọng đọc (12/12/2026) và `data/video-data.json` kể kết quả bản 5.2: LightGBM {`prog_prior`, `cutoff_floor_lag1`} hơn lag-1 trên holdout (0,0082, số lịch sử). Bản phát hành hiện tại là lag-1 không đặc trưng (mục 6). `video/tools/extract_data.py` còn đọc tệp report của notebook `model-training` đã xóa (D28) | Đã xử lý: chủ dự án yêu cầu xóa thư mục `video/` (chỉ thị trực tiếp); video không còn trong repo, lịch sử git giữ bản cũ |
| 27 | **$\sigma$ `interval` chung trong năm khi không có đặc trưng** | Mô tả cũ ghi `interval` cho $\sigma$ riêng từng chương trình. Với lag-1, mô hình phân vị `NoChange` trả một phân vị chung của phần thay đổi (`fit_model`, `src/admission_core/modeler/training.py`), nên mỗi năm 2020–2025 chỉ có một giá trị `sigma_interval` (thang logit), ví dụ 2025: 0,6732 so với `sigma_residual` 0,8760 *Minh chứng:* [spec_verification.json](../../reports/spec_verification.json) (`mục 5.6 (sigma interval theo năm, #27)`). | Đã sửa mô tả (mục 5.6, 8.3; báo cáo, slide). Chênh log loss giữa logit / interval và logit / residual (mục 6.4) chỉ do mức $\sigma$; $\sigma$ riêng theo chương trình (hay theo trường, có co về $\sigma$ chung) chưa được thử |
| 28 | **Xác suất nhiều tổ hợp lấy $\max$ chưa được cài đặt** | Mục 5.6 định nghĩa xác suất của chương trình nhiều tổ hợp là $\max$ trên các tổ hợp thí sinh có điểm. BE `predict` (`src/admission_core/inference.py`) nhận đúng một `block` mỗi yêu cầu, FE (`frontend/src/components/modules/StudentModule.tsx`) cho chọn một tổ hợp; không nơi nào lấy $\max$. Người dùng muốn $\max$ phải tự thử từng tổ hợp | Ghi chú. Báo cáo (mục Distribution Model) mô tả đúng hành vi hiện tại: một tổ hợp do thí sinh chọn |

## 10. Thay đổi

Các số của bản 5.0–5.4 là lịch sử. Pipeline hiện tại không sinh ra chúng; những số kiểm lại được (bản phát hành còn
lưu, `reports/` trong lịch sử git) đã được đối chiếu ở bản 5.6 (khóa `lịch sử ...` của
`spec_verification.json`).

### Bản 5.7 (so với 5.6)

- **Thêm tóm tắt đề tài** `docs/report/project-summary/main.tex` (một trang A4, 13pt, tiếng Anh): tên đề tài, bối cảnh sử
  dụng, khoảng trống nghiên cứu, phương pháp; số lấy từ mục 1, 4.1 và 6 (không có số mới). Tên báo cáo đổi thành bản tiếng Anh
  của tên đề tài ở mục 1 (trước: *A Quantile-Based Framework for Estimating University Admission Probability in Vietnam from
  Public External Data*); báo cáo từ 7 lên 8 trang. Slide thêm khung "Bối cảnh sử dụng" ở phần Giới thiệu. Không đổi phương
  pháp hay số liệu.
- **Đổi tên đề tài** (mục 1): "tín hiệu thị trường lao động" thành "mức quan tâm tìm kiếm trực tuyến" (báo cáo, tóm tắt:
  *Online Search Interest*), vì nguồn thứ ba thật sự dùng là Google Trends, không có dữ liệu thị trường lao động. Đổi cùng lúc ở
  đặc tả, báo cáo, slide và tóm tắt đề tài. Dữ liệu thị trường lao động vẫn là hướng phát triển (báo cáo mục Conclusion, slide
  "Kết luận").
- **Rà soát báo cáo, tóm tắt, slide với pipeline và tài liệu tham khảo** (không đổi phương pháp hay số liệu; mọi số đã đối
  chiếu với `reports/*.json`, notebook và `metadata.json` của bản phát hành `20261216-142111-63b5ea`). Báo cáo: phần Related
  Work bỏ các nhận định không có nguồn trong `references.bib` (LightGBM "nhanh", CQR đạt độ bao phủ mục tiêu, Google Trends
  dùng để nowcast), thay bằng điều `phung2026`, `sharma2026` thật sự nói (cây tăng cường, khoảng theo phân vị phần dư) và mô tả
  việc đề tài làm; quy tắc một sai số chuẩn mô tả như quy tắc của đề tài, không trích `phung2026` (bài dùng một sai số chuẩn cho số thành phần GMM theo BIC, không tương đương; theo chủ dự án chỉ trích khi nội dung thật sự tương đương), bỏ "We use LightGBM in the same way"; điểm khác biệt thứ ba không còn ghi "xác suất đã hiệu chỉnh" (`dasgupta2026` cũng báo cáo xác suất hiệu chỉnh).
  Báo cáo, slide: bước 3 dùng năm 2020–2023 (CQR cần năm trước); so mục tiêu học dùng đủ 38 đặc trưng; mô hình điểm của bước
  1–2 học trên thang phân vị gốc; bỏ câu "lấy xác suất cao nhất trên các tổ hợp" (chưa cài đặt, #28); bước không nhận gì giữ
  trạng thái của chính bước đó (bước 2 giữ tham số mặc định, không phải lag-1); thiếu dữ liệu ghi đủ bốn loại như mục 8.1.
  Slide: sơ đồ kiến trúc ghi BE là API Python, FE là Next.js (trước: "Web · NodeJS"); bỏ nguồn "Tuyensinh247" (không có căn cứ
  trong repo); holdout "chỉ để báo cáo" thay cho "đánh giá một lần" (mâu thuẫn với hạn chế holdout đã được xem). Tóm tắt: bỏ
  "Most of Vietnamese studies are advising chatbots" (vượt quá `civan2026`), "used once" và "They usually compare…".
  Câu bối cảnh gắn với số đo được (mục 1): "most universities admit by exam score" thành "58,1% dòng điểm chuẩn hợp lệ";
  "phương thức khác nhau giữa các trường" kèm 70,9% trong 423 trường dùng hơn một phương thức (khóa mới của
  `verify_spec_numbers.py`, `cutoff_checks`); bỏ tên tháng 7, 8 khỏi câu về ngày công bố (không có dữ liệu ngày công bố trong repo), chỉ giữ thứ tự điểm thi trước điểm
  chuẩn và đỉnh Trends tháng 7, 8. Đặc tả cũng bỏ tên tháng khỏi các câu về ngày công bố (mục 1, 1.2, 5.3, 5.4, 11) và `statistics-cheatsheet.md`. Fetcher chỉ mô tả điều
  repo có: script Google Trends (Python); tệp điểm chuẩn, phổ điểm là đầu vào cho sẵn (mục 3). Theo quyết định của chủ dự án, **không thêm nguồn mới** vào `references.bib`: câu nào không có trong bốn bài thì không trích, chỉ mô tả việc hệ thống làm (CQR, Spark, LightGBM). Sửa thêm hai câu trích vượt quá nguồn: `dasgupta2026` chỉ ghi chia 70/30, không ghi "ngẫu nhiên", nên báo cáo ghi "kiểm tra trên phần hồ sơ giữ lại (30%, 20%), không bài nào báo cáo kiểm định theo năm"; `civan2026` không tự kết luận "không có nghiên cứu Việt Nam dự báo điểm chuẩn", nên báo cáo, slide ghi ba nghiên cứu Việt Nam trong tổng quan đều là chatbot và không nghiên cứu nào dự báo. Rà từng câu tóm tắt và slide với mã: đóng góp "phân phối hiệu chỉnh bằng CQR cho ra xác suất" (báo cáo, slide) sửa thành phân phối cho ra xác suất, kèm khoảng 80% hiệu chỉnh bằng CQR, vì bản phát hành dùng σ residual (RMSE ngoài mẫu năm trước, không qua CQR); "hệ thống xoay quanh Spark" (báo cáo, slide) sửa thành Spark cho làm sạch và dựng nhãn, LightGBM huấn luyện; tóm tắt: luật cận dưới bootstrap > 0 so với lựa chọn hiện tại (bắt đầu từ lag-1; siêu tham số so với bộ mặc định sau khi lọc bằng quy tắc một sai số chuẩn), không phải luôn so với lag-1; báo cáo ghi rõ ví dụ $\text{rank}(24)=0{,}12$ là minh họa; Deployed System ghi $\mu$, $\sigma$ "của chương trình được chọn" (`predict` nhận một chương trình mỗi yêu cầu); Conclusion không còn gọi phân phối là "calibrated", chỉ khoảng 80% được hiệu chỉnh conformal; tóm tắt, slide, abstract không còn nói mọi mô hình đã xem dùng hồ sơ "do nhà trường nắm giữ" (`dasgupta2026` lấy hồ sơ từ công ty tư vấn), chỉ nói dữ liệu riêng; lý do bootstrap theo năm ghi đúng căn cứ D23 (mức lợi đổi dấu giữa các năm); lý do chọn logit kèm số mới (khóa `mục 6.5 (sai số lag-1 theo vùng phân vị)` của `verify_spec_numbers.py`).
- **Thêm `scripts/export_source.sh`**: nén mã nguồn thành zip (tham số: đường dẫn đầu ra), bỏ dữ liệu (`data-raw/`,
  `lakehouse/`, `models/releases/`, `*.parquet`), mọi `CLAUDE.md`, `docs/references/` và `.claude/`.
- **Rút gọn tên đề tài** (mục 1; báo cáo, tóm tắt, slide): bỏ "bên ngoài nhà trường" / "Outside the University" khỏi tên, còn
  "dựa trên dữ liệu công khai" / "from Public Data". Không đổi phạm vi: thân bài vẫn ghi chỉ dùng dữ liệu công khai bên ngoài nhà trường.
- **Tỷ lệ thí sinh đạt từ 24 điểm tính đủ 2016–2025** cho A00 và D01 (mục 4.1; bảng của báo cáo và slide, trước chỉ có vài năm
  tiêu biểu và để trống các năm còn lại): `exam_checks` của `verify_spec_numbers.py` lặp qua mọi năm; thêm 28 khóa, các khóa cũ
  không đổi giá trị.
- **Báo cáo:** mục Related Work bỏ phần lặp với Introduction (câu về `civan2026`, câu tóm tắt ba điểm khác biệt, câu về Spark);
  tệp `main.tex` viết mỗi câu một dòng để dễ rà soát (nội dung không đổi). Tóm tắt sửa câu về `civan2026` ("only a few studies
  come from Vietnam, and most of them build advising chatbots").
- **Báo cáo thêm Phụ lục** (một phụ lục, không đánh chữ cái) (bảng `tab:featall`): ý nghĩa, gain vòng 1 và CI 95% của đủ 38 đặc trưng và ba nhóm tương quan,
  sinh từ `feature_selection.steps[1].candidates` của [evaluation.json](../../reports/evaluation.json) (cùng số với bảng mục 5.1–5.4
  và slide); thêm bảng tỷ lệ khuyết và hai tương quan Spearman của 38 đặc trưng (`tab:spearman`) và 14 cặp |Spearman| > 0,9
  (`tab:pairs`), sinh từ `features` và `correlated_pairs` của [feature_analysis.json](../../reports/feature_analysis.json)
  (tính trên mọi năm có nhãn đến 2023). Mục 4 của báo cáo đổi tên thành *Feature Analysis and Testing*. Hai tiểu mục *Findings and Features by
  Data Source* và *Correlation Tests* rút gọn còn mục đích, vài ví dụ và kết luận (chi tiết ở phụ lục; không đổi số). Báo cáo 9 trang:
  thân bài hết ở trang 7, hai bảng Spearman ở trang 8, bảng gain ở trang 9.
- **Slide Bước 3.2** ghi rõ $q_{0,1}, q_{0,9}$ là hồi quy phân vị LightGBM với pinball loss (không đặc trưng: phân vị
  thực nghiệm), khớp báo cáo (*Model Components*) và mục 6 của đặc tả.
- **Slide thêm một trang sau Bước 2.2** (*Vì sao chia theo năm*): K-fold ngẫu nhiên RMSE 0,1145 so với cửa sổ mở rộng 0,1679
  trên năm phát triển (14.000 chương trình-năm), khớp mục 6.1 và báo cáo; số lấy từ khóa `mục 6.1` của
  [spec_verification.json](../../reports/spec_verification.json).
- **Báo cáo gọn bảng kết quả theo slide** (không đổi số): bảng độ bao phủ xoay thành hai dòng (thô, sau CQR) theo năm, bỏ
  cột độ rộng trung bình; gộp bảng holdout của dự báo rank và bảng xác suất thành một bảng (như slide *Đánh giá trên holdout*),
  số so với phân phối lag-1 chuyển vào lời văn. Lời văn bỏ RMSE năm sốc/năm thường và biên của hệ số CQR (vẫn ở mục 6.5, 6.7).

### Bản 5.6 (so với 5.5)

- **Xóa thư mục `video/`** theo chỉ thị trực tiếp của chủ dự án (Remotion, lời thoại, giọng đọc, `data/video-data.json`). Không đổi phương pháp hay số liệu. Điểm nghi vấn #26 chuyển thành đã xử lý; bỏ quy tắc giữ nguyên video ở CLAUDE.md mục 5 và dòng `video/` ở `cau-truc-du-an.md`.
- **Quy tắc một sai số chuẩn trong lưới siêu tham số** (D26). Mã: `one_se_best` và `tune` (`src/admission_core/modeler/training.py`);
  `cluster_bootstrap` trả thêm `se`. Số của bản phát hành (holdout, phân phối, ablation) không đổi so với 5.5;
  `evaluation.json` có thêm khóa `se` và `argmin`. Bộ chọn là (7, 80, 200) do hòa, không phải (7, 20, 200) của 5.5. Lưới đổi thành lá tối thiểu {20, 40, 80} (27 cấu hình, D27); mặc định nằm trong lưới. Bản phát hành vẫn lag-1, không đổi số.
- **Pipeline là nguồn kết quả duy nhất** (D28). Xóa `model-training.ipynb` cùng tệp report riêng của nó, `prototype.py` và
  ba notebook không được tài liệu nào trích (`candidate-features`, `co-movement`, `uncertainty-calibration`). Viết lại
  `feature-analysis.ipynb` và `target-parametrization.ipynb` trên gói `admission_core` và bảng Gold; bỏ lưới 27 cấu hình với 38
  đặc trưng khỏi `target-parametrization` (bước 2 thật nằm trong pipeline). K-fold ngẫu nhiên và đối chiếu năm 2026 chuyển vào
  `verify_spec_numbers.py`. Mục 6.8 thành kiểm tra tính tất định của pipeline.
- **Sửa tài liệu cho khớp mã và D24** (không đổi số): ngưỡng phân tầng ở mục 5.6 còn ghi 0,8 / 0,5, nay là 0,91 / 0,31 như
  D24; ví dụ minh họa top 8% (0,84) đổi từ "an toàn" thành "cạnh tranh". $\sigma$ `residual` được gọi đúng là RMSE của sai
  số năm trước (mã tính $\sqrt{\text{mean}(e^2)}$, không trừ trung bình), không phải độ lệch chuẩn; báo cáo và slide sửa theo.
  Bảng dãy xác suất ở mục 6.7 (ngưỡng phân tầng) mở rộng từ 7 lên đủ 20 dãy của `spec_verification.json` và nói rõ dãy trượt
  bước 0,01 (slide "Bước 3.2: Tầng" vẽ cả 20 dãy).
- **RMSE năm phát triển trên 14.000 dòng** (D29): 0,16933 (trước: 0,16938 trên 11.629 dòng). Bản phát hành
  `20261216-142111-63b5ea`; số holdout, phân phối và bước 1 không đổi.
- **So mục tiêu cắt dự báo phần dư về [0, 1]** như pipeline (`target-parametrization.ipynb`): RMSE phần dư 0,1679 (trước
  0,1680), trùng RMSE cửa sổ theo năm của mục 6.1; trực tiếp trừ phần dư 0,0135 [0,0017; 0,0274] (trước 0,0134 [0,0016;
  0,0273]). Mục 1: ý "chưa sát bối cảnh Việt Nam" nay chỉ nêu điều `civan2026` thật sự nói (không nghiên cứu Việt Nam nào
  trong tổng quan dự báo điểm chuẩn); phần còn lại ghi là nhận định của nhóm. Thêm #26 (video giữ nguyên theo bản 5.2).
- **Rà lại số lịch sử của bản 5.0–5.4** (không đổi phương pháp, không đổi kết quả hiện tại). `verify_spec_numbers.py` thêm
  các khóa `lịch sử ...` trong `spec_verification.json`: (a) `lịch sử (bản phát hành cũ)`: RMSE, mức lợi, độ bao phủ theo
  năm từ `backtest.parquet` và đối chiếu năm 2026 từ `forecast.parquet` của các bản phát hành 5.2, 5.3, 5.4 còn lưu;
  (b) bản 5.4 với bootstrap chỉ theo trường: vòng 1 (41 ứng viên: 1 hơn, 39 kém) và bước 2 (0,0006 [−0,0005; 0,0015]);
  (c) `lịch sử 5.4 (D22 và bước 3, dựng lại)`: dự báo ngoài mẫu dựng lại bằng mã hiện tại với đặc trưng và tham số trong
  `metadata.json` của bản 5.4, khoảng trùng `backtest.parquet` của cả hai bản phát hành 5.4; cho $Q$, độ rộng và bao phủ
  thô, log loss hai phương án `interval` trước và sau D22, bước 3 0,0672 [0,0476; 0,0868]; (d) `lịch sử 5.1 (mục tiêu trực tiếp, dựng lại)`:
  mô hình học thẳng `cutoff_rank` của bản 5.1 và phép thử phụ (b) của bản 5.2. Số của 5.0, 5.2, 5.3 còn được đối chiếu với `reports/` trong lịch sử git (commit `68a0d2e`, `4142dde`, `aa5c022`). Số khớp thì giữ.
  Sửa số sai: #4 ghi độ bao phủ 2025 là 0,395 như số hiện tại, thật ra là của bản 5.4 (số hiện tại 0,580); bốn cận CI
  của bảng 5.1 ở `side-problem-plan.md` mục 2 (lệch tối đa 0,0005) thay bằng số tính lại. Phép thử phụ (a) của bản 5.2
  khớp khi lấy đúng bể 7 ứng viên của bản đó (`side-problem-plan.md` mục 6).
- **Đồng bộ báo cáo, slide với đặc tả.** Thêm `test/test_docs_sync.py`: hai bản `references.bib` giống hệt nhau; mọi số
  trong báo cáo và slide (trừ ví dụ ghi minh họa) có trong đặc tả. Mục 5 ghi đủ 12 tháng của hồ sơ mùa vụ Trends. Slide:
  năm huấn luyện bắt đầu từ 2018, không phải 2016 (khớp mục 1); nhãn minh họa cho bảng Bước 1.4; nhãn
  "bản hiện tại" thay "bản 5.5" cho vòng 1.
- **Sửa mô tả $\sigma$ `interval`** (#27, không đổi số): với lag-1, $\sigma$ `interval` chung cho mọi chương trình trong năm,
  không riêng từng chương trình (mục 5.6, 8.3). `verify_spec_numbers.py` thêm khóa `mục 5.6 (sigma interval theo năm, #27)`.
  Báo cáo và slide sửa theo.
- **Báo cáo và slide chỉ trình bày bản phát hành hiện tại** (không đổi số). Bỏ cột và câu so với bản 5.4 (holdout RMSE
  0,1930, MAE năm 2026 2,27 điểm, CI chỉ theo trường, vòng 1 "1 hơn, 37 kém"), câu về hiệu chỉnh cộng −0,968 và nhãn thêm-bớt một
  đặc trưng của bản cũ. Số lịch sử vẫn nằm ở đặc tả này. Slide thêm chú thích phương án lag-1 và mức lợi bước 3. Hai slide holdout và đối chiếu 2026 chỉ còn chỉ số của bản phát hành
  (bỏ cột phân phối lag-1 raw / interval và dòng "giữ nguyên điểm chuẩn 2025"); báo cáo vẫn giữ các mốc so sánh này.
  Slide holdout gộp dự báo `cutoff_rank` và xác suất vào một bảng theo năm. `verify_spec_numbers.py` thêm khóa
  `mục 6.5 (xác suất holdout theo năm)` (Brier, log loss, ECE, bao phủ cho 2024, 2025; mục 6.5). Báo cáo và slide bỏ
  phép so trung vị với lag-1 (đầu ra chỉ dùng $\mu$; phép so vẫn ở #12, mục 6.7). Slide holdout bỏ ý phân rã Brier (lựa
  chọn lưới chấm, vẫn ở #14 và đoạn *Grid and tiers* của báo cáo). Hướng phát triển (báo cáo, slide) gom lại theo định
  hướng của chủ dự án: bổ sung, hiệu chỉnh nguồn dữ liệu để đa dạng hóa đặc trưng; khắc phục điểm gãy do đổi chương trình.

### Bản 5.5 (so với 5.4)

- **Bootstrap hai chiều theo trường × năm; mốc lag-1 là mô hình không đặc trưng; phát hành được mốc lag-1** (D23, #24). Mã:
  `cluster_bootstrap` nhận thêm năm; `fit_model` trả `NoChange` khi không có đặc trưng (hằng số phân vị cho mô hình phân vị);
  bỏ `_baseline_frame` và hai lỗi dừng `shortcut:`; `evaluation.json` thêm `predictor`, `rmse_gain_bootstrap.years`;
  `metadata.json` ghi `predictor` và mô hình hằng số trong `model_files`. Giao diện MLOps ghi tên bộ dự báo theo `predictor`.
  `conformal_bounds` có `assert` bảo đảm khoảng không lật (D22).
- **Ngưỡng phân tầng 0,91 / 0,31** (D24, #16) thay 0,8 / 0,5; **`RANK_GRID` là lưới chính** (D25, #14). Thêm phân tích mục 6.7:
  ngưỡng tầng, phân rã Brier, MAE của trung vị (#12), năm sốc (#4, #13); #17 đóng (hai cờ nhị phân không khác).
- Kết quả: vòng 1 không ứng viên nào hơn lag-1 (5.4: 1/41), 4 kém chắc chắn (5.4: 39/41); tập đặc trưng rỗng (5.4:
  {`block_population_ratio`}); bước 3 nhận logit/residual so với phân phối lag-1, 0,0643 [0,0269; 0,1256]. Holdout: RMSE 0,1617
  = lag-1 (5.4: 0,1930, −0,0313); bao phủ 0,699 (5.4: 0,639); log loss 0,2612 (5.4: 0,3137). Năm 2026: MAE 1,21 điểm so với 1,19
  (5.4: 2,27). *Minh chứng:* [evaluation.json](../../reports/evaluation.json); [spec_verification.json](../../reports/spec_verification.json). Bản phát hành `20261215-085609-fac391` (5.4: `20261215-022843-057080`).

- **Rà soát tài liệu theo dữ liệu và mã** (không đổi phương pháp, không đổi kết quả). Sửa: CI của phép thử dòng hệ số
  (mục 5.2, D2) thành [−0,00165; 0,00134] theo `feature_analysis.json` (số cũ [−0,00073; 0,00059] không còn trong tệp kết quả); số dòng của chương
  trình nhiều dòng điểm chuẩn là 2–31 (trước ghi 2–8; mục 5.2, 8.1, #9); các dòng minh chứng dẫn khóa không tồn tại
  (`rmse_dev`, `steps[0].candidates`). `verify_spec_numbers.py` thêm `programs_single_cutoff_row`, `programs_multi_cutoff_rows`,
  `programs_multi_cutoff_rows_max`. Các tài liệu khác: liên kết tương đối hỏng, phiên bản schema, cỡ bảng Gold, thời gian chạy,
  ECE làm tròn trong README, số lịch sử của `side-problem-plan.md` và `statistics-cheatsheet.md`.

### Bản 5.4 (so với 5.3)

- **Một quy tắc quyết định cho cả hệ thống** (D21, yêu cầu của chủ dự án): xuất phát từ mốc lag-1 thay mô hình rỗng; ba bước
  đặc trưng, siêu tham số, phân phối cùng một quy tắc nhận (cận dưới CI 95% > 0 so với trạng thái hiện tại, cộng hai bộ seed
  kiểm tra ở bước có huấn luyện lại); bước 1 thêm 3 ứng viên khối; bản phát hành là kết quả của chuỗi quyết định (thay D18);
  thêm ablation. Mã: `accept`, `cluster_bootstrap`, `correlated_groups`, `NoChange` (thay `ConstantChange`), `row_log_loss`;
  `tune` và bước chọn phân phối dùng quy tắc nhận; `evaluation.json` thêm `decisions`, `ablation`, `distribution.vs_lag1`,
  `tuning.accepted`. Cấu hình: `model.selection_check_seeds` đổi thành `model.check_seeds`; thêm `model.group_threshold`.
- **Mô tả đặc trưng** (mục 5): bỏ bốn nhãn, *thêm một*, *bỏ một*, *bỏ một theo nhóm*; mỗi đặc trưng còn tương quan và mức lợi
  vòng 1 so với lag-1. Vòng 1: 1/41 ứng viên hơn lag-1 chắc chắn, 39/41 kém chắc chắn (38 đặc trưng lẻ: 1 hơn, 37 kém; ba khối: 2 kém; kiểm lại: [spec_verification.json](../../reports/spec_verification.json) `lịch sử 5.4 (vòng 1, bootstrap chỉ theo trường)`).
- **CQR chuẩn hóa theo độ rộng** (D22, #25): điểm phù hợp chia cho độ rộng khoảng thô (`cqr_scores`, `conformal_bounds`,
  `prototype.calibrate_cqr`); không còn khoảng lật hay độ rộng 0. Bao phủ năm 2022 từ 0 lên 0,202; hai phương án `interval`
  đổi log loss (raw 0,4228 → 0,3920; logit 0,6550 → 0,4304), lựa chọn bước 3 không đổi.
- Kết quả: tập {`block_population_ratio`} (như 5.3); lưới siêu tham số **không được nhận**, dùng `model.params` 15 / 40 / 400
  (5.3: 7 / 20 / 200); logit/residual được nhận. Năm phát triển: 0,1687 so với lag-1 0,1694 (5.3: 0,1681). Holdout: RMSE 0,1930
  so với lag-1 0,1617, −0,0313 [−0,0356; −0,0263] (5.3: −0,0269); độ bao phủ 0,639 (5.3: 0,601); log loss 0,3137 (5.3:
  0,3107). Đối chiếu 2026: MAE 2,27 điểm so với 1,19 khi giữ nguyên điểm 2025 (5.3: 2,18). *Minh chứng:* [evaluation.json](../../reports/evaluation.json). Bản phát hành
  `20261215-022843-057080`.

### Bản 5.3 (so với 5.2)

- **Chọn đặc trưng** (D20, #23, side-problem-plan mục 8): chọn tiến dần bắt đầu từ mô hình rỗng, ứng viên là cả 38 đặc trưng,
  mỗi ứng viên được nhận phải qua thêm hai bộ seed kiểm tra. Kết luận của mục 5.5 chỉ để mô tả; *thêm một* đo so với mô hình
  rỗng; thêm *bỏ một theo nhóm*. Cấu hình: bỏ `model.base_features`, `model.candidate_features`; thêm
  `model.selection_check_seeds`. Mã: `ConstantChange`, `forward_feature_selection`, `prototype.expanding_oof` nhận tập rỗng.
- Kết luận mô tả: gây hại 29 (5.2: 24), đóng góp riêng 6, có tín hiệu, trùng lặp 1 (`block_population_ratio`; 5.2:
  `cutoff_floor_lag1`), không đo được tác dụng 2 (5.2: 7) (mục 5.5).
- Tập phát hành {`block_population_ratio`} (5.2: {`prog_prior`, `cutoff_floor_lag1`}), 7 / 20 / 200 (5.2: 7 / 80 / 200),
  logit/residual. Năm phát triển: 0,1647 khi chọn, hơn lag-1 0,0046 [0,0012; 0,0079]. Holdout: RMSE 0,1886 so với lag-1 0,1617,
  −0,0269 [−0,0307; −0,0225] (5.2: +0,0082 [0,0059; 0,0104]); độ bao phủ 0,601 (5.2: 0,765); log loss 0,3107 (5.2: 0,2512).
  Năm 2026: MAE 2,18 điểm (5.2: 1,46). *Minh chứng:* [evaluation.json](../../reports/evaluation.json) (`holdout`). Bản phát hành `20261215-002537-d2148d`.
- Điểm nghi vấn mới #24 (đặc trưng không ổn định theo năm), #25 (CQR cho khoảng ngược); #23 đã xử lý.

### Bản 5.2 (so với 5.1)

- **Mục tiêu học** (D19, #21): mọi mô hình học $g(\text{cutoff\_rank}) - g(\text{prog\_prior})$ và dự báo
  $g^{-1}(g(\text{prog\_prior}) + \hat f)$, trong pipeline (`lag1_offset`, `predict_model`) và notebook (`prototype.OFFSET`).
  Kiểm nghiệm lại: 6 đặc trưng "đóng góp riêng", 1 "trùng lặp", 24 "gây hại"; ứng viên còn 7 (mục 5.5).
- **Bỏ cổng chất lượng** (D18, #22): xóa mục `quality_gate` khỏi cấu hình; LightGBM luôn được phát hành; so sánh với lag-1
  chỉ để báo cáo.
- **Lịch sử dự báo** (D18): `backtest.parquet` chứa dự báo ngoài mẫu mọi năm 2020–2025; kết quả `predict` có
  `prediction_history`; giao diện thêm cột "Mô hình đã dự báo" (mục 7). Chế độ backtest của API nhận mọi năm này.
- Chạy lại hiệu chỉnh: tập {`prog_prior`, `cutoff_floor_lag1`}, 7 / 80 / 200, logit/residual; holdout RMSE 0,1534 so với lag-1
  0,1617, mức giảm 0,0082 [0,0059; 0,0104]; năm phát triển vẫn kém lag-1 (mục 6). *Minh chứng:* [evaluation.json](../../reports/evaluation.json) (`holdout`). Bản phát hành `20261211-122640-21a7e2`.
- `SCHEMA_VERSION` 5.2; metadata thêm `target`, `holdout_summary.backtest_years`, bỏ `quality_gate`.
- Tài liệu (không đổi phương pháp, không đổi số): thêm [docs/references/CLAUDE.md](../references/CLAUDE.md) tóm tắt và ánh xạ
  bốn tài liệu tham khảo; thêm điểm nghi vấn #23 (mục 8.3, 9.2); side-problem-plan thêm mục 7 (#11, #18), 8 (#2, #3, #23),
  9 (#4, #13) và căn cứ từ tài liệu cho mục 1, 3; báo cáo sửa hai câu trích dẫn cho đúng nội dung bài (Introduction, Related
  Work).
- Trình bày (không đổi phương pháp, không đổi số): mục 5.5 thêm bảng kết luận kiểm nghiệm chia theo nguồn dữ liệu. Báo cáo
  (Data Analysis and Feature Testing) và slide (Phân tích đặc trưng) sắp lại theo thứ tự: phương pháp kiểm nghiệm, rồi đặc
  điểm, minh chứng và đặc trưng của từng nguồn, rồi kết quả tổng hợp theo nguồn.

### Bản 5.1 (so với 5.0)

- **Ràng buộc thông tin** (mục 1): không dùng dữ liệu đề án năm dự báo; chỉ dùng điểm chuẩn các năm trước, phổ điểm năm nay
  (hoặc gần nhất) và Google Trends tháng 1–6. Bỏ 5 đặc trưng đề án; bể ứng viên từ 43 còn 38 (D11).
- Thuộc tính chương trình lấy từ bản ghi năm trước (D12).
- Phạm vi mô hình: chỉ dự báo chương trình có nhãn năm trước và ít nhất 2 năm nhãn; bỏ `cold_start` (D13, mục 5.0). Gold còn
  26.675 dòng (22.376 có nhãn, 2018–2025).
- API và giao diện luôn trả lịch sử điểm chuẩn và điểm chuẩn dự đoán quy ra điểm (D14, mục 7).
- Sửa lỗi Cleaner đọc `max_interest`; sửa nhận định "mọi chuỗi có đỉnh 100" thành 80,0% chuỗi có đỉnh < 100 (D15).
- Chạy lại kiểm nghiệm và hiệu chỉnh: tập đặc trưng còn {`prog_prior`}; cổng chất lượng không đạt; bản phát hành là mốc lag-1
  (D17, mục 6).
- Thêm [side-problem-plan.md](side-problem-plan.md) cho các điểm nghi vấn #1, 12, 14, 16, 17, 19, 20, 21 (#7 gộp vào mục 5).

### Bản 5.0 (so với 4.0)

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
- Cập nhật số liệu Trends: "mọi chuỗi có đỉnh bằng 100" (sai, đã sửa ở bản 5.1).
- Thêm mục 9: quyết định đã thực hiện và điểm nghi vấn.
