# Kế hoạch xử lý các vấn đề phụ

Tài liệu đề xuất giải pháp cho các điểm nghi vấn được giao ở mục 9.2 của [đặc tả](problem-specification.md). Mỗi mục gồm
**thực trạng** (số liệu lấy từ kết quả chạy thật, có ghi nguồn), **đề xuất** và **cách kiểm chứng** trước khi áp dụng.
Khi cài đặt, quyết định và kết quả được ghi vào mục 9.1 của đặc tả. Đã cài đặt ở bản 5.2: mục 6, phương án 1 (D19). Đã cài đặt ở bản 5.3: mục 8, đề xuất 1–4 (D20); bản
5.4 thay bằng một quy tắc quyết định chung (D21, xem cuối mục 8). #22 (cổng chất lượng) đã xử lý (D18, rồi D21), không cần mục
riêng. Bản 5.5: mục 1 (D24), 2, 3 (D25), 4, 8 (D23) và đề xuất 1 của mục 9 đã xử lý; kết quả ghi cuối từng mục.

Các mục 1, 3, 7, 8, 9 có đoạn **Căn cứ từ tài liệu tham khảo**, lấy từ bốn bài trong
[docs/references](../references/CLAUDE.md) (tóm tắt và ánh xạ ở tệp đó). Các bài chỉ gợi ý phương pháp; chúng không kiểm
chứng phương pháp trên dữ liệu của đề tài.

