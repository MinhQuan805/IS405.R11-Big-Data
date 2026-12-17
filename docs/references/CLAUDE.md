# Tài liệu tham khảo của dự án: tóm tắt và ánh xạ

Thư mục này chứa bản văn bản của bốn bài báo trong [references.bib](../report/references.bib). Tệp này tóm tắt từng bài và
chỉ rõ nội dung nào của đề tài liên quan tới bài nào, để trích dẫn đúng và không gán cho bài báo điều nó không nói.

## 0. Quy ước

- **Đọc tệp:** bốn tệp `.md` được lưu ở mã **UTF-16**, và một phần ký tự đặc biệt (dấu gạch, dấu nháy, ký hiệu toán) đã bị lỗi
  mã hóa từ trước, ví dụ `ΓÇô` là dấu `–`. Muốn đọc hay tìm kiếm thì chuyển sang UTF-8 ra thư mục tạm, ví dụ
  `iconv -f UTF-16 -t UTF-8 phung2026.md > <tạm>/phung2026.md`. Không sửa tệp gốc.
- **Khóa BibTeX** trùng tên tệp: `phung2026`, `sharma2026`, `dasgupta2026`, `civan2026`.
- **Chủ dự án chọn nguồn.** Không tự thêm mục vào `references.bib`. Các nguồn khác nhắc ở tệp này (ví dụ tài liệu mà bốn bài
  trích dẫn) chỉ là gợi ý; chúng chưa có trong `references.bib` và chưa được đọc bản gốc.
- **Slide không `\cite`** (CLAUDE.md gốc, mục 4); chỉ báo cáo trích dẫn.

## 1. Tổng quan

| Khóa | Loại bài | Bối cảnh, dữ liệu | Bài toán | Phương pháp chính | Cách đánh giá |
| --- | --- | --- | --- | --- | --- |
| `phung2026` | Tạp chí (Telematics and Informatics Reports 23, 100352) | Việt Nam, ICTU (Đại học Thái Nguyên), 14 chương trình tuyển sinh liên tục 2021–2025, 56 chương trình-năm huấn luyện, 14 kiểm tra | **Phía nhà trường**: quyết định chỉ tiêu và điểm chuẩn | Dự báo (cây tăng cường, GMM cho phổ điểm) rồi tối ưu nguyên hỗn hợp (MIQP) với phạt biến động điểm chuẩn; cuốn chiếu theo năm | Huấn luyện 2021–2024, kiểm tra nghiêm ngặt 2025; fill-rate, biến động điểm chuẩn, số lần vượt chỉ tiêu; ablation, kịch bản sốc |
| `sharma2026` | Tạp chí (Int. J. Inf. Technol.) | Ấn Độ (Delhi-NCR), 14.319 hồ sơ ứng viên, 43 thuộc tính từ hệ thống quản lý ứng viên (LMS) | Ứng viên có **nhập học** hay không | Stacking (ExtraTrees, LightGBM, SVM, KNN, GNB) với MLP làm meta; SMOTE; chọn đặc trưng bằng độ quan trọng ExtraTrees + ANOVA | Chia ngẫu nhiên phân tầng 80:20, GridSearch 5-fold; Accuracy 85%, AUC 0,94 |
| `dasgupta2026` | Hội nghị (ICARAI 2026) | Anh, khoảng 8.000 hồ sơ qua công ty tư vấn du học, 156 trường | Hồ sơ có được trường **gửi thư mời** hay không | XGBoost cho trường nhiều dữ liệu, hệ suy diễn mờ Takagi–Sugeno cho trường ít dữ liệu, trộn theo số hồ sơ lịch sử | Chia ngẫu nhiên 70/30; AUC 0,877; phân rã Brier; phân tích độ nhạy tham số trộn; kiểm tra công bằng theo quốc tịch |
| `civan2026` | Tổng quan phạm vi (Assessment in Education) | 25 nghiên cứu 2020–2026 (673 bản ghi sàng lọc theo PRISMA) | Cách AI được dùng và được hiểu trong tuyển sinh đại học | Phân tích mô tả và phân tích chủ đề phản tư | Không có mô hình; tổng hợp định tính |

