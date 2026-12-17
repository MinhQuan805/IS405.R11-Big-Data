# Giáo trình: Thuật ngữ và công thức toán học

Tổng hợp các khái niệm toán học, thuật ngữ, và công thức từ bài toán ước lượng xác suất trúng tuyển đại học.

---

## 1. Ký hiệu cơ bản

| Ký hiệu | Ý nghĩa | Ghi chú |
|---------|---------|--------|
| $\text{student}$ | Một thí sinh | Đơn vị quan sát |
| $\text{program}$ | Một chương trình đào tạo | $(school, score\_code)$ |
| $\text{block}$ | Một tổ hợp xét tuyển | A00, D01, ... |
| $\text{subject}$ | Một môn thi | Toán, Văn, Lý, ... |
| $\text{year}$ | Năm tuyển sinh | $\text{year}-1$ = năm trước |
| $\text{month}$ | Tháng trong năm | 1 đến 12 |
| $\text{entity}$ | Thực thể Trends | Trường, ngành, nhóm ngành |

---

## 2. Khái niệm điểm và phân vị

### 2.1 Điểm thí sinh

**Định nghĩa**: Tổng điểm ba môn của tổ hợp
$$\text{score}_{\text{student},\text{block},\text{year}} = \sum_{\text{subject} \in \text{block}} \text{subject\_score}_{\text{student},\text{subject}}$$

**Tính chất**: 
- Thang điểm: $[0, 30]$
- Chỉ tính khi thí sinh có đủ 3 môn của tổ hợp
- Điểm môn: $[0, 10]$

---

### 2.2 Phân phối tích lũy thực nghiệm (Empirical CDF)

**Định nghĩa**: Tỷ lệ sinh viên có điểm ≤ một mức nào đó

$$\boxed{\widehat{\text{CDF}}_{\text{block},\text{year}}(\text{score\_value}) = \frac{1}{\text{total\_candidates}} \sum_{\text{student}} \mathbb{1}\left(\text{score}_{\text{student},\text{block},\text{year}} \le \text{score\_value}\right)}$$

**Giải thích**:
- Đếm bao nhiêu sinh viên có `score ≤ score_value`
- Chia cho tổng số sinh viên
- Kết quả: xác suất một sinh viên ngẫu nhiên có điểm ≤ mức đó

**Ví dụ**: Nếu 60/100 sinh viên có điểm ≤ 24,0 → CDF(24,0) = 0,6

---

### 2.3 Hạng (Rank) - Phân vị từ trên

**Vấn đề với công thức sai**:
```
rank = 1 - CDF(score_value)
     = P(score > score_value)
     → Bỏ mất sinh viên có score = score_value!
```

**Công thức đúng** (dùng giới hạn trái):
$$\boxed{\text{rank}_{\text{block},\text{year}}(\text{score\_value}) = 1 - \widehat{\text{CDF}}_{\text{block},\text{year}}(\text{score\_value}^-)}$$

Trong đó:
$$\widehat{\text{CDF}}(\text{score\_value}^-) = \frac{1}{\text{total\_candidates}} \sum_{\text{student}} \mathbb{1}(\text{score} < \text{score\_value})$$

**Ý nghĩa**: Tỷ lệ sinh viên có điểm **≥** mức chuẩn (bao gồm cả người = chuẩn)

**Ví dụ**: 
- CDF(24,0⁻) = 4/10 = 0,4 (4 sinh viên < 24,0)
- rank(24,0) = 1 - 0,4 = 0,6 (60% có ≥ 24,0, bao gồm 2 sinh viên = 24,0) ✓

---

### 2.4 Phân vị sinh viên

**Định nghĩa**: Tỷ lệ sinh viên có điểm ≥ điểm của thí sinh
$$\text{student\_rank}_{\text{student},\text{block},\text{year}} = \text{rank}_{\text{block},\text{year}}(\text{score}_{\text{student},\text{block},\text{year}})$$

**Giải thích**: Nếu sinh viên A có phân vị 0,8 → 80% sinh viên có điểm ≤ của A → A ở top 20%

