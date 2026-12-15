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

**Thời điểm**: Tháng 1-6 (trước kỳ thi tháng 7, trước công bố chuẩn tháng 8)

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

**Ví dụ**:
| Feature | Spearman | Giải thích |
|---------|----------|-----------|
| `score_prior` | 0,884 | Rất mạnh ✓ |
| `prog_prior` | 0,822 | Mạnh ✓ |
| `score_density_at_prior` | -0,134 | Yếu, âm |
| `weighted_subject` | — | Không có biến thiên |

---

### 5.1b Spearman với phần dư

**Định nghĩa**: Tương quan giữa đặc trưng và **phần sai số chưa giải thích**

$$\text{phần dư} = \text{cutoff\_rank} - \text{prog\_prior}$$

$$\rho_{\text{Spearman}} = \text{tương quan hạng}(\text{feature}, \text{phần dư})$$

**Ý nghĩa**: Feature này có thể giải thích **phần lỗi** mà quán tính chưa bắt được không?

**Giải thích**:
- **Cao** (0,2+): Feature này **có thể thêm thông tin** vào nền quán tính
- **Thấp** (<0,1): Feature này không giải thích phần dư → thông tin đã có ở prog_prior rồi

**So sánh với Spearman với nhãn**:

| Feature | Spearman nhãn | Spearman phần dư | Kết luận |
|---------|---------------|------------------|----------|
| `score_prior` | 0,884 | 0,035 | Tương quan nhãn cao nhưng phần dư thấp → quán tính `prog_prior` đã bắt được phần lớn rồi |
| `score_prior_delta` | 0,105 | 0,333 | Tương quan nhãn thấp nhưng phần dư cao → **có ích giải thích lỗi!** |
| `block_population_ratio` | -0,117 | -0,234 | Phần dư cao → **có tiềm năng** |

---

### 5.1c Ứng dụng: Chọn đặc trưng

**Quy trình**:
1. **Spearman với nhãn** → feature có liên quan với nhãn không?
2. **Spearman với phần dư** → feature có giải thích được lỗi không?

**Kịch bản 1**: Feature A có Spearman nhãn = 0,8, Spearman phần dư = 0,05
```
→ Tương quan nhãn cao, nhưng phần dư thấp
→ Thông tin của A đã có trong baseline
→ Thêm A sẽ ít ích hoặc gây trùng lặp
```

**Kịch bản 2**: Feature B có Spearman nhãn = 0,3, Spearman phần dư = 0,25
```
→ Tương quan nhãn thấp, nhưng phần dư cao
→ B không liên quan trực tiếp nhãn, nhưng bắt được lỗi
→ B có thể thêm thông tin độc lập vào model
→ **Thêm B vào sẽ có ích!**
```

---

### 5.1d Ví dụ từ thực tế

Từ bảng kiểm nghiệm đặc trưng mục 5.1:

**`score_prior_delta`**:
- Spearman nhãn: 0,105 (yếu)
- Spearman phần dư: 0,333 ⭐ (cao)
- **Kết luận**: "đóng góp riêng" ✓
- **Giải thích**: Mặc dù liên quan nhãn không trực tiếp, nhưng lại bắt được lỗi mà `prog_prior` bỏ sót → thêm vào model giúp giảm RMSE

**`score_density_at_prior`**:
- Spearman nhãn: -0,134 (âm, yếu)
- Spearman phần dư: -0,005 (rất thấp)
- **Kết luận**: "đóng góp riêng" ✓
- **Giải thích**: Không tương quan riêng lẻ, nhưng có **tương tác** với các feature khác → chỉ thấy ích khi kết hợp trong model cây

---

### 5.1e Khoảng tin cậy (Confidence Interval - CI)

**Định nghĩa**: Khoảng giá trị mà ta **tin chắc** (với mức tin cậy nào đó) rằng tham số thực sự nằm trong đó.

**Ký hiệu**: `CI 95%` hoặc `95% CI` hoặc `[cận dưới; cận trên]`

**Ví dụ**:
$$\text{gain} = 0,0063 \quad \text{CI 95\%}: [0,0047; 0,0079]$$

