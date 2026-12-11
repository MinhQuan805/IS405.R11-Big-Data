# Kế hoạch xử lý các vấn đề phụ

Tài liệu đề xuất giải pháp cho các điểm nghi vấn được giao ở mục 9.2 của `docs/problem-specification.md`. Mỗi mục gồm
**thực trạng** (số liệu lấy từ kết quả chạy thật, có ghi nguồn), **đề xuất** và **cách kiểm chứng** trước khi áp dụng.
Khi cài đặt, quyết định và kết quả được ghi vào mục 9.1 của đặc tả. Đã cài đặt ở bản 5.2: mục 6, phương án 1 (D19). #22
(cổng chất lượng) đã xử lý bằng cách bỏ cổng (D18), không cần mục riêng.

| # (mục 9.2) | Vấn đề | Mục |
| --- | --- | --- |
| 16 | Ngưỡng phân tầng 0,8 / 0,5 chưa có căn cứ | 1 |
| 12 | MAE và RMSE cho kết luận ngược nhau | 2 |
| 14 | Chỉ số xác suất phụ thuộc lưới hậu kiểm | 3 |
| 17 | Mã hóa `school_major_city` | 4 |
| 7, 19, 20 | Thu thập Google Trends | 5 |
| 21 | Mô hình nền kém lag-1; ngoại suy theo năm (phương án 1 đã cài đặt) | 6 |

## 1. Ngưỡng phân tầng (#16)

**Thực trạng.** `DECISION_TIERS` (`src/admission_core/contracts.py`) xếp nguyện vọng theo xác suất: an toàn $\ge 0{,}8$,
cạnh tranh $[0{,}5;\ 0{,}8)$, rủi ro cao $< 0{,}5$. Hai ngưỡng chép từ bản 4.0, không có kiểm định nào đứng sau. Tên
tầng hứa hẹn với thí sinh một mức rủi ro ("an toàn"), nên ngưỡng phải được chọn theo **tỷ lệ đỗ thực tế** của các
nguyện vọng rơi vào tầng đó, không theo một con số tròn.

**Đề xuất.** Định nghĩa mỗi tầng bằng một **mức rủi ro mục tiêu**, rồi tìm ngưỡng xác suất đạt mục tiêu đó trên dữ liệu:

1. Chốt trước mục tiêu (quyết định sản phẩm, không phải kết quả dữ liệu), ví dụ: trong tầng an toàn, tỷ lệ trượt thực tế
   không quá 10%; trong tầng rủi ro cao, tỷ lệ đỗ không quá 50%.
2. Trên dự báo ngoài mẫu của **năm phát triển** (`reports/out_of_time_predictions.parquet`), sinh thí sinh ảo theo
   lưới của mục 3, tính xác suất và nhãn thay thế $\text{proxy\_admitted}$.
3. Ngưỡng an toàn $t_{\text{safe}}$ = giá trị nhỏ nhất sao cho trong các cặp có $\text{probability} \ge t_{\text{safe}}$,
   cận dưới CI 95% (bootstrap theo trường) của tỷ lệ đỗ $\ge 0{,}9$. Tương tự cho ngưỡng còn lại.
4. Kiểm chứng một lần trên holdout: báo cáo tỷ lệ đỗ và số cặp trong từng tầng, theo từng năm.

Nếu xác suất đã hiệu chỉnh tốt (ECE nhỏ), ngưỡng tìm được sẽ gần chính mức mục tiêu. Nếu hai con số lệch xa nhau, nguyên
nhân là hiệu chỉnh xác suất, cần sửa ở đó chứ không phải ở ngưỡng.

**Phương án bổ sung.** Kết quả đã có `scenario` dựa trên khoảng 80%: phân vị thí sinh tốt hơn cận dưới
(`passes_even_competitive`) hay kém hơn cận trên (`fails_even_relaxed`). Có thể yêu cầu tầng an toàn thỏa **cả** ngưỡng
xác suất **và** `passes_even_competitive`, để nhãn "an toàn" không phụ thuộc hoàn toàn vào giả định phân phối chuẩn.