---

### 2.5 Phân vị điểm chuẩn (Nhãn)

**Trường hợp 1 đòng, 1 tổ hợp**:
$$\text{cutoff\_rank} = \text{rank}_{\text{block},\text{year}}(\text{cutoff}_{\text{cutoff\_row}})$$

**Trường hợp nhiều dòng/tổ hợp**:
$$\boxed{\text{cutoff\_rank}_{\text{program},\text{year}} = \frac{1}{|\text{CutoffPairs}|} \sum_{(\text{row}, \text{block}) \in \text{CutoffPairs}} \text{rank}_{\text{block},\text{year}}(\text{cutoff}_{\text{row}})}$$

**Ý nghĩa**: Trung bình phân vị trên tất cả cặp (dòng điểm chuẩn, tổ hợp)

---

## 3. Đặc trưng từ phổ điểm

### 3.1 Score prior - Độ khó đề

**Công thức**:
$$\text{score\_prior} = \frac{1}{|\text{Blocks}_{\text{program}}|} \sum_{\text{block}} \text{rank}_{\text{block},\text{year}}(\text{cutoff\_lag1})$$

**Ý nghĩa**: Nếu giữ nguyên điểm chuẩn năm ngoái, thì năm nay lấy top bao nhiêu %?

**Giải thích**:
- Cao (0,2) → Đề dễ hơn → Điểm chuẩn sẽ ↑ (để giữ tỷ lệ đỗ)
- Thấp (0,05) → Đề khó hơn → Điểm chuẩn sẽ ↓

---

### 3.2 Score density at prior - Mật độ thí sinh

**Công thức**:
$$\text{score\_density\_at\_prior} = \frac{1}{|\text{Blocks}|} \sum_{\text{block}} \left[\text{rank}(\text{cutoff\_lag1} - 0.5) - \text{rank}(\text{cutoff\_lag1} + 0.5)\right]$$

**Ý nghĩa**: Bao nhiêu % sinh viên nằm trong cửa sổ ±0,5 quanh điểm chuẩn?

**Giải thích**:
- Cao (0,3+) → Vùng dày → Phân vị nhạy cảm với thay đổi nhỏ
- Thấp (0,05) → Vùng thưa → Phân vị ổn định

---

### 3.3 Block population ratio - Thay đổi quần thể

**Công thức**:
$$\text{block\_population\_ratio} = \frac{1}{|\text{Blocks}|} \sum_{\text{block}} \ln\frac{\text{total\_candidates}_{\text{block},\text{year}}}{\text{total\_candidates}_{\text{block},\text{year}-1}}$$

**Ý nghĩa**: Tổng quần thể sinh viên tổ hợp thay đổi thế nào so với năm trước?

**Giải thích**:
- (+) → Quần thể tăng → Phân vị "loãng" ra
- (-) → Quần thể giảm → Phân vị "tập trung" lại
- Dùng ln để cân bằng: tăng 2x và giảm 1/2x cách 0 bằng nhau

---

## 4. Chuỗi thời gian - Google Trends

### 4.1 Quan sát và ẩn

**Công thức quan hệ**:
$$\text{interest}_{\text{entity},\text{month}} = \text{scale}_{\text{entity}} \cdot \text{true\_interest}_{\text{entity},\text{month}}$$

**Vấn đề**: 
- Google chuẩn hóa mỗi lần thu thập về [0, 100] theo đỉnh
- Mức tuyệt đối không so sánh được giữa các thực thể
- $\text{scale}_{\text{entity}}$ chưa biết

---

### 4.2 Tổng cửa sổ nowcasting

**Định nghĩa**: Nowcasting = "bây giờ" (không phải dự báo)
$$\text{window\_sum}_{\text{entity},\text{year}} = \sum_{\text{month}=1}^{6} \text{interest}_{\text{entity},\text{month}}$$

**Thời điểm**: Tháng 1-6 (cửa sổ kết thúc trước kỳ thi và ngày công bố điểm chuẩn, theo `config/pipeline.yaml`)

---