## 2. Tóm tắt từng bài

### 2.1 `phung2026`: khung dự báo–tối ưu cho tuyển sinh

- **Ý chính.** Độ chính xác dự báo không đủ; giá trị nằm ở quyết định cuối cùng (chỉ tiêu, điểm chuẩn) thỏa ràng buộc và ổn
  định qua các năm ("predict-then-optimize", phân tích chỉ định).
- **Mô hình hóa.** Đơn vị quyết định là cặp (chương trình, năm). Với hàm phân phối tích lũy điểm $F_{p,t}$ và số hồ sơ
  $D_{p,t}$, số ứng viên đạt điểm chuẩn $s$ là $D_{p,t}(1 - F_{p,t}(s))$; nhân với tỷ lệ nhập học $y_{p,t}(s)$ ra số nhập học kỳ
  vọng. Điểm chuẩn chọn trong một **lưới rời rạc** các mức được công nhận. Hàm mục tiêu phạt bình phương lệch chỉ tiêu và
  **bình phương thay đổi điểm chuẩn so với năm trước** (trọng số $\lambda$).
- **Dự báo.** Cây tăng cường cho số hồ sơ và tỷ lệ nhập học; GMM cho phổ điểm mỗi chương trình-năm, số thành phần chọn theo
  BIC (tối đa 5). Siêu tham số chọn bằng **rolling-origin cross-validation**. Độ bất định biểu diễn bằng phân phối phần dư và
  khoảng theo phân vị.
- **Dữ liệu và kiểm định.** Bỏ các chương trình mở sau 2021 hoặc tuyển không liên tục vì thiếu lịch sử. Năm 2025 chỉ dùng để
  kiểm tra, không dùng cho huấn luyện, chọn tham số hay hiệu chỉnh.
- **Kết quả (2025).** Fill-rate 96,8% so với 93,1% (heuristic) và 95,4% (baseline); biến động điểm chuẩn 0,96 so với 1,57 và 1,18
  điểm; vượt chỉ tiêu 2 so với 7 và 3 lần. Bỏ thành phần ổn định thì fill-rate tăng nhẹ nhưng biến động tăng. Kịch bản sốc
  (số hồ sơ −15%, phổ điểm dịch chuyển) làm fill-rate giảm còn 90,6–93,1%.
- **Lưu trữ để tái lập.** Ghi phiên bản dữ liệu, cấu hình, **seed**, tham số solver, kết quả từng chu kỳ.
- **Hạn chế tự nêu.** Một trường, 14 chương trình, **chỉ một năm kiểm tra**; chưa thử chương trình mới (cold start); phụ thuộc
  hành vi lịch sử, không lường được thay đổi chính sách đột ngột.

### 2.2 `sharma2026`: dự báo nhập học bằng stacking

- **Bài toán.** Phân loại nhị phân "nhập học / bỏ" trên hồ sơ ứng viên của một trường, dữ liệu từ hệ thống quản lý ứng viên
  (phương thức thanh toán, mã ưu đãi, kênh truy cập, tỷ lệ hoàn thành hồ sơ...).
- **Phương pháp.** Điền khuyết bằng trung bình, mã hóa nhãn, chuẩn hóa; SMOTE cho lớp thiểu số; chọn đặc trưng hai bước
  (độ quan trọng ExtraTrees, rồi mở rộng đa thức + kiểm định F của ANOVA giữ 30 biến); stacking 5 mô hình cơ sở + MLP.
- **Kiểm định.** Chia **ngẫu nhiên** phân tầng 80:20, GridSearch với Stratified 5-fold; không có kiểm định theo thời gian.
- **Kết quả.** Accuracy 85%, F1 85%, AUC 0,94.
- **Phân tầng xác suất.** Xếp ứng viên theo xác suất: **≥ 80%** ưu tiên cao, **50–79%** theo dõi có mục tiêu, **< 50%** theo dõi
  thụ động. Các ngưỡng này được đặt sẵn, bài không kiểm định chúng.

### 2.3 `dasgupta2026`: lai học máy và suy diễn mờ