**Giới hạn.** Nhãn thay thế giả định thí sinh đỗ khi phân vị của mình không lớn hơn phân vị điểm chuẩn. Giả định này bỏ
qua thứ tự nguyện vọng và chỉ tiêu, nên "tỷ lệ đỗ" ở đây là cận trên của tỷ lệ đỗ thật.

## 2. MAE và RMSE cho kết luận ngược nhau (#12)

**Thực trạng** (bản 5.1, `reports/out_of_time_predictions.parquet`; mô hình LightGBM {`prog_prior`}, logit/residual; gain =
sai số lag-1 − sai số mô hình, CI 95% bootstrap theo trường 500 lần; trung vị là $g^{-1}(\widehat{	ext{quantile}}_{0.5})$).

| Tập | n | RMSE lag-1 | RMSE $\mu$ | MAE lag-1 | MAE $\mu$ | MAE trung vị | MAE gain của $\mu$ [CI 95%] | MAE gain của trung vị [CI 95%] |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| phát triển 2020–2023 | 11.629 | 0,1694 | 0,1789 | 0,1042 | 0,1217 | 0,1125 | −0,0175 [−0,0195; −0,0154] | −0,0083 [−0,0102; −0,0062] |
| holdout 2024 | 3.428 | 0,1416 | 0,1459 | 0,0747 | 0,0928 | 0,0828 | −0,0181 [−0,0210; −0,0148] | −0,0081 [−0,0108; −0,0056] |
| holdout 2025 | 3.526 | 0,1791 | 0,1731 | 0,1192 | 0,1138 | 0,1244 | 0,0054 [0,0023; 0,0084] | −0,0052 [−0,0076; −0,0030] |
| holdout gộp | 6.954 | 0,1617 | 0,1603 | 0,0972 | 0,1034 | 0,1039 | −0,0062 [−0,0084; −0,0041] | −0,0066 [−0,0088; −0,0046] |

Phân phối sai số tuyệt đối:

| Tập | Trung vị: lag-1 / $\mu$ | Phân vị 90%: lag-1 / $\mu$ | Tỷ lệ sai > 0,3: lag-1 / $\mu$ |
| --- | --- | --- | --- |
| phát triển | 0,048 / 0,072 | 0,280 / 0,286 | 8,8% / 9,3% |
| holdout | 0,049 / 0,057 | 0,258 / 0,259 | 7,9% / 7,5% |

**Lập luận.** Sai số của lag-1 có đuôi dày: phần lớn chương trình giữ gần nguyên phân vị (sai số trung vị khoảng 0,05), một
nhóm nhỏ thay đổi rất mạnh. $\mu$ là ước lượng của **trung bình** có điều kiện (tối ưu cho bình phương sai số), nên co dự báo
về giữa: giảm nhẹ các sai số lớn (RMSE) nhưng làm sai lệch nhóm đông chương trình ổn định (MAE, trung vị sai số). Hai chỉ số
đo hai mục tiêu khác nhau, không mâu thuẫn. Với thí sinh, sai số điển hình (MAE) quan trọng không kém sai số lớn; còn xác
suất trúng tuyển dùng cả phân phối ($\mu$, $\sigma$), không chỉ dự báo điểm.

**Đề xuất.**
1. **Báo cáo cả MAE bên cạnh RMSE** với cùng CI bootstrap, và tiêu chí "không kém hơn về MAE" (cận dưới CI của MAE gain
   > $-\delta$, $\delta$ = 0,005, khoảng 5% MAE của lag-1). Từ bản 5.2 không có cổng chất lượng (D18), nên tiêu chí này chỉ để
   báo cáo; với số liệu trên, bản 5.1 không đạt.