### 4.3 Tăng trưởng cùng kỳ (Year-over-Year)

**Công thức cơ bản** (không smooth):
$$\text{yoy} = \ln\frac{\text{window\_sum}_{\text{year}}}{\text{window\_sum}_{\text{year}-1}}$$

**Vấn đề**: Nếu $\text{window\_sum}_{\text{year}-1} = 0$ → không xác định

**Công thức với smoothing**:
$$\text{yoy} = \ln\frac{\text{window\_sum}_{\text{year}} + s}{\text{window\_sum}_{\text{year}-1} + s}$$

với $s = \text{smoothing} > 0$

**Ưu điểm ln**:
- Tăng gấp đôi: ln(2) ≈ +0,69
- Giảm nửa: ln(0,5) ≈ -0,69
- Cân bằng: âm/dương đối xứng

---

## 5. Lý thuyết thống kê kiểm định

### 5.1 Tương quan hạng (Spearman)

**Định nghĩa**: Tương quan giữa thứ hạng hai biến, thay vì giá trị thô

$$\rho_{\text{Spearman}} = \frac{\text{Cov}(\text{rank}(X), \text{rank}(Y))}{\text{std}(\text{rank}(X)) \cdot \text{std}(\text{rank}(Y))}$$

**Thang**:
- -1 (đảo chiều hoàn toàn) → 0 (không liên quan) → 1 (cùng chiều hoàn toàn)

---

### 5.1a Spearman với nhãn

**Định nghĩa**: Tương quan giữa đặc trưng và `cutoff_rank` (nhãn thực tế)

$$\rho_{\text{Spearman}} = \text{tương quan hạng}(\text{feature}, \text{cutoff\_rank})$$

**Ý nghĩa**: Feature này **đơn lẻ** có liên quan mạnh với nhãn bao nhiêu?

**Giải thích**:
- **Cao** (0,8+): Feature tốt, tương quan mạnh với nhãn
- **Trung bình** (0,3-0,7): Có liên quan nhưng không mạnh
- **Thấp** (<0,2): Hầu như không liên quan
- **Âm** (-0,8): Đảo chiều - khi feature tăng, nhãn giảm

**Ví dụ** (số thật, năm phát triển; *minh chứng:* `reports/feature_analysis.json`, `features`):
| Feature | Spearman với nhãn | Giải thích |
|---------|----------|-----------|
| `score_prior` | 0,890 | Rất mạnh |
| `prog_prior` | 0,881 | Rất mạnh (quán tính năm trước) |
| `cutoff_lag1` | −0,824 | Mạnh, âm: điểm thô năm trước cao thì phân vị (top %) nhỏ |
| `score_density_at_prior` | −0,199 | Yếu, âm |

---

### 5.1b Spearman với phần dư

**Định nghĩa**: Tương quan giữa đặc trưng và **phần lag-1 chưa giải thích**

$$\text{phần dư} = \text{cutoff\_rank} - \text{prog\_prior}$$

$$\rho_{\text{Spearman}} = \text{tương quan hạng}(\text{feature}, \text{phần dư})$$

Phần dư chính là mục tiêu mà mô hình học ($\hat f$, D19). Spearman với phần dư cho biết đặc trưng có liên quan tới phần thay
đổi so với năm trước hay không.

**So sánh với Spearman với nhãn** (số thật; cột cuối là Gain vòng 1 của bước chọn đặc trưng, mục 6.3 dưới đây):

| Feature | Spearman nhãn | Spearman phần dư | Gain vòng 1 [CI 95%] |
|---------|---------------|------------------|----------|
| `score_prior` | 0,890 | 0,035 | −0,0317 [−0,0612; −0,0016] |
| `score_prior_delta` | 0,107 | 0,319 | −0,0064 [−0,0281; 0,0174] |
| `block_population_ratio` | −0,045 | −0,358 | +0,0046 [−0,0168; 0,0254] |

*Minh chứng:* `reports/feature_analysis.json` (`features`); `reports/evaluation.json` (`feature_selection.steps[1].candidates`).

---