- **Vấn đề dữ liệu.** Phân bố hồ sơ theo trường lệch mạnh: 132/156 trường (85%) có dưới 100 hồ sơ, chỉ 5 trường trên 300.
- **Sụp đổ ở vùng thưa.** Với trường có dưới 50 hồ sơ, XGBoost cho xác suất gần như hằng (trung bình 0,072, độ lệch chuẩn
  0,127) và kém cả dự báo theo lớp đa số; với 50–100 hồ sơ, độ lệch chuẩn chỉ 0,001. Bài lập luận rằng khi dự báo gần như hằng,
  **AUC và độ chính xác gộp không còn ý nghĩa**, nên vùng này phải được đánh giá bằng độ phân tán đầu ra.
- **Giải pháp.** Hệ mờ Takagi–Sugeno dùng 3 đặc trưng mạnh nhất, hàm thuộc học bằng GMM, luật khai phá bằng luật kết hợp. Trộn
  với XGBoost theo trọng số logistic của số hồ sơ lịch sử $n_u$:
  $\alpha(n_u) = 1/(1 + e^{-k(n_u - x_0)})$, $x_0 = 125$, $k = 0{,}0365$, cắt trong $[0{,}1;\ 0{,}85]$.
- **Giải thích mô hình.** Độ quan trọng hoán vị, SHAP, và **độ quan trọng có điều kiện** (hoán vị trong nhóm theo biến điều
  kiện, để không thổi phồng biến tương quan). Ví dụ: độ quan trọng của `qs_rank` giảm mạnh khi điều kiện theo
  `guardian_rank`, tức hai biến xếp hạng **trùng thông tin**.
- **Đánh giá xác suất.** Phân rã Brier thành **độ tin cậy** (reliability, độ lệch hiệu chỉnh) và **độ phân giải** (resolution, khả
  năng phân biệt), theo Murphy (1973). Phân tích độ nhạy cho $x_0$, $k$; kiểm tra công bằng theo 8 quốc tịch.
- **Kiểm định.** Chia 70/30 trên hồ sơ gộp năm năm; bài không nói cách chia, không có kiểm định theo năm.

### 2.4 `civan2026`: tổng quan phạm vi về AI trong tuyển sinh đại học

- **Mô tả.** 25 nghiên cứu, 14 ở Mỹ, **3 ở Việt Nam** (đều là chatbot tư vấn: NEU-chatbot, EduChat, tư vấn bằng LLM + RAG);
  18 định lượng. Không nghiên cứu Việt Nam nào trong tổng quan dự báo điểm chuẩn hay xác suất trúng tuyển.
- **Ba chủ đề.** (1) Nhà trường dùng AI: tư vấn trước tuyển sinh, chọn lọc và đánh giá. (2) Thí sinh dùng AI: bài luận do AI viết,
  LLM làm bài thi tuyển sinh. (3) Công bằng và quản trị.
- **Luận điểm chính.**
  - Mô hình dự báo **mã hóa quyết định trong quá khứ**: biến nào dự báo tốt kết quả cũ thì được mô hình đề cao.
  - **Độ chính xác cao không có nghĩa là công bằng**: tỷ lệ sai có thể chênh giữa các nhóm (ví dụ chênh trên 8 điểm phần trăm).
  - Nhận thức công bằng phụ thuộc cách AI được giới thiệu: thí sinh chấp nhận hơn khi được nói hệ thống chỉ **tư vấn**, không
    quyết định.
  - Minh bạch cho nhà trường không tự động là minh bạch cho thí sinh; cần nói rõ AI làm gì, dùng dữ liệu gì.

## 3. Ánh xạ sang đề tài

"Cùng hướng" nghĩa là bài làm điều tương tự; "khác" nghĩa là đề tài chọn khác và có lý do; "đối chứng" nghĩa là bài cho thấy
một rủi ro mà đề tài đã tránh hoặc cần tránh.