2. **Dự báo điểm hiển thị là trung vị** ($g^{-1}(\widehat{	ext{quantile}}_{0.5})$, đã là `median` trong API), vì trung vị tối ưu
   cho sai số tuyệt đối. Báo cáo MAE của trung vị bên cạnh MAE của $\mu$.
3. **Báo cáo theo nhóm ổn định và biến động** (ví dụ theo `prog_std_lag13`), để thấy mô hình được lợi ở đâu.
4. Phương án gốc rễ là học phần thay đổi so với lag-1 (mục 6): khi đó mô hình rỗng trùng lag-1 và chỉ dịch dự báo khi có bằng
   chứng, nên không co toàn bộ dự báo về giữa. **Đã cài đặt ở bản 5.2** (D19): MAE holdout của $\mu$ giảm từ 0,1034 xuống
   0,0980, gần lag-1 (0,0972), nhưng vẫn chưa thấp hơn.

**Kiểm chứng.** Tính lại bảng trên cho bản 5.2 và các phương án còn lại của mục 6 trên năm phát triển; chốt $\delta$ trước
lần đánh giá holdout kế tiếp.

## 3. Lưới hậu kiểm xác suất (#14)

**Thực trạng.** Không có dữ liệu đỗ/trượt thật. Xác suất được hậu kiểm bằng thí sinh ảo đặt tại các mức
$\text{student\_rank}$ của một lưới (đặc tả mục 5.6). Hai lưới cho Brier khác nhau gần gấp đôi (số liệu cập nhật ở mục 6
của đặc tả): `RANK_GRID` (99 điểm cách đều trên $[0{,}01;\ 0{,}99]$) và `LOG_RANK_GRID` (60 điểm cách đều theo log từ
$10^{-4}$). Hai lưới đặt trọng số khác nhau lên từng nhóm thí sinh, nên đo hai đại lượng khác nhau. Hiện chưa lưới nào được
lập luận là đúng.

**Lập luận.** Với thí sinh chọn ngẫu nhiên trong một tổ hợp, $\text{student\_rank}$ có phân phối xấp xỉ đều trên $[0, 1]$
(theo định nghĩa phân vị). Vì vậy:
- `RANK_GRID` cho mỗi **thí sinh** cùng trọng số: đó là sai số mà toàn bộ quần thể thí sinh gặp phải.
- `LOG_RANK_GRID` dồn trọng số vào nhóm 1% điểm cao nhất (một nửa số điểm lưới nằm dưới 0,01), nên không đại diện cho
  quần thể.
- Phần lớn điểm của cả hai lưới nằm xa điểm chuẩn. Ở đó mọi mô hình đều trả xác suất gần 0 hoặc 1 và đều đúng, nên các
  điểm này làm chỉ số trông tốt mà không phân biệt được mô hình.

**Đề xuất.** Thay cặp lưới hiện tại bằng hai chỉ số có ý nghĩa rõ ràng:
1. **Chỉ số chính, theo quần thể:** lưới đều, đổi tên thành "trọng số theo thí sinh" (giữ `RANK_GRID`). Đây là chỉ số chọn
   phân phối và báo cáo chính.
2. **Chỉ số phụ, vùng quyết định:** với mỗi chương trình-năm, đặt thí sinh ảo tại
   $g^{-1}(\mu + k\sigma)$, $k \in \{-2, -1{,}5, \dots, 2\}$ ($g$ là không gian phân phối đã chọn), tức vùng mà xác suất
   nằm giữa khoảng 0,02 và 0,98. Chỉ số này đo đúng vùng thí sinh phải cân nhắc. Lưới phụ thuộc dự báo nên cũng phải tính
   lại cho mốc lag-1 khi so sánh.
3. Bỏ `LOG_RANK_GRID` khỏi báo cáo chính; nếu giữ thì chỉ để phân tích độ nhạy cho nhóm điểm cao.