### 5.1c Spearman chỉ dùng để mô tả, không dùng để chọn

Bảng trên cho thấy tương quan không quyết định đặc trưng có ích hay không: `score_prior_delta` có Spearman với phần dư 0,319
nhưng Gain vòng 1 âm; `score_prior` tương quan với nhãn mạnh nhất nhưng kém lag-1 chắc chắn. Lý do: tương quan đo quan hệ
**đơn điệu** trên toàn bộ dữ liệu, còn Gain đo sai số **ngoài mẫu theo năm** khi mô hình phải dự báo một năm chưa thấy.

Vì vậy từ bản 5.4 (D21), Spearman chỉ dùng để mô tả đặc trưng. Quyết định nhận hay không dựa trên Gain và CI 95% (mục 5.1e,
6.3). Các nhãn cũ ("đóng góp riêng", "gây hại", "có tín hiệu, trùng lặp", "không đo được tác dụng") đã bỏ.

---

### 5.1e Khoảng tin cậy (Confidence Interval - CI)

**Định nghĩa**: Khoảng ước lượng cho một tham số chưa biết (ở đây là Gain thật), kèm mức tin cậy.

**Ký hiệu**: `CI 95%` hoặc `[cận dưới; cận trên]`

**Ví dụ thật**: `block_population_ratio` ở vòng 1 có Gain $= 0{,}0046$, CI 95% $= [-0{,}0168;\ 0{,}0254]$.

**Cách hiểu đúng**: Nếu lặp lại toàn bộ quy trình (lấy dữ liệu mới, tính CI) nhiều lần, khoảng 95% số khoảng tạo ra sẽ chứa
Gain thật. Gain thật là một số cố định; cái thay đổi giữa các lần là khoảng. Không nói "Gain thật nằm trong khoảng này với xác
suất 95%".

---

### 5.1e' Gain quan sát, Gain thật và bootstrap

**Gain quan sát** (tính từ dữ liệu đang có, 14.000 dự báo ngoài mẫu của năm phát triển):
$$\text{gain}_{\text{quan sát}} = \text{RMSE}(S) - \text{RMSE}(S + f)$$

**Gain thật**: Gain nếu áp dụng mô hình cho mọi trường và mọi năm có thể gặp, kể cả năm tương lai. Không tính trực tiếp được.

**Bootstrap ước lượng độ dao động** của Gain quan sát khi đổi bộ trường và bộ năm (quy trình ở mục 5.2):
```
Lần 1:   bốc lại có hoàn lại các trường (ví dụ T1, T1, T3, T4, …) và, độc lập, các năm (ví dụ 2020, 2020, 2021, 2023, 2023)
         → trọng số mỗi dòng = số lần trường được bốc × số lần năm được bốc
         → tính lại Gain trên bảng dự báo có sẵn (không huấn luyện lại) → gain_1
Lần 2:   … → gain_2
…
Lần 500: … → gain_500
CI 95% = [phân vị 2,5%; phân vị 97,5%] của 500 giá trị
```
Với `block_population_ratio`: CI 95% $= [-0{,}0168;\ 0{,}0254]$.

---

### 5.1f Tại sao CI chứa 0 thì không nhận?

**Cận dưới > 0**: ngay cả ở các kịch bản xấu (2,5% thấp nhất), Gain vẫn dương → ứng viên hơn trạng thái hiện tại một cách
chắc chắn → **nhận** (còn phải đạt điều kiện này với 2 bộ seed khác).

**CI chứa 0**: có kịch bản ứng viên tốt hơn, có kịch bản kém hơn → chưa đủ chứng cứ → **không nhận**. Ví dụ thật:
`block_population_ratio` [−0,0168; 0,0254]. Gain theo năm (bản 5.4, số lịch sử): 2020 +0,0336, 2022 −0,0317.

**Cận trên < 0**: ứng viên kém chắc chắn. Ví dụ thật: `prog_prior` −0,0141 [−0,0273; −0,0028].

---

### 5.1g Các trường hợp Gain < 0, ≈ 0, > 0