**Giải thích**: "Nếu lặp lại thí nghiệm 100 lần, 95 lần **true gain** sẽ nằm trong khoảng [0,0047; 0,0079]"

---

### 5.1e' True gain là gì, và CI ước lượng nó như thế nào?

**Observed gain** (giá trị tính toán từ dữ liệu hiện tại):
$$\text{gain}_{\text{observed}} = \text{RMSE}(\text{nền}) - \text{RMSE}(\text{nền} + \text{feature}) = 0,0063$$

**True gain** (tham số của phân phối tổng quát):
$$\text{gain}_{\text{true}} = \text{tham số (parameter) của quần thể mà dữ liệu được lấy từ đó}$$

**Khác biệt quan trọng**:
- **KHÔNG PHẢI**: "nếu ta có vô số dữ liệu" (điều này không thể kiểm chứng)
- **MÀ LÀ**: "nếu ta chạy bootstrap 500 lần lấy mẫu lại từ dữ liệu hiện tại"

**Ví dụ cụ thể**:

Dữ liệu hiện tại: 36,383 chương trình-năm (2016–2025)

**Bootstrap quy trình**:
```
Lần 1: Lấy mẫu ngẫu nhiên 36,383 chương trình-năm (có thay thế)
       → Tính RMSE nền, RMSE nền+feature
       → Tính gain_1 = 0,0062

Lần 2: Lấy mẫu ngẫu nhiên 36,383 chương trình-năm (có thay thế)
       → Tính gain_2 = 0,0065

Lần 3: Lấy mẫu ngẫu nhiên 36,383 chương trình-năm (có thay thế)
       → Tính gain_3 = 0,0061

...

Lần 500: Lấy mẫu ngẫu nhiên 36,383 chương trình-năm (có thay thế)
         → Tính gain_500 = 0,0064

Kết quả 500 giá trị: [0,0062; 0,0065; 0,0061; ...; 0,0064]
Lấy phân vị 2.5% và 97.5%:
  → CI 95% = [0,0047; 0,0079]
```

**Ý nghĩa CI**:
- Những mẫu "giống như" dữ liệu hiện tại (cùng phân phối)
- Nếu chạy 100 lần CI như vậy
- **95 lần** CI chứa true_gain
- **5 lần** CI bỏ sót true_gain

**Vì sao bootstrap hoạt động?**
- Lấy mẫu lại từ dữ liệu hiện tại → mô phỏng "dữ liệu tương tự từ cùng quần thể"
- Giống như: nếu ta chạy lại thí nghiệm với dữ liệu tuyển sinh của các năm khác (nhưng chưa xảy ra)
- Bootstrap ước lượng **độ phân tán** của true_gain quanh observed_gain
- Từ đó xây dựng CI

---

### 5.1f Tại sao CI chứa 0 là "yếu"?

**Nếu CI KHÔNG chứa 0** (toàn bộ > 0 hoặc toàn bộ < 0):
```
Ví dụ: Gain = 0,0063, CI 95% = [0,0047; 0,0079]
       ↑ Mọi giá trị trong CI đều dương (> 0)

→ Chắc chắn: Feature có ích, sai số GIẢM
→ Độ tin cậy: 95%
→ Kết luận mạnh: "đóng góp riêng" ✓
```

**Nếu CI CHỨA 0** (vượt qua mốc 0):
```
Ví dụ: Gain = 0,0025, CI 95% = [-0,0010; 0,0064]
       ↑ Khoảng này bao gồm giá trị âm, 0, và dương

→ Không chắc: Feature có ích hay hại?
  - Có thể gain dương (giảm sai số)
  - Có thể gain âm (tăng sai số)
  - Có thể không có hiệu quả (= 0)

→ Độ tin cậy: Chỉ 95% rằng true gain nằm trong [−0,0010; 0,0064]
  nhưng có thể là giá trị âm (hại feature)!

→ Kết luận yếu: "có tín hiệu, trùng lặp" hoặc "không đo được tác dụng" ⚠️
```

---