**Kiểm chứng.** Chạy lại bước chọn phân phối (model-training mục 3) với chỉ số chính. Nếu không gian và cách tính
$\sigma$ được chọn không đổi, chỉ cần đổi báo cáo; nếu đổi, ghi thành quyết định mới ở mục 9.1.

## 4. Mã hóa `school_major_city` (#17)

**Thực trạng.** Đặc trưng nhận 0 (tỉnh khác), 1 (Hà Nội), 2 (TP Hồ Chí Minh). LightGBM coi đây là biến số có thứ tự,
nên một nhát chia chỉ tách được $\{0\} | \{1, 2\}$ hoặc $\{0, 1\} | \{2\}$; muốn tách $\{1\} | \{0, 2\}$ phải dùng hai nhát.
Thứ tự "TP Hồ Chí Minh > Hà Nội > tỉnh khác" không có căn cứ.

**Đề xuất (chọn một, kiểm nghiệm bằng cùng quy trình mục 5.5 của đặc tả).**

| Phương án | Cách làm | Ưu | Nhược |
| --- | --- | --- | --- |
| A. Hai cờ nhị phân | `school_in_hanoi`, `school_in_hcmc` | Không áp thứ tự; dễ giải thích | Hai đặc trưng thay cho một |
| B. Biến phân loại của LightGBM | Giữ một cột, khai báo `categorical_feature` | Một nhát chia tách được mọi tập con | Bản phát hành và BE phải giữ đúng bảng mã; dễ khớp quá mức với ít mức |
| C. Đặc trưng liên tục của địa bàn | Ví dụ số chương trình có nhãn cùng tỉnh năm trước, hoặc trung bình `cutoff_rank` cùng tỉnh năm trước | Phủ mọi tỉnh, không chỉ hai đô thị | Cần thêm thống kê; trùng một phần với mặt bằng trường |

Đề xuất **A** làm mặc định vì đơn giản, không cần thay đổi cách phát hành mô hình; thử **C** nếu muốn khai thác thông tin
địa bàn ngoài hai đô thị.

**Kiểm chứng.** Thêm đặc trưng mới vào `FEATURE_SOURCES`, chạy lại `feature-analysis.ipynb` và bước chọn tiến dần. Chỉ thay
khi kết luận kiểm nghiệm khác "không đo được tác dụng".

## 5. Thu thập Google Trends (#7, #19, #20)

**Thực trạng thu thập.** Đọc từ `data-raw/google-trends/trends.json` và Silver `trend_queries` (sau khi sửa schema
`max_interest`, đặc tả mục 4.4); tỷ lệ lấy từ `reports/feature_analysis.json`, khóa `trends_batches`.

| Thuộc tính | Giá trị |
| --- | --- |
| Số truy vấn | 879 (559 `topic_mid`, 320 từ khóa thường; 36 truy vấn dùng chung cho nhiều từ khóa) |
| Vùng, khoảng thời gian | `VN`, `date_range = all` → chuỗi **tháng** 2004-01 đến 2026-10 |
| Ngày thu thập | 2026-10-13 và 2026-10-14 |
| Cách gửi | 5 truy vấn một yêu cầu: 176 yêu cầu (175 × 5, 1 × 4), không dùng truy vấn neo |
| Số chuỗi đạt 100 trong một yêu cầu | đúng 1, ở cả 176 yêu cầu |
| Tỷ lệ chuỗi có đỉnh < 100 | 80,0% |
| Đỉnh trung vị của các chuỗi không dẫn đầu yêu cầu | 4 (54,3% có đỉnh ≤ 5) |
| Tỷ lệ chuỗi bằng 0 toàn bộ | 19,1% |
| Trạng thái | 679 `interest_only`, 200 `success` (có thêm theo vùng và truy vấn liên quan) |