**Gain = RMSE(S) − RMSE(S + f)**: $S$ là tập đặc trưng hiện tại (vòng 1: $S = \varnothing$, dự báo là lag-1).

| Gain | Ý nghĩa |
|------|---------|
| > 0 | Thêm $f$ làm sai số giảm |
| ≈ 0 | Thêm $f$ hầu như không đổi sai số |
| < 0 | Thêm $f$ làm sai số tăng (cây học theo nhiễu của $f$) |

**Ví dụ thật** (vòng 1; *minh chứng:* `reports/evaluation.json`, `feature_selection.steps[1].candidates`):

| Đặc trưng | Gain | CI 95% | Diễn giải |
|-----------|------|--------|----------|
| `block_population_ratio` | +0,0046 | [−0,0168; 0,0254] | Gain dương lớn nhất trong 41 ứng viên, nhưng CI chứa 0 → không nhận |
| `prog_change_lag12` | −0,0102 | [−0,0320; 0,0111] | CI chứa 0 → không nhận |
| `school_max_lag1` | −0,0149 | [−0,0311; −0,0003] | Cận trên < 0 → kém lag-1 chắc chắn |
| `score_prior` | −0,0317 | [−0,0612; −0,0016] | Kém lag-1 nhiều nhất |

---

### 5.1h Khoảng "sát ngưỡng"