### 5.1g Các trường hợp gain < 0, = 0, > 0

**Gain = RMSE(A) - RMSE(B)** (tổng thể) hay **RMSE(nền) - RMSE(nền + feature)**

#### Trường hợp 1: Gain > 0 ✓

```
Ví dụ: Gain = 0,0063 (dương)

Ý nghĩa:
  RMSE(nền) > RMSE(nền + feature)
  → Thêm feature → sai số GIẢM
  → Feature GIÚP model tốt hơn
  
Hồi quy: "đóng góp riêng"
```

#### Trường hợp 2: Gain = 0 (gần 0)

```
Ví dụ: Gain = 0,0001 (rất nhỏ)

Ý nghĩa:
  RMSE(nền) ≈ RMSE(nền + feature)
  → Thêm feature → sai số HẦU NHƯ KHÔNG ĐỔI
  → Feature không đóng góp
  
Hồi quy: "không đo được tác dụng"
```

#### Trường hợp 3: Gain < 0 ✗

```
Ví dụ: Gain = -0,0040 (âm)

Ý nghĩa:
  RMSE(nền) < RMSE(nền + feature)
  → Thêm feature → sai số TĂNG
  → Feature GÂY HẠI model
  
Hồi quy: "gây hại"
```

**Ví dụ thực tế**:

| Đặc trưng | Gain | CI 95% | Diễn giải |
|-----------|------|--------|----------|
| `score_prior` | +0,0128 | [+0,0091; +0,0164] | Toàn bộ dương → **giảm sai số CHẮC CHẮN** ✓ |
| `prog_change_lag12` | +0,0007 | [-0,0008; +0,0022] | Chứa 0 → **không chắc, có thể hại** ⚠️ |
| `school_max_lag1` | -0,0086 | [-0,0125; -0,0039] | Toàn bộ âm → **tăng sai số CHẮC CHẮN** ✗ |
| `weighted_subject` | 0,0000 | [0,0000; 0,0000] | Hằng bằng 0 → **không có biến thiên** |

---

### 5.1h Khoảng "sát ngưỡng"

**Khái niệm**: CI rất gần mốc 0, tuy có ý nghĩa nhưng lợi ích không rõ ràng

```
Ví dụ: RMSE_loại - RMSE_giữ = -0,00121
       CI 95% = [-0,00303; -0,00003]
       
Giải thích:
  ✓ Toàn bộ CI âm → loại tốt hơn (có ý nghĩa)
  ⚠️ Cận trên = -0,00003 ≈ 0 → rất sát ngưỡng
     Nếu chạy lại, có thể xuyên qua 0 (mất ý nghĩa)
  
→ Kết luận: "Có ý nghĩa nhưng sát ngưỡng"
  Cần bằng chứng bổ sung (ví dụ: chạy 4 lần thêm)
```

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

**Ví dụ**: PACF bậc 1 = 0,871 → phụ thuộc mạnh vào năm trước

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

### 6.3 Gain (Lợi ích của đặc trưng)

**Thêm một**:
$$\text{gain}_{\text{add}} = \text{RMSE}(\text{nền}) - \text{RMSE}(\text{nền} + \text{feature})$$

**Giải thích**: Giảm sai số bao nhiêu khi thêm feature?

**Bỏ một**:
$$\text{gain}_{\text{remove}} = \text{RMSE}(\text{toàn bộ} - \text{feature}) - \text{RMSE}(\text{toàn bộ})$$

**Giải thích**: Tăng sai số bao nhiêu khi bỏ feature?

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

**RMSE nền** (bản 5.2, mô hình học phần thay đổi so với lag-1): 0,1834 (bản 5.1: 0,1830; bản 5.0: 0,2211). Lưu ý: vẫn kém
lag-1 lấy nguyên `prog_prior` (0,1693).

---

### 12.3 Toàn bộ (Full model)

Mô hình gồm tất cả 38 đặc trưng ứng viên (bản 5.0: 43)

**RMSE toàn bộ** (bản 5.2): 0,1679 (bản 5.1: 0,1814; bản 5.0: 0,1897)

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