**Nguyên nhân.** Google chuẩn hóa **chung** các chuỗi trong một yêu cầu: chuỗi có đỉnh cao nhất được đưa về 100, các chuỗi
khác theo tỷ lệ rồi **làm tròn về số nguyên**. Một thực thể nhỏ đi cùng một trường lớn chỉ còn các giá trị 0–5, nên phần lớn
thông tin bị mất do làm tròn. Đây là nguồn chính của độ thưa (đặc tả mục 5.4: 56,4% năm ngành có tổng cửa sổ bằng 0) và
là lý do khả dĩ khiến `yoy` không có tác dụng. Bản 4.0 ghi "80% chuỗi có đỉnh < 100" là **đúng**; bản 5.0 ghi "mọi chuỗi có
đỉnh 100" là sai do lỗi đọc `max_interest` (đã sửa).

Vì đặc trưng chỉ dùng $\text{yoy}$ (so một thực thể với chính nó, mục 5.4), **không cần** so sánh mức giữa các thực thể; việc
gộp nhiều truy vấn một yêu cầu chỉ làm giảm độ phân giải mà không đem lại gì.

**Lỗi của script Fetcher** (`scripts-fetching/unit-scripts/`):

| Script | Lỗi | Hệ quả |
| --- | --- | --- |
| `get_trends.py` | `DEFAULT_GEO = "VI"` (Quần đảo Virgin thuộc Mỹ) | Chạy lại với mặc định sẽ lấy sai vùng; dữ liệu hiện có là `VN` nên được thu thập với tham số khác mặc định |
| `get_trends.py` | Đọc tệp chủ đề bằng `csv.DictReader`, trong khi `trend_topics.parquet` là Parquet thật | Không chạy lại được |
| `get_topics.py` | Đọc `cleaned_data` (`data-cleaned/`, không còn) bằng `pd.read_csv` trên đường dẫn `.parquet`, ghi CSV vào đường dẫn `.parquet` | Không chạy lại được; định dạng tệp không nhất quán |

**Đề xuất** (theo thứ tự ưu tiên):
1. **Một truy vấn một yêu cầu** (`--batch-size 1`). Mỗi chuỗi được chuẩn hóa theo đỉnh của chính nó, độ phân giải tối đa.
   Chi phí: 879 yêu cầu thay cho 176; với `DEFAULT_REQUEST_INTERVAL` 10 giây là khoảng 2,5 giờ, chưa kể thời gian chờ khi
   bị giới hạn (HTTP 429).
2. **Lấy theo cửa sổ thay cho `all`.** Với khoảng thời gian dưới 5 năm, Google trả chuỗi **tuần**, và đỉnh chuẩn hóa chỉ
   tính trong khoảng đó. Ví dụ truy vấn `YYYY-1-01-01 YYYY-06-30` cho mỗi năm $\text{YYYY}$ lấy đúng hai cửa sổ cần cho
   $\text{yoy}$ trong cùng một yêu cầu (cùng thang đo). Chi phí: số yêu cầu nhân với số năm, nên chỉ làm sau khi bước 1
   cho thấy tín hiệu.
3. Nếu cần so sánh giữa các thực thể (hiện không cần): dùng tùy chọn `--anchor` có sẵn (1 truy vấn neo + 4 truy vấn,
   quy đổi mọi chuỗi về thang của truy vấn neo).
4. Sửa script: `DEFAULT_GEO = "VN"`; `get_topics.py` đọc Silver (`lakehouse/silver/majors`, `cutoff_scores`,
   `score_blocks`) bằng `pd.read_parquet`; mọi tệp `.parquet` ghi bằng `to_parquet`; `get_trends.py` đọc chủ đề bằng
   `pd.read_parquet`. Ghi `request_terms`, `geo` và `date_range` vào `trends.json` như hiện nay để Cleaner kiểm toán được.