**Khái niệm**: Một đầu của CI rất gần 0. Kết luận có thể đổi khi dữ liệu đổi rất ít (#2 ở đặc tả mục 9.2).

Ví dụ thật: `school_max_lag1` có CI $[-0{,}0311;\ -0{,}0003]$. Cận trên chỉ cách 0 là 0,0003, nên "kém lag-1 chắc chắn" là kết
luận sát ngưỡng. Vì vậy quy tắc nhận yêu cầu thêm 2 bộ seed khác: ứng viên phải qua điều kiện ở cả ba lần huấn luyện.

---

### 5.1i Mức tin cậy phổ biến

| Mức tin cậy | Ý nghĩa | Rủi ro sai |
|-----------|---------|-----------|
| 90% | Tương đối tin cậy | 10% |
| **95%** | Tiêu chuẩn trong dự án | 5% |
| 99% | Khắt khe, tin cậy cao | 1% |

**Lựa chọn**: 95% là cân bằng giữa độ tin cậy và độ rộng CI
- Nếu chọn 99% → CI rộng hơn → vẫn chứa 0 (kết luận yếu)
- Nếu chọn 90% → CI hẹp hơn → có thể mất các hiệu quả nhỏ

---

### 5.2 Bootstrap theo cụm (hai chiều: trường × năm)

**Mục đích**: Tính khoảng tin cậy khi các quan sát không độc lập

**Quy trình** (500 lần, bản 5.5, D23):
1. Lấy mẫu lại có hoàn lại các **trường** (các chương trình cùng trường có tương quan) và, độc lập, các **năm** (mức lợi
   của một đặc trưng có thể đổi dấu giữa các năm; năm dự báo luôn là năm mới)
2. Trọng số mỗi dòng = (số lần trường của dòng được rút) × (số lần năm của dòng được rút); tính chỉ số có trọng số (RMSE,
   gain, ...)
3. Lấy phân vị 2.5% và 97.5% → CI 95%

Đến bản 5.4 chỉ lấy mẫu theo trường; với `block_population_ratio` CI là [0,0012; 0,0079], còn hai chiều là [−0,0168; 0,0254].

**Giải thích**: Nếu CI chứa 0 → không có ý nghĩa thống kê

---

### 5.3 PACF - Tương quan riêng phần

**Ý nghĩa**: Tương quan giữa $X_t$ và $X_{t-k}$ loại bỏ ảnh hưởng của $X_{t-1}, ..., X_{t-k+1}$

**Ứng dụng**: Phát hiện bậc (lag) quan trọng trong chuỗi

**Ví dụ thật**: PACF bậc 1 = 0,878 (bậc 2: 0,111; bậc 3: 0,116) → phụ thuộc mạnh vào năm trước *(minh chứng:
`reports/feature_analysis.json`, `pacf`)*

---

## 6. Độ đo lỗi dự báo

### 6.1 RMSE (Root Mean Squared Error)

$$\text{RMSE} = \sqrt{\frac{1}{n} \sum_{i=1}^{n} (\text{thực tế}_i - \text{dự báo}_i)^2}$$

**Ưu điểm**: Nhạy cảm với lỗi lớn

**Nhược điểm**: Ảnh hưởng bởi các ngoại lệ

---

### 6.2 MAE (Mean Absolute Error)

$$\text{MAE} = \frac{1}{n} \sum_{i=1}^{n} |\text{thực tế}_i - \text{dự báo}_i|$$

**Ưu điểm**: Dễ diễn giải, kém nhạy cảm với ngoại lệ

---

### 6.3 Gain (Lợi ích của ứng viên)

$$\text{Gain} = \text{RMSE}(S) - \text{RMSE}(S + f)$$

Tính trên 14.000 dự báo ngoài mẫu của năm phát triển 2019–2023 (cửa sổ mở rộng). $S$ là trạng thái hiện tại, $f$ là ứng viên.
Bước siêu tham số dùng cùng công thức; bước phân phối thay RMSE bằng log loss. Các phép đo *thêm một* (so với nền cố định) và
*bỏ một* (so với mô hình đủ) của bản 5.3 trở về trước đã bỏ ở bản 5.4 (D21).

---

### 6.4 Độ đo xác suất

**Brier score**: 
$$\text{BS} = \frac{1}{n} \sum (p_i - y_i)^2$$

Với $p_i$ = xác suất dự báo, $y_i$ = nhãn (0/1)

**Log loss**:
$$\text{LogLoss} = -\frac{1}{n} \sum [y_i \ln(p_i) + (1-y_i) \ln(1-p_i)]$$

**ECE (Expected Calibration Error)**:
$$\text{ECE} = \sum |p_{\text{bin}} - \text{accuracy}_{\text{bin}}|$$

Giải thích: Độ sai khác giữa xác suất dự báo và tỷ lệ đúng thực tế

---

## 7. Phân phối xác suất

### 7.1 Phân phối chuẩn

$$X \sim \mathcal{N}(\mu, \sigma^2)$$

**CDF**:
$$\Phi(z) = \mathbb{P}(Z \le z) = \int_{-\infty}^{z} \frac{1}{\sqrt{2\pi}} e^{-t^2/2} dt$$

**Áp dụng**: Chuyển từ dự báo phân vị sang xác suất

---

### 7.2 Logit transform

**Định nghĩa**:
$$g(\text{rank}) = \ln\frac{\text{rank}}{1-\text{rank}}$$

**Nghịch đảo**:
$$g^{-1}(x) = \frac{e^x}{1+e^x} = \text{sigmoid}(x)$$

**Ưu điểm**:
- Chuyển $(0,1)$ → $\mathbb{R}$ (toàn bộ trục số)
- Tôn trọng miền giá trị của xác suất

---

### 7.3 Hàm mệnh đề (Indicator function)

$$\mathbb{1}(\text{condition}) = \begin{cases} 1 & \text{nếu điều kiện đúng} \\ 0 & \text{nếu điều kiện sai} \end{cases}$$

**Ứng dụng**: Đếm số lần điều kiện thỏa

---

## 8. Các phép toán tập hợp

### 8.1 Hợp (Union)

$$\text{Blocks}_{\text{program}} = \bigcup_{\text{cutoff\_row}} \text{Blocks}_{\text{cutoff\_row}}$$

**Ý nghĩa**: Tất cả các tổ hợp được hỗ trợ của chương trình

---

### 8.2 Giao (Intersection)

$$\text{Blocks}_{\text{cutoff\_row}} \cap \{\text{A00, A01, ..., D07}\}$$

**Ý nghĩa**: Các tổ hợp vừa trong danh sách, vừa được hỗ trợ

---

### 8.3 Lực (Cardinality)

$$|\text{Blocks}| = \text{số phần tử trong tập Blocks}$$

---

## 9. Thống kê mô tả

### 9.1 Các phép toán cơ bản

| Ký hiệu | Ý nghĩa |
|---------|---------|
| $\operatorname{mean}(X)$ | Trung bình |
| $\operatorname{median}(X)$ | Trung vị |
| $\operatorname{std}(X)$ | Độ lệch chuẩn (mẫu, $n-1$) |
| $\min(X), \max(X)$ | Nhỏ nhất, lớn nhất |

---

### 9.2 Phân vị

$$\text{quantile}_p = \text{giá trị sao cho } p\% \text{ dữ liệu} \le \text{nó}$$

**Ví dụ**:
- Phân vị 10%: 10% dữ liệu ≤ nó
- Phân vị 50% = trung vị
- Phân vị 90%: 90% dữ liệu ≤ nó

---

## 10. Giới hạn toán học

### 10.1 Giới hạn trái (Left-hand limit)

$$\lim_{x \to a^-} f(x) = \text{giá trị khi } x \text{ tiến đến } a \text{ từ bên trái}$$

**Ký hiệu**: $f(a^-)$

**Ứng dụng**: CDF(24,0⁻) = P(score < 24,0)

---

### 10.2 Logarit tự nhiên

$$\ln(x) = \log_e(x)$$

**Tính chất**:
- $\ln(1) = 0$
- $\ln(e) = 1$
- $\ln(ab) = \ln(a) + \ln(b)$
- $\ln(a/b) = \ln(a) - \ln(b)$

**Ứng dụng**: Chuyển tỷ lệ → hiệu (additive scale)

---

## 11. Hồi quy và cây quyết định

### 11.1 Hồi quy bình phương sai số

$$L = \frac{1}{n} \sum (y_i - \hat{y}_i)^2$$

**Mục đích**: Giảm thiểu tổng bình phương sai số

---

### 11.2 Hồi quy phân vị (Quantile regression)

$$L_p = \frac{1}{n} \sum \rho_p(y_i - \hat{y}_i)$$

với $\rho_p(u) = u(p - \mathbb{1}(u < 0))$ (pinball loss)

**Mục đích**: Dự báo phân vị thay vì trung bình

---

### 11.3 LightGBM (Light Gradient Boosting Machine)

**Khái niệm**: Mô hình cây quyết định tăng cường (ensemble)

**Siêu tham số chính**:
- `num_leaves`: Số lá cuối (độ phức tạp cây)
- `min_child_samples`: Số mẫu tối thiểu mỗi lá
- `n_estimators`: Số cây
- `learning_rate`: Tốc độ học

---

## 12. Bảng ngữ cảnh

### 12.1 Một "mô hình" trong dự án

Không phải 1 cây LightGBM, mà là **`SeedEnsemble`** = trung bình 5 mô hình với `random_state` khác nhau (seeds: 42, 43, 44, 45, 46)

**Lý do**: Lấy mẫu con dòng/cột làm 1 lần train dao động theo seed

---

### 12.2 Nền (Baseline model)

Mô hình chỉ gồm đặc trưng bắt buộc `prog_prior` (quán tính năm trước). Bản 5.0 có thêm `is_new_program`; bản 5.1 bỏ vì không
dùng dữ liệu đề án năm nay và không dự báo chương trình mới.

**RMSE nền** (bản 5.2, mô hình học phần thay đổi so với lag-1): 0,1834 (bản 5.1: 0,1830, kiểm lại bằng `verify_spec_numbers.py`; bản 5.0: 0,2211). Lưu ý: vẫn kém
lag-1 lấy nguyên `prog_prior` (0,1693).

---

### 12.3 Toàn bộ (Full model)

Mô hình gồm tất cả 38 đặc trưng ứng viên (bản 5.0: 43)

**RMSE toàn bộ** (bản 5.2): 0,1679 (bản 5.1: 0,1814, kiểm lại bằng `verify_spec_numbers.py`; bản 5.0: 0,1897)

---

### 12.4 Mô hình phát hành

Tập đặc trưng được chọn bằng bước chọn tiến dần

**RMSE**: bản 5.0 chọn 8 đặc trưng, RMSE 0,1900. Bản 5.1 không chọn thêm đặc trưng nào ngoài `prog_prior` (RMSE 0,1830).
Bản 5.2 chọn {`prog_prior`, `cutoff_floor_lag1`} (RMSE 0,1774 với tham số chọn đặc trưng). Bản 5.3 bắt đầu từ mô hình rỗng
(lag-1 cộng mức thay đổi trung bình) và thử cả 38 đặc trưng; chọn {`block_population_ratio`} (RMSE 0,1647, hơn lag-1 trên năm
phát triển nhưng kém trên holdout). Bản 5.4 dùng một quy tắc cho mọi quyết định (D21): xuất phát từ lag-1, đặc trưng, siêu
tham số và phân phối chỉ được đổi khi cận dưới CI 95% của mức lợi > 0. Tập vẫn là {`block_population_ratio`} (hơn lag-1
0,0046 [0,0012; 0,0079] trên năm phát triển); lưới siêu tham số không được nhận; bản phát hành là kết quả của chuỗi quyết
định. Bản 5.5 dùng bootstrap hai chiều theo trường × năm (D23): không đặc trưng nào được nhận (`block_population_ratio`
0,0046 [−0,0168; 0,0254]), nên bản phát hành là mốc lag-1 cho dự báo điểm, cộng phân phối logit/residual.

---

## 13. Giới hạn ký hiệu

### 13.1 Mũ (Hat)

$$\widehat{X} = \text{ước lượng/dự báo của } X \text{ từ dữ liệu}$$

**Ví dụ**: 
- $\widehat{\text{CDF}}$ = CDF thực nghiệm (không phải lý thuyết)
- $\widehat{\text{quantile}}$ = dự báo phân vị

---

### 13.2 Gạch dưới (Subscript)

$$X_{a,b,c} = \text{giá trị của } X \text{ tại chỉ số } (a,b,c)$$

**Ví dụ**: $\text{score}_{\text{student},\text{block},\text{year}}$ = điểm của thí sinh tại tổ hợp trong năm

---

### 13.3 Chỉ số theo tháng

$$\text{window} = \{1, 2, 3, 4, 5, 6\} = \text{các tháng 1-6}$$

---

## 14. Từ vựng thống kê song ngữ

| Tiếng Anh | Tiếng Việt | Viết tắt |
|-----------|-----------|---------|
| Cumulative Distribution Function | Hàm phân phối tích lũy | CDF |
| Quantile Regression | Hồi quy phân vị | QR |
| Nowcasting | Dự báo tức thời | — |
| Conformal Quantile Regression | Hồi quy phân vị tuân thủ | CQR |
| Year-over-Year | Tăng trưởng cùng kỳ | YoY |
| Root Mean Squared Error | Căn bậc hai sai số TB | RMSE |
| Mean Absolute Error | Sai số tuyệt đối TB | MAE |
| Partial Auto-Correlation Function | Hàm tương quan riêng phần | PACF |
| Spearman correlation | Tương quan hạng Spearman | — |
| Brier score | Điểm Brier | — |
| Expected Calibration Error | Sai số hiệu chỉnh kỳ vọng | ECE |
| Cold start | Khởi động lạnh | — |
| Out-of-time | Ngoài mẫu theo thời gian | OOT |
| In-sample | Trong mẫu | — |
| Out-of-sample | Ngoài mẫu | — |

---

## Tham khảo

- **Mục 0**: Thuật ngữ và ký hiệu từ problem-specification.md
- **Mục 5.1**: Phổ điểm, CDF, rank
- **Mục 5.2**: Nhãn cutoff_rank
- **Mục 5.4**: Google Trends, YoY
- **Mục 5.5**: Phương pháp kiểm nghiệm đặc trưng
- **Mục 5.6**: Mô hình phân phối, xác suất
- **Mục 6**: Hiệu chỉnh mô hình, độ đo lỗi