| Nội dung của đề tài | Bài | Quan hệ | Ghi chú dùng khi trích dẫn |
| --- | --- | --- | --- |
| Khoảng trống 1: mô hình dựa vào dữ liệu nội bộ, không công khai (báo cáo Introduction; slide "Khoảng trống nghiên cứu") | `phung2026`, `sharma2026`, `dasgupta2026` | Đúng | `phung2026` dùng chỉ tiêu, số hồ sơ, tỷ lệ nhập học; `sharma2026` dùng hồ sơ ứng viên trong hệ thống của trường; `dasgupta2026` dùng hồ sơ của công ty tư vấn. Không nên nói cả ba đều dùng "chỉ tiêu và số hồ sơ" |
| Khoảng trống 2: thiếu nghiên cứu sát bối cảnh Việt Nam | `civan2026` | Đúng | 3/25 nghiên cứu ở Việt Nam và đều là chatbot. `phung2026` là nghiên cứu Việt Nam nhưng nằm ngoài tổng quan và giải bài toán phía nhà trường |
| Bài toán phía **thí sinh** (xác suất trúng tuyển của một thí sinh vào một chương trình) | `phung2026` | Khác | `phung2026` quyết định điểm chuẩn cho trường; đề tài dự báo điểm chuẩn cho thí sinh |
| Đơn vị chương trình-năm; phổ điểm và phân vị $\text{rank} = 1 - \widehat{\text{CDF}}$ (đặc tả 5.1, 5.2) | `phung2026` | Cùng hướng | `phung2026` cũng tính số ứng viên vượt điểm chuẩn qua $1 - F(s)$ của phổ điểm |
| Điểm chuẩn nằm trên lưới rời rạc; ngưỡng sàn tròn, `cutoff_floor_lag1` (đặc tả 5.2) | `phung2026` | Cùng hướng | `phung2026` mô hình hóa điểm chuẩn là lựa chọn trong tập mức được công nhận. Bài không nói về ngưỡng sàn |
| Quán tính, mốc lag-1, học phần thay đổi so với năm trước (D19) | `phung2026` | Cùng hướng | Mốc "heuristic" của bài là điểm chuẩn theo lịch sử + điều chỉnh dần; hàm mục tiêu phạt thay đổi so với năm trước |
| Cửa sổ mở rộng, holdout theo thời gian, không dùng năm kiểm tra cho mọi bước chọn (đặc tả 6.1) | `phung2026` / `sharma2026`, `dasgupta2026` | Cùng hướng / đối chứng | `phung2026` dùng rolling-origin và một năm kiểm tra nghiêm ngặt; hai bài kia giữ lại một phần hồ sơ (20%, 30%), không kiểm định theo năm, đúng kiểu đặc tả 6.1 cho thấy lạc quan 32% |
| Phạm vi mô hình bỏ chương trình thiếu lịch sử (D13, #11, #18) | `phung2026`, `dasgupta2026` | Cùng hướng / phương án | `phung2026` cũng bỏ chương trình mới; `dasgupta2026` cho phương án trộn theo lượng lịch sử (side-problem-plan mục 7) |
| Chọn đặc trưng bằng gain RMSE ngoài mẫu (đặc tả 5.5, 6.2) | `sharma2026`, `dasgupta2026` | Khác | Hai bài chọn bằng độ quan trọng, ANOVA, SHAP trên dữ liệu chia không theo thời gian. Không bài nào dùng *thêm một / bỏ một* |
| Đặc trưng trùng lặp, *bỏ một* bị che (#3, #23) | `dasgupta2026` | Cùng hướng | Độ quan trọng có điều kiện cho thấy hai biến xếp hạng trùng thông tin (side-problem-plan mục 8) |
| Phân phối dự báo, khoảng tin cậy, xác suất | `phung2026`, `dasgupta2026` | Cùng hướng | `phung2026` dùng khoảng theo phân vị của phần dư; `dasgupta2026` báo cáo xác suất có hiệu chỉnh. Không bài nào dùng CQR |
| Hậu kiểm xác suất, Brier, lưới (#14, D25) | `dasgupta2026` | Phương án | Phân rã Brier (đã áp dụng ở bản 5.5); chỉ số gộp vô nghĩa ở vùng dự báo gần hằng (side-problem-plan mục 3) |
| Ngưỡng phân tầng (#16; bản 5.5: 0,91 / 0,31, D24) | `sharma2026`, `civan2026` | Đối chứng | `sharma2026` dùng đúng 80% / 50% mà không kiểm định (đề tài đã bỏ 0,8 / 0,5); `civan2026`: tên tầng và cách giới thiệu ảnh hưởng niềm tin (side-problem-plan mục 1) |
| RMSE và MAE ngược nhau; bỏ cổng chất lượng (#12, D18) | `phung2026` | Cùng hướng | Giá trị đánh giá bằng kết quả quyết định, không chỉ chỉ số dự báo |
| Năm có cú sốc, bao phủ CQR (#4, #13) | `phung2026` | Phương án | Phân tích kịch bản sốc (side-problem-plan mục 9) |
| Lưu seed, phiên bản dữ liệu, metadata bản phát hành; lịch sử dự báo cho người dùng tự đánh giá (D18) | `phung2026`, `civan2026` | Cùng hướng | Kiểm toán được, minh bạch cho người dùng cuối |
| Hạn chế: không có dữ liệu đỗ/trượt thật, sai số theo nhóm | `civan2026` | Cùng hướng | Mô hình học lại quyết định cũ; nên báo cáo sai số theo nhóm (vùng, loại trường) |

## 4. Trích dẫn hiện có trong báo cáo

| Vị trí (`docs/report/main-report/main.tex`) | Khóa | Đánh giá |
| --- | --- | --- |
| Introduction, khoảng trống 1 | `phung2026`, `sharma2026` | Đã sửa (bản tài liệu 14/12/2026): trước ghi cả hai dùng "chỉ tiêu và số hồ sơ"; nay tách: `phung2026` dùng chỉ tiêu, số hồ sơ, `sharma2026` dùng hồ sơ ứng viên nội bộ |
| Introduction, khoảng trống 2 | `civan2026` | Đúng |
| Related Work, Admission prediction | `dasgupta2026`, `sharma2026`, `civan2026`, `phung2026` | Đã sửa: trước ghi các bài "dự báo kết quả của thí sinh hoặc điểm chuẩn của chương trình" và "dùng chỉ tiêu, số hồ sơ"; thực tế `dasgupta2026` dự báo thư mời, `sharma2026` dự báo nhập học, cả hai dùng hồ sơ không công khai |
| Related Work, Models and uncertainty | `sharma2026`, `phung2026` | Thêm (bản 5.7): LightGBM là một mô hình cơ sở của stacking trong `sharma2026`; `phung2026` dự báo số hồ sơ và tỷ lệ nhập học bằng cây tăng cường, biểu diễn độ bất định bằng phân phối phần dư và khoảng theo phân vị. Không bài nào dùng CQR hay dữ liệu tìm kiếm; các câu về CQR, Google Trends, Spark nay chỉ mô tả việc đề tài làm |
| Related Work, câu kết (điểm khác biệt thứ ba) | `phung2026` | Sửa (bản 5.7): trước ghi "xác suất đã hiệu chỉnh thay vì một điểm chuẩn", nhưng `dasgupta2026` cũng báo cáo xác suất hiệu chỉnh; nay ghi đề tài phục vụ thí sinh, còn `phung2026` quyết định điểm chuẩn cho trường |
| Experiments, Step 2 (quy tắc một sai số chuẩn) | — | Bỏ trích dẫn (bản 5.7, theo chủ dự án: chỉ trích khi nội dung thật sự tương đương). `phung2026` dùng một sai số chuẩn để chọn số thành phần GMM theo BIC, không phải chọn siêu tham số trên lưới như đề tài; câu trong báo cáo chỉ mô tả quy tắc của đề tài (`training.py:one_se_best`) |

## 5. Điều bốn bài không hỗ trợ

Không trích dẫn bốn bài này cho các nội dung sau:

- Phương pháp *thêm một / bỏ một* và bốn nhãn kết luận (đặc tả 5.5 đến bản 5.3; bỏ ở bản 5.4, D21): không bài nào đề xuất. Nguồn phù hợp nằm ngoài thư mục
  (lý thuyết liên quan mạnh / yếu của John, Kohavi & Pfleger 1994; wrapper của Kohavi & John 1997; LOCO của Lei và cộng sự
  2018), chủ dự án quyết định có thêm hay không.
- Bootstrap theo cụm, CQR (mã trích Romano và cộng sự 2019, chưa có trong `references.bib`), thang phân vị của điểm chuẩn.
  LightGBM chỉ được hỗ trợ ở mức "là một mô hình cơ sở trong `sharma2026`", không cho tính chất của thư viện.
- Google Trends.

### 5.1. Nguồn ngoài thư mục đề xuất cho phương pháp kiểm nghiệm đặc trưng (#23, side-problem-plan mục 8)

Đã tra trên web 2026-12-14: tên, tác giả, nơi đăng, DOI khớp. Chưa đọc toàn văn. Chưa có trong `references.bib`; chủ dự án
quyết định. Ưu tiên nguồn 2025–2026, nguồn kinh điển làm nền.

| Nguồn | Căn cứ cho |
| --- | --- |
| Beck, Dovern, Vogl (2025). *Mind the naive forecast! A rigorous evaluation of forecasting models for time series with low predictability*. Applied Intelligence 55(6):395. doi:10.1007/s10489-025-06268-w | Phải so mô hình với dự báo ngây thơ (đề tài: lag-1, mô hình rỗng) chứ không chỉ với mô hình phức tạp khác; với chuỗi khó dự báo, ML thường không vượt được dự báo ngây thơ. Căn cứ để chọn tiến dần bắt đầu từ mô hình rỗng và báo cáo so với lag-1 mỗi bước |
| Bosschieter, França, Wolk và cộng sự (2026). *The most important features in generalized additive models might be groups of features*. Scientific Reports. doi:10.1038/s41598-026-43928-4 (arXiv 2506.19937) | Đặc trưng tương quan che nhau khi đo từng cái; cần đo tầm quan trọng theo nhóm. Căn cứ cho *bỏ một theo nhóm* (|Spearman| > 0,9) |
| Kohavi, John (1997). *Wrappers for feature subset selection*. Artificial Intelligence 97:273–324. doi:10.1016/S0004-3702(97)00043-X | Nền: chọn tập đặc trưng bằng sai số ngoài mẫu của chính mô hình (wrapper), không lọc trước bằng thống kê đơn lẻ |
| John, Kohavi, Pfleger (1994). *Irrelevant features and the subset selection problem*. ICML, 121–129 | Nền: liên quan mạnh / yếu; đặc trưng liên quan yếu có *bỏ một* ≈ 0 |
| Guyon, Elisseeff (2003). *An introduction to variable and feature selection*. JMLR 3:1157–1182 | Nền: tương quan với nhãn không đủ để kết luận đặc trưng có ích |
| Tashman (2000). *Out-of-sample tests of forecasting accuracy: an analysis and review*. IJF 16(4):437–450 | Kiểm định ngoài mẫu với gốc lăn (cửa sổ mở rộng theo năm) |
| Field, Welsh (2007). *Bootstrapping clustered data*. JRSS-B 69(3):369–390. doi:10.1111/j.1467-9868.2007.00593.x | Bootstrap theo cụm (trường) |
| Ambroise, McLachlan (2002). *Selection bias in gene extraction…*. PNAS 99(10):6562–6566. doi:10.1073/pnas.102102699 | Chọn đặc trưng rồi đánh giá trên cùng dữ liệu cho kết quả lạc quan; vì vậy holdout 2024–2025 tách khỏi bước chọn |

## 6. Phương pháp rút ra cho các điểm nghi vấn

Chi tiết ở [side-problem-plan.md](../draft/side-problem-plan.md):

| Điểm nghi vấn (đặc tả 9.2) | Mục kế hoạch | Bài làm căn cứ |
| --- | --- | --- |
| #16 Ngưỡng phân tầng | 1 | `sharma2026`, `civan2026`, `dasgupta2026` |
| #14 Lưới hậu kiểm xác suất | 3 | `dasgupta2026` |
| #11, #18 Chương trình mới | 7 | `dasgupta2026`, `phung2026` |
| #2, #3, #23 Phương pháp kiểm nghiệm đặc trưng (đã cài đặt ở bản 5.3, D20; bản 5.4 thay bằng quy tắc quyết định chung, D21) | 8 | `dasgupta2026` |
| #4, #13 Năm có cú sốc | 9 | `phung2026` |