**Kiểm chứng.** Thu thập lại với đề xuất 1, chạy lại Cleaner, Modeler và `feature-analysis.ipynb`. Tiêu chí: tỷ lệ chuỗi bằng
0 toàn bộ và tỷ lệ năm có tổng cửa sổ bằng 0 giảm; kết luận của bốn đặc trưng Trends theo cùng quy tắc mục 5.5 của đặc tả.
Nếu vẫn không có đặc trưng nào được chọn ở bước chọn tiến dần, xác nhận Trends không có đóng góp và có thể dừng thu thập.

## 6. Mô hình nền kém lag-1 và ngoại suy theo năm (#21, phát hiện ở bản 5.1)

**Thực trạng bản 5.1, trước khi cài đặt** (`reports/feature_analysis.json` bản 5.1; RMSE theo năm tính bằng `prototype.expanding_oof` trên Gold bản 5.1, cùng
tham số của `feature-analysis.ipynb`).

| Năm | n | lag-1 (lấy nguyên `prog_prior`) | LightGBM {`prog_prior`} | + `score_prior` | + `score_prior_delta` | + `block_population_ratio` |
| --- | --- | --- | --- | --- | --- | --- |
| 2019 | 2.371 | 0,1691 | 0,1817 | 0,1827 | 0,2963 | 0,1539 |
| 2020 | 2.548 | 0,1749 | 0,1836 | 0,1526 | 0,1458 | 0,1962 |
| 2021 | 2.816 | 0,1714 | 0,2104 | 0,2290 | 0,2845 | 0,3173 |
| 2022 | 3.088 | 0,1741 | 0,1800 | 0,1784 | 0,1837 | 0,1961 |
| 2023 | 3.177 | 0,1581 | 0,1588 | 0,1633 | 0,1681 | 0,1558 |
| gộp | 14.000 | 0,1693 | 0,1830 | 0,1831 | 0,2211 | 0,2127 |

Trung bình theo năm của hai đặc trưng mức năm:

| Năm | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `score_prior_delta` | −0,105 | 0,159 | 0,212 | 0,021 | −0,021 | 0,012 | 0,024 | −0,095 |
| `block_population_ratio` | 0,014 | −0,097 | −0,081 | 0,146 | −0,047 | 0,012 | 0,044 | −1,087 |

**Nguyên nhân.**
1. **Mục tiêu là mức, không phải thay đổi.** LightGBM học hàm $f(\text{prog\_prior}) \to \text{cutoff\_rank}$ từ các năm trước.
   Hàm này mang theo mức trung bình nhãn của các năm đó (ví dụ 2019: trung bình nhãn 0,478, trung bình `prog_prior` 0,375),
   nên kém việc lấy nguyên `prog_prior` ở mọi năm phát triển.
2. **Cây không ngoại suy.** Đặc trưng gần như hằng trong một năm (độ khó đề, số thí sinh) đóng vai trò "mã năm". Năm mới có mức
   chưa gặp (2019: `score_prior_delta` 0,159 trong khi năm huấn luyện duy nhất 2018 có −0,105) rơi vào lá ngoài cùng, nên dự
   báo sai cả năm.
3. **Ít năm huấn luyện.** Từ bản 5.1, năm 2017 nằm ngoài phạm vi (chưa đủ hai năm lịch sử), nên năm phát triển 2019 chỉ học
   từ 2018 (1.422 chương trình-năm).

**Đề xuất** (chọn bằng cùng quy trình của `feature-analysis.ipynb`, trên năm phát triển; holdout không đổi):
1. **Học phần thay đổi so với lag-1** (khuyến nghị): mục tiêu $g(\text{cutoff\_rank}) - g(\text{prog\_prior})$ trong không
   gian $g$ đã chọn (logit), dự báo $= g^{-1}(g(\text{prog\_prior}) + \hat f)$. Mô hình rỗng ($\hat f = 0$) chính là lag-1, nên
   "nền" trùng mốc so sánh bắt buộc và mọi gain đo đúng phần cải thiện so với lag-1. Các đặc trưng mức năm khi đó dự báo
   **thay đổi**, cùng đơn vị với mục tiêu (ví dụ `score_prior_delta` đúng là thay đổi phân vị do độ khó đề), nên ít phải ngoại
   suy hơn. Quantile và CQR áp dụng trên cùng mục tiêu này.