| # (mục 9.2) | Vấn đề | Mục |
| --- | --- | --- |
| 16 | Ngưỡng phân tầng 0,8 / 0,5 chưa có căn cứ (đã xử lý, D24) | 1 |
| 12 | MAE và RMSE cho kết luận ngược nhau (đã đóng, bản 5.5) | 2 |
| 14 | Chỉ số xác suất phụ thuộc lưới hậu kiểm (đã xử lý, D25) | 3 |
| 17 | Mã hóa `school_major_city` (đã đóng, bản 5.5) | 4 |
| 7, 19, 20 | Thu thập Google Trends | 5 |
| 21 | Mô hình nền kém lag-1; ngoại suy theo năm (phương án 1 đã cài đặt) | 6 |
| 11, 18 | Chương trình mới, chương trình thiếu lịch sử | 7 |
| 2, 3, 23, 24 | Phương pháp kiểm nghiệm đặc trưng phụ thuộc bối cảnh (đã cài đặt, D20, D21; #24 xử lý bằng D23) | 8 |
| 4, 13 | Năm có cú sốc (đề xuất 1 đã làm, bản 5.5) | 9 |

## 1. Ngưỡng phân tầng (#16)

**Thực trạng.** `DECISION_TIERS` (`src/admission_core/contracts.py`) xếp nguyện vọng theo xác suất: an toàn $\ge 0{,}8$,
cạnh tranh $[0{,}5;\ 0{,}8)$, rủi ro cao $< 0{,}5$. Hai ngưỡng chép từ bản 4.0, không có kiểm định nào đứng sau. Tên
tầng hứa hẹn với thí sinh một mức rủi ro ("an toàn"), nên ngưỡng phải được chọn theo **tỷ lệ đỗ thực tế** của các
nguyện vọng rơi vào tầng đó, không theo một con số tròn.

**Đề xuất.** Định nghĩa mỗi tầng bằng một **mức rủi ro mục tiêu**, rồi tìm ngưỡng xác suất đạt mục tiêu đó trên dữ liệu:

1. Chốt trước mục tiêu (quyết định sản phẩm, không phải kết quả dữ liệu), ví dụ: trong tầng an toàn, tỷ lệ trượt thực tế
   không quá 10%; trong tầng rủi ro cao, tỷ lệ đỗ không quá 50%.
2. Trên dự báo ngoài mẫu của **năm phát triển** (`reports/out_of_time_predictions.parquet`), sinh student_rank ảo theo
   lưới của mục 3, tính xác suất và nhãn thay thế $\text{proxy\_admitted}$.
3. Ngưỡng an toàn $t_{\text{safe}}$ = giá trị nhỏ nhất sao cho trong các cặp có $\text{probability} \ge t_{\text{safe}}$,
   cận dưới CI 95% (bootstrap theo trường) của tỷ lệ đỗ $\ge 0{,}9$. Tương tự cho ngưỡng còn lại.
4. Kiểm chứng một lần trên holdout: báo cáo tỷ lệ đỗ và số cặp trong từng tầng, theo từng năm.

Nếu xác suất đã hiệu chỉnh tốt (ECE nhỏ), ngưỡng tìm được sẽ gần chính mức mục tiêu. Nếu hai con số lệch xa nhau, nguyên
nhân là hiệu chỉnh xác suất, cần sửa ở đó chứ không phải ở ngưỡng.

**Phương án bổ sung.** Kết quả đã có `scenario` dựa trên khoảng 80%: phân vị thí sinh tốt hơn cận dưới
(`passes_even_competitive`) hay kém hơn cận trên (`fails_even_relaxed`). Có thể yêu cầu tầng an toàn thỏa **cả** ngưỡng
xác suất **và** `passes_even_competitive`, để nhãn "an toàn" không phụ thuộc hoàn toàn vào giả định phân phối chuẩn.

**Căn cứ từ tài liệu tham khảo.**
- `sharma2026` dùng đúng các mức ≥ 80%, 50–79%, < 50% để xếp ứng viên mà không kiểm định. Ngưỡng tròn phổ biến, nhưng đó
  không phải căn cứ; cách làm ở trên thay chúng bằng mức rủi ro mục tiêu.
- `civan2026` (Shin và cộng sự 2024, trong tổng quan): thí sinh chấp nhận hệ thống hơn khi được nói nó chỉ **tư vấn**. Tên tầng
  "an toàn" là một lời hứa về rủi ro, nên giao diện nên nêu mức rủi ro đã kiểm định (ví dụ "trong các năm trước, khoảng 1/10
  nguyện vọng ở tầng này trượt") và ghi rõ đây là tư vấn.
- `dasgupta2026`: báo cáo **độ tin cậy** (reliability) của phân rã Brier riêng trong từng tầng, để biết lệch nằm ở hiệu chỉnh
  hay ở ngưỡng.

**Giới hạn.** Nhãn thay thế giả định thí sinh đỗ khi phân vị của mình không lớn hơn phân vị điểm chuẩn. Giả định này bỏ
qua thứ tự nguyện vọng và chỉ tiêu, nên "tỷ lệ đỗ" ở đây là cận trên của tỷ lệ đỗ thật.

**Kết quả (bản 5.5, D24).** Theo dãy xác suất rộng 0,05, CI hai chiều theo trường × năm, trên năm phát triển: ngưỡng An toàn
0,91 (dãy 0,80–0,85 có tỷ lệ đỗ 0,873 [0,806; 0,949], không đạt), ngưỡng Rủi ro cao 0,31. Cách tính theo trung bình cả tầng
cho 0,64 nhưng hứa sai với thí sinh ở biên tầng nên bị loại. Holdout (chỉ báo cáo): tầng An toàn 0,979 (2024), 0,939 (2025)
*(minh chứng: [spec_verification.json](../../reports/spec_verification.json), mục 6.7; đặc tả mục 6.7)*.

## 2. MAE và RMSE cho kết luận ngược nhau (#12)

**Thực trạng** (bản 5.1, số lịch sử: tính từ `reports/out_of_time_predictions.parquet` của bản 5.1, tệp này nay đã được sinh lại theo bản phát hành lag-1. Kiểm lại ở bản 5.6 bằng cách dựng lại mô hình bản 5.1 (học thẳng `cutoff_rank`; $\mu$ từ mô hình điểm raw, trung vị từ mô hình phân vị logit; tham số đã tinh chỉnh 7 / 80 / 200): mọi giá trị điểm của hai bảng khớp, RMSE và MAE holdout gộp của $\mu$ (0,1603; 0,1034) khớp thêm `metadata.json` của bản phát hành `20261211-064643-9ce61f`; bốn cận CI của tập phát triển và holdout gộp được thay bằng số tính lại (bản cũ lệch tối đa 0,0005) *(minh chứng: [spec_verification.json](../../reports/spec_verification.json), `lịch sử 5.1 (mục tiêu trực tiếp, dựng lại)`, `section2_table`)*; mô hình LightGBM {`prog_prior`}, logit/residual; gain =
sai số lag-1 − sai số mô hình, CI 95% bootstrap theo trường 500 lần; trung vị là $g^{-1}(\widehat{\text{quantile}}_{0.5})$).

| Tập | n | RMSE lag-1 | RMSE $\mu$ | MAE lag-1 | MAE $\mu$ | MAE trung vị | MAE gain của $\mu$ [CI 95%] | MAE gain của trung vị [CI 95%] |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| phát triển 2020–2023 | 11.629 | 0,1694 | 0,1789 | 0,1042 | 0,1217 | 0,1125 | −0,0175 [−0,0195; −0,0152] | −0,0083 [−0,0107; −0,0060] |
| holdout 2024 | 3.428 | 0,1416 | 0,1459 | 0,0747 | 0,0928 | 0,0828 | −0,0181 [−0,0210; −0,0148] | −0,0081 [−0,0108; −0,0056] |
| holdout 2025 | 3.526 | 0,1791 | 0,1731 | 0,1192 | 0,1138 | 0,1244 | 0,0054 [0,0023; 0,0084] | −0,0052 [−0,0076; −0,0030] |
| holdout gộp | 6.954 | 0,1617 | 0,1603 | 0,0972 | 0,1034 | 0,1039 | −0,0062 [−0,0085; −0,0039] | −0,0066 [−0,0087; −0,0044] |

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
2. **Dự báo điểm hiển thị là trung vị** ($g^{-1}(\widehat{\text{quantile}}_{0.5})$, đã là `median` trong API), vì trung vị tối ưu
   cho sai số tuyệt đối. Báo cáo MAE của trung vị bên cạnh MAE của $\mu$.
3. **Báo cáo theo nhóm ổn định và biến động** (ví dụ theo `prog_std_lag13`), để thấy mô hình được lợi ở đâu.
4. Phương án gốc rễ là học phần thay đổi so với lag-1 (mục 6): khi đó mô hình rỗng trùng lag-1 và chỉ dịch dự báo khi có bằng
   chứng, nên không co toàn bộ dự báo về giữa. **Đã cài đặt ở bản 5.2** (D19): MAE holdout của $\mu$ giảm từ 0,1034 xuống
   0,0980, gần lag-1 (0,0972), nhưng vẫn chưa thấp hơn.

**Kiểm chứng.** Tính lại bảng trên cho bản 5.2 và các phương án còn lại của mục 6 trên năm phát triển; chốt $\delta$ trước
lần đánh giá holdout kế tiếp.

**Kết quả (bản 5.5).** Bản phát hành có dự báo điểm là lag-1 (D23), nên MAE và RMSE trùng lag-1 và không còn ngược nhau.
Trung vị phân phối kém lag-1 về MAE trên holdout (0,1002 so với 0,0972; −0,0030 [−0,0055; −0,0006]), nên giữ $\mu$ làm dự
báo điểm *(minh chứng: [spec_verification.json](../../reports/spec_verification.json), mục 6.7)*.

## 3. Lưới hậu kiểm xác suất (#14)

**Thực trạng.** Không có dữ liệu đỗ/trượt thật. Xác suất được hậu kiểm bằng student_rank ảo đặt tại các mức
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
2. **Chỉ số phụ, vùng quyết định:** với mỗi chương trình-năm, đặt student_rank ảo tại
   $g^{-1}(\mu + k\sigma)$, $k \in \{-2, -1{,}5, \dots, 2\}$ ($g$ là không gian phân phối đã chọn), tức vùng mà xác suất
   nằm giữa khoảng 0,02 và 0,98. Chỉ số này đo đúng vùng thí sinh phải cân nhắc. Lưới phụ thuộc dự báo nên cũng phải tính
   lại cho mốc lag-1 khi so sánh.
3. Bỏ `LOG_RANK_GRID` khỏi báo cáo chính; nếu giữ thì chỉ để phân tích độ nhạy cho nhóm điểm cao.

**Căn cứ từ tài liệu tham khảo** (`dasgupta2026`).
- Bài chỉ ra rằng khi dự báo gần như hằng (ở đó là trường ít hồ sơ), AUC và độ chính xác gộp **không còn phân biệt được mô
  hình**, nên phải đánh giá riêng vùng đó. Đây đúng là lý do các điểm lưới xa điểm chuẩn làm chỉ số "trông tốt" ở trên, và là
  căn cứ cho chỉ số vùng quyết định.
- **Phân rã Brier** (Murphy 1973, bài trích dẫn): Brier = độ bất định − độ phân giải + độ tin cậy. Báo cáo ba thành phần cho
  cả hai lưới và cho lag-1. Nếu chênh lệch Brier giữa hai lưới nằm ở độ bất định và độ phân giải (do thành phần thí sinh khác
  nhau) chứ không ở độ tin cậy, thì hiệu chỉnh xác suất không phụ thuộc lưới; chỉ cách đặt trọng số là khác.

**Kiểm chứng.** Chạy lại bước chọn phân phối (bước 3 của `python -m admission_core train`) với chỉ số chính. Nếu không gian và cách tính
$\sigma$ được chọn không đổi, chỉ cần đổi báo cáo; nếu đổi, ghi thành quyết định mới ở mục 9.1.

**Kết quả (bản 5.5, D25).** Phân rã Brier: phần độ tin cậy nhỏ ở cả hai lưới (năm phát triển 0,0008 trên `RANK_GRID`,
0,0003 trên `LOG_RANK_GRID`; holdout 0,0021 và 0,0001); chênh lệch nằm ở độ bất định và độ phân giải. `RANK_GRID` là chỉ số
chính; bước 3 không đổi. Chỉ số vùng quyết định: Brier 0,1083 trên năm phát triển, 0,1226 trên holdout *(minh chứng: [spec_verification.json](../../reports/spec_verification.json),
mục 6.7)*.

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

**Kết quả (bản 5.5).** Đã thử **A** ở vòng 1: mã hóa 0/1/2 và hai cờ nhị phân cho cùng mức lợi −0,0056 [−0,0297; 0,0160]
(cây tách được cả hai cách như nhau với ba giá trị). Giữ mã hóa hiện tại; #17 đóng *(minh chứng: [spec_verification.json](../../reports/spec_verification.json), mục 5.5, mã hóa
`school_major_city`)*.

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

**Thực trạng bản 5.1, trước khi cài đặt** (kiểm lại ở bản 5.6: mọi ô khớp khi dựng lại mô hình học thẳng `cutoff_rank` của bản 5.1, *minh chứng:* [spec_verification.json](../../reports/spec_verification.json), `lịch sử 5.1 (mục tiêu trực tiếp, dựng lại)`, `section6_by_year`; `reports/feature_analysis.json` bản 5.1; RMSE theo năm tính bằng `prototype.expanding_oof` (đã xóa ở bản 5.6) trên Gold bản 5.1, cùng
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

**Kiểm chứng.** Chạy lại `feature-analysis.ipynb` và bước huấn luyện với phương án 1. Tiêu chí: RMSE nền bằng lag-1;
toàn bể và tập chọn tiến dần thấp hơn lag-1 với CI không chứa 0 trên năm phát triển; rồi mới đánh giá holdout một lần.

**Kết quả cài đặt phương án 1 (bản 5.2, D19).** Chủ dự án chấp nhận phương án 1; pipeline (`lag1_offset`, `predict_model`) và
notebook (`prototype.OFFSET`, đã xóa ở bản 5.6) đều học phần thay đổi trong không gian của từng mô hình. RMSE năm phát triển 2019–2023
(số lịch sử. Cột bản 5.2 khớp ảnh chụp `reports/` của bản 5.2 trong lịch sử git, commit `4142dde`:
`feature_analysis.json` `rmse_dev`, `evaluation.json` `tuning`; cột bản 5.1 khớp khi dựng lại mô hình học thẳng `cutoff_rank`:
[spec_verification.json](../../reports/spec_verification.json) `lịch sử 5.1 (mục tiêu trực tiếp, dựng lại)` (`section6_by_year`, `full_pool_direct`, `d10`). Bản 5.6 kiểm lại phần dư so với trực tiếp ở đặc tả mục 6.1: 0,1679 so với 0,1814):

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
  (gain từ −0,0127 đến −0,0051), không nhận đặc trưng nào (bể 7 ứng viên của bản 5.2; kiểm lại ở bản 5.6: mô hình phần dư một đặc trưng
  cho gain từ −0,0127 (`inter_prior_school`) đến −0,0051 (`cutoff_floor_lag1`), *minh chứng:*
  [spec_verification.json](../../reports/spec_verification.json) `lịch sử 5.4 (vòng 1, bootstrap chỉ theo trường)`, mục `features`); (b) trừ mức thay đổi trung bình của từng năm huấn luyện khỏi mục
  tiêu: tệ hơn (nền 0,1889, toàn bể 0,1843; chạy riêng, kiểm lại ở bản 5.6: [spec_verification.json](../../reports/spec_verification.json) `lịch sử 5.1 (mục tiêu trực tiếp, dựng lại)` `v52_side_b_demeaned`).
- Holdout (đánh giá lại sau khi đã xem holdout bản 5.1, nên không còn độc lập hoàn toàn): RMSE 0,1534 so với lag-1 0,1617,
  mức giảm 0,0082 [0,0059; 0,0104]; bản 5.1: 0,1603.
- Còn lại: phương án 2 (thành phần tuyến tính cho đặc trưng mức năm, vì `score_prior_delta` vẫn gây hại mạnh nhất khi thêm
  vào nền: −0,0512) và phương án 3 (năm phát triển từ 2020). Một hướng khác đáng thử: tắt `boost_from_average` và dùng
  shrinkage mạnh để $\hat f$ thật sự bắt đầu từ 0.

## 7. Chương trình mới và chương trình thiếu lịch sử (#11, #18)

**Thực trạng.** Phạm vi mô hình (D13) chỉ dự báo chương trình có nhãn năm trước và ít nhất hai năm có nhãn. Ở năm holdout,
29–32% chương trình-năm có nhãn nằm ngoài phạm vi (2024: 1.426/4.854; 2025: 1.642/5.168) *(minh chứng:
[modeler_audit.json](../../reports/modeler_audit.json), `model_scope_by_year`; đặc tả mục 5.0)*. Năm 2026 có 1.177 chương trình
có điểm chuẩn thật, chỉ 596 ghép được với dòng dự báo *(minh chứng: [spec_verification.json](../../reports/spec_verification.json),
mục 6.6)*. Thí sinh vẫn cần một con số cho các chương trình này.

**Căn cứ từ tài liệu tham khảo.**
- `phung2026` cũng bỏ chương trình mở sau 2021 hoặc tuyển không liên tục, và tự nêu đó là hạn chế (chưa thử cold start). D13
  là cách làm phổ biến, không phải lời giải.
- `dasgupta2026` gặp cùng vấn đề ở dạng khác: trường có ít hồ sơ làm mô hình chính sụp về dự báo gần hằng. Lời giải là một
  **mô hình dự phòng** dùng ít đặc trưng bền (không cần lịch sử riêng), **trộn** với mô hình chính bằng trọng số logistic theo
  lượng lịch sử: $\alpha(n) = 1/(1 + e^{-k(n - x_0)})$, cắt trong $[\alpha_{\min};\ \alpha_{\max}]$, rồi kiểm tra độ nhạy của
  $x_0$, $k$.

**Đề xuất.**
1. **Mô hình dự phòng** cho chương trình thiếu lịch sử: dự báo `cutoff_rank` từ mặt bằng năm trước của trường, ngành, nhóm
   ngành (các đặc trưng `school_*_lag1`, `major_*_lag1`, `group_*_lag1` đã có trong Gold), cùng thuộc tính chương trình năm
   trước. Mục tiêu học là mức (không có `prog_prior` để làm mốc).
2. **Trộn theo số năm có nhãn** $n \in \{0, 1, 2, \dots\}$: $\hat\mu = \alpha(n)\,\hat\mu_{\text{chính}} + (1 - \alpha(n))\,
   \hat\mu_{\text{dự phòng}}$; $n = 0$ chỉ dùng dự phòng. Vì $n$ chỉ có vài giá trị, thay hàm logistic bằng một trọng số cho mỗi
   $n$, chọn trên năm phát triển.
3. **Độ bất định riêng.** $\sigma$ của nhóm dự phòng ước lượng riêng (CQR trên phần dư của chính nhóm đó), vì sai số lớn hơn
   nhiều so với chương trình có lịch sử.

**Kiểm chứng.**
- **Cold start giả lập** trên năm phát triển: lấy chương trình đang trong phạm vi, che lịch sử riêng của nó, dự báo bằng mô
  hình dự phòng; so với mốc đơn giản (trung vị `cutoff_rank` năm trước của trường) bằng RMSE và gain có CI bootstrap theo trường.
- Theo `dasgupta2026`, không chỉ xem chỉ số gộp: kiểm tra độ phân tán của dự báo trong nhóm để chắc mô hình không trả cùng một
  giá trị cho mọi chương trình mới.
- Báo cáo riêng cho nhóm ngoài phạm vi ở holdout: RMSE, độ bao phủ khoảng 80%.
- Nếu áp dụng: quyết định mới ở mục 9.1, cập nhật phạm vi (đặc tả 5.0), API (cờ "dự báo dự phòng") và giao diện.

## 8. Phương pháp kiểm nghiệm đặc trưng phụ thuộc bối cảnh (#2, #3, #23)

*Phần thực trạng và đề xuất dưới đây viết trước khi cài đặt (số của bản 5.2, lịch sử). Kết quả cài đặt ở cuối mục.*

**Thực trạng** (đặc tả mục 5.5, 6.2; [feature_analysis.json](../../reports/feature_analysis.json),
[evaluation.json](../../reports/evaluation.json)).
- *Thêm một* đo so với nền {`prog_prior`} có RMSE 0,1834, **kém mô hình rỗng** (0,1751) vì `prog_prior` dùng làm đặc trưng gây
  hại (−0,0083). Gain của mọi đặc trưng vì vậy được đo so với một mô hình đã học theo nhiễu.
- *Bỏ một* đo trong toàn bể 38 đặc trưng, gồm 24 đặc trưng gây hại và nhiều cặp trùng thông tin (Spearman > 0,9, ví dụ
  `school_mean_lag1`–`school_median_lag1` 0,978). Bỏ một đặc trưng thì đặc trưng trùng với nó bù lại, nên gain ≈ 0; còn gain
  dương có thể là thông tin riêng, hoặc chỉ là bù nhiễu của các đặc trưng gây hại khác.
- Cả 6 đặc trưng "đóng góp riêng" có *thêm một* âm (#3), và bước chọn tiến dần không nhận đặc trưng nào trong số đó: nhãn
  không mang sang được bối cảnh của mô hình thật.
- Danh sách ứng viên (7/38) quyết định bước chọn tiến dần được thử những gì. Nếu nhãn sai, đặc trưng tốt bị loại mà không bao
  giờ được thử lại.
- CI bootstrap chỉ bốc lại trường trên dự báo đã có, không gồm độ dao động khi huấn luyện lại (seed). 38 × 2 khoảng 95% không
  hiệu chỉnh cho nhiều phép so sánh.

**Căn cứ từ tài liệu tham khảo.** `dasgupta2026` dùng **độ quan trọng có điều kiện** (hoán vị trong nhóm theo biến điều kiện;
Strobl và cộng sự 2008, bài trích dẫn) chính vì độ quan trọng thông thường sai lệch khi các biến tương quan: độ quan trọng của
`qs_rank` giảm mạnh khi điều kiện theo `guardian_rank`. Đây cùng hiện tượng với *bỏ một* bị che trong bể của đề tài. Bốn bài
không đề xuất *thêm một / bỏ một*; khung lý thuyết (liên quan mạnh, yếu; wrapper) nằm ở tài liệu ngoài thư mục (xem
[docs/references/CLAUDE.md](../references/CLAUDE.md), mục 5.1). Hai nguồn gần nhất: Beck và cộng sự (2025, Applied
Intelligence) yêu cầu so với dự báo ngây thơ, căn cứ cho việc bắt đầu từ mô hình rỗng và báo cáo so với lag-1; Bosschieter và
cộng sự (2026, Scientific Reports) cho thấy đặc trưng tương quan che nhau khi đo riêng, căn cứ cho *bỏ một theo nhóm*.

**Đề xuất** (theo thứ tự ưu tiên):
1. **Chọn tiến dần trên toàn bể, bắt đầu từ mô hình rỗng** ($\hat f$ = hằng, tức lag-1 + mức thay đổi trung bình), và cho cả 38
   đặc trưng kể cả `prog_prior` làm ứng viên. Bốn nhãn chỉ còn vai trò mô tả, không lọc ứng viên. Đây là phép thử dứt khoát:
   nếu tập chọn được trùng tập hiện tại, bộ lọc không gây hại. Mục 6 đã thử một biến thể (bắt đầu từ lag-1 thuần,
   $\hat f = 0$) và không nhận đặc trưng nào; cần ghi rõ biến thể đó thử trên những ứng viên nào.
2. ***Bỏ một* theo nhóm**: gom các đặc trưng có |Spearman| > 0,9 thành nhóm, bỏ cả nhóm một lần. Gain của nhóm không bị che
   bởi đặc trưng trùng, tương tự ý của độ quan trọng có điều kiện.
3. ***Thêm một* so với mô hình rỗng** thay cho nền {`prog_prior`}, để gain đo đúng phần cải thiện so với mốc có ý nghĩa.
4. **Độ bất định có cả huấn luyện lại**: với vòng cuối của chọn tiến dần (gain sát 0), lặp lại với các bộ seed khác và chỉ nhận
   khi cận dưới CI dương ở mọi lần lặp.

**Chi phí.** Mỗi vòng của đề xuất 1 cần 38 mô hình × 5 năm × 5 seed. Lần kiểm nghiệm của bản 5.2 chạy 1.925 lần huấn luyện trong
779 giây (số lịch sử, không còn trong `reports/`), nên mỗi vòng khoảng 6–7 phút.

**Kiểm chứng.** Chạy trên năm phát triển, không chạm holdout. So tập chọn được và RMSE với tập của bản 5.2 {`prog_prior`,
`cutoff_floor_lag1`}. Nếu khác, ghi quyết định mới ở mục 9.1, chạy lại `python -m admission_core train` và đồng bộ đặc tả, báo cáo, slide.

**Kết quả cài đặt (bản 5.3, D20).** Cả bốn đề xuất đã cài đặt (`ConstantChange`, `forward_feature_selection`,
`model.selection_check_seeds`, `group_drop` trong `feature-analysis.ipynb`; các tên này đã bỏ ở bản 5.4). Số dưới đây là
**số lịch sử**: `reports/` hiện tại đã được sinh lại theo bản 5.5. Holdout của bản 5.3 kiểm lại được từ bản phát hành
`20261215-002537-d2148d` (`metadata.json`, `holdout_summary`).
- Tập chọn được **khác** tập của bản 5.2: {`block_population_ratio`}, đặc trưng mà bộ lọc cũ đã loại. Trên năm phát triển:
  0,1647, hơn mô hình rỗng 0,0104 [0,0064; 0,0142] và hơn lag-1 0,0046 [0,0012; 0,0079]; hai bộ seed kiểm tra cho cùng kết quả.
  Vậy bộ lọc cũ **có** loại nhầm (#23 được xác nhận).
- *Bỏ một theo nhóm*: không nhóm nào có ích khi bỏ cả nhóm, nên *bỏ một* gần 0 không phải do bị che.
- Nhưng trên holdout, mô hình kém lag-1: 0,1886 so với 0,1617, −0,0269 [−0,0307; −0,0225], gần hết do năm 2025. Mức lợi trên
  năm phát triển cũng đổi dấu giữa các năm (2020 +0,0363, 2022 −0,0291). Nguyên nhân: `block_population_ratio` là đặc trưng
  theo năm, còn CI bootstrap chỉ lấy mẫu theo trường (#24). Đề xuất 4 (kiểm tra lại với seed khác) không phát hiện được vấn đề
  này vì nó đo dao động khi huấn luyện, không đo dao động giữa các năm.
- **Việc còn lại (chưa làm, ghi là hạn chế):** thêm điều kiện ổn định theo năm khi nhận đặc trưng (ví dụ mức lợi không âm ở đa
  số năm phát triển, hoặc bootstrap theo năm × trường). Điều kiện này được đề xuất sau khi đã thấy holdout bản 5.3, nên nếu
  áp dụng phải ghi rõ holdout không còn độc lập.

**Thay đổi ở bản 5.4 (D21).** Sau bản 5.3, phần mô tả đặc trưng vẫn trình bày *thêm một* (so với mô hình rỗng) và *bỏ một*
(so với mô hình đủ), trong khi quyết định do chọn tiến dần đưa ra: ba mốc khác nhau cho cùng một câu hỏi. Bản 5.4 gom mọi quyết
định (đặc trưng, siêu tham số, phân phối) vào một quy tắc nhận chung, xuất phát từ lag-1 thay mô hình rỗng; bỏ bốn nhãn,
*thêm một*, *bỏ một*, *bỏ một theo nhóm*; thay *bỏ một theo nhóm* bằng ứng viên khối trong chính bước chọn. Đề xuất 1 và 4 còn
nguyên ý; đề xuất 2 và 3 không còn áp dụng. Kết quả: tập vẫn là {`block_population_ratio`}; lưới siêu tham số không được nhận;
holdout RMSE 0,1930 so với lag-1 0,1617 (đặc tả mục 6). Việc còn lại ở trên (ổn định theo năm, #24) không đổi.

**Thay đổi ở bản 5.5 (D23).** Điều kiện ổn định theo năm được cài bằng **bootstrap hai chiều theo trường × năm** thay cho
một điều kiện riêng: CI của `block_population_ratio` thành [−0,0168; 0,0254], không ứng viên nào được nhận, bản phát hành là
mốc lag-1 cộng phân phối logit/residual. Đề xuất này được viết sau khi đã thấy holdout bản 5.3–5.4, nên holdout không còn độc
lập (đặc tả mục 6.5, 8.4).

## 9. Năm có cú sốc (#4, #13)

**Thực trạng.** Năm 2025 có điểm gãy (tỷ lệ thí sinh A02 2025/2024 là 0,017, D07 là 0,077) và là năm cuối có nhãn, nằm trong
holdout (#4). Khoảng 80% thiếu bao phủ ở năm có cú sốc (bản 5.5: 2020 là 0,718, 2025 là 0,580) (#13) *(minh chứng:
[feature_analysis.json](../../reports/feature_analysis.json), [evaluation.json](../../reports/evaluation.json))*.

**Căn cứ từ tài liệu tham khảo.** `phung2026` đánh giá độ bền bằng **kịch bản sốc**: giảm 15% số hồ sơ, dịch chuyển phổ điểm,
và cả hai; báo cáo mức suy giảm của từng chỉ số. Bài cũng nêu hạn chế "chỉ một năm kiểm tra", giống holdout hai năm của đề tài.

**Đề xuất.**
1. **Báo cáo tách năm sốc** (2020, 2025) khỏi năm thường trong mọi bảng đánh giá: RMSE, gain so với lag-1, độ bao phủ.
2. **Kịch bản dịch chuyển phổ điểm**: trên năm phát triển, cộng một độ lệch vào các đặc trưng phổ điểm (`score_prior`,
   `score_prior_delta`) bằng mức thay đổi lớn nhất đã thấy giữa hai năm, rồi đo độ bao phủ và RMSE. Kết quả cho biết khoảng 80%
   cần nới bao nhiêu khi có dấu hiệu đổi chương trình thi.
3. Nếu độ bao phủ năm sốc vẫn thấp: thử CQR có trọng số theo năm (năm gần nặng hơn) hoặc nới $\sigma$ khi phổ điểm năm nay lệch
   xa năm trước; ghi quyết định ở mục 9.1.

**Kiểm chứng.** Chỉ dùng năm phát triển để chọn cách nới; holdout chỉ báo cáo.

**Kết quả (bản 5.5).** Đề xuất 1 đã làm: năm sốc (2020, 2025) có RMSE 0,1773 và độ bao phủ 0,638, năm thường (2021–2024)
0,1610 và 0,825 *(minh chứng: [spec_verification.json](../../reports/spec_verification.json), mục 6.7; đặc tả mục 6.7)*. Đề xuất 2–3 chưa làm: cần một đặc trưng phổ điểm được nhận
vào mô hình, mà ở bản 5.5 không đặc trưng nào qua quy tắc chung.