2. **Mô hình tuyến tính cho thành phần mức năm**: hồi quy tuyến tính (hoặc LightGBM `linear_tree`) cho `score_prior_delta`,
   `block_population_ratio`, vì chúng cần ngoại suy; cây chỉ dùng cho các đặc trưng cấp chương trình.
3. **Năm phát triển đủ dữ liệu huấn luyện**: chỉ đánh giá năm có ít nhất hai năm huấn luyện (2020–2023). Đổi năm phát triển
   không chạm holdout, nhưng làm giảm số năm đánh giá từ 5 xuống 4.

**Kiểm chứng.** Chạy lại `feature-analysis.ipynb` và `model-training.ipynb` với phương án 1. Tiêu chí: RMSE nền bằng lag-1;
toàn bể và tập chọn tiến dần thấp hơn lag-1 với CI không chứa 0 trên năm phát triển; rồi mới đánh giá holdout một lần.

**Kết quả cài đặt phương án 1 (bản 5.2, D19).** Chủ dự án chấp nhận phương án 1; pipeline (`lag1_offset`, `predict_model`) và
notebook (`prototype.OFFSET`) đều học phần thay đổi trong không gian của từng mô hình. RMSE năm phát triển 2019–2023
(`reports/feature_analysis.json`, `reports/evaluation.json`):

| Mô hình | Bản 5.1 (học mức) | Bản 5.2 (học thay đổi) | lag-1 |
| --- | --- | --- | --- |
| nền {`prog_prior`} | 0,1830 | 0,1834 | 0,1693 |
| toàn bể 38 đặc trưng | 0,1814 | **0,1679** | 0,1693 |
| tập chọn tiến dần, tham số đã tinh chỉnh | 0,1794 | 0,1739 | 0,1693 |

- Tiêu chí "RMSE nền bằng lag-1" **không đạt**. LightGBM có $\hat f 
e 0$ ngay cả khi không có tín hiệu: nó học mức thay đổi
  trung bình của các năm trước và quan hệ "mức thay đổi theo `prog_prior`". Cả hai không lặp lại giữa các năm: mô hình rỗng
  (lag-1 + mức thay đổi trung bình các năm học) có RMSE 0,1751; thêm `prog_prior` làm đặc trưng gây hại thêm (−0,0083).
- Toàn bể hơn lag-1 0,0014, CI 95% [−0,0024; 0,0056]: chưa chắc chắn.
- Thử thêm (chạy riêng, không cài đặt): (a) chọn tiến dần bắt đầu từ lag-1 thuần ($\hat f = 0$): mọi ứng viên đều kém lag-1
  (gain từ −0,0127 đến −0,0051), không nhận đặc trưng nào; (b) trừ mức thay đổi trung bình của từng năm huấn luyện khỏi mục
  tiêu: tệ hơn (nền 0,1889, toàn bể 0,1843).
- Holdout (đánh giá lại sau khi đã xem holdout bản 5.1, nên không còn độc lập hoàn toàn): RMSE 0,1534 so với lag-1 0,1617,
  mức giảm 0,0082 [0,0059; 0,0104]; bản 5.1: 0,1603.
- Còn lại: phương án 2 (thành phần tuyến tính cho đặc trưng mức năm, vì `score_prior_delta` vẫn gây hại mạnh nhất khi thêm
  vào nền: −0,0512) và phương án 3 (năm phát triển từ 2020). Một hướng khác đáng thử: tắt `boost_from_average` và dùng
  shrinkage mạnh để $\hat f$ thật sự bắt đầu từ 0.
