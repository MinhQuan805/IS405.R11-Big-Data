/** Thẻ thuật ngữ ở lề phải. Định nghĩa rút từ docs/draft/statistics-cheatsheet.md và đặc tả. */
export type Term = { vi: string; en: string; def: string; tex?: string };

export const TERMS: Record<string, Term> = {
  percentile: {
    vi: 'Phân vị',
    en: 'percentile',
    def: 'Vị trí của một mức điểm trong cả quần thể. "Top 12%" nghĩa là 12% thí sinh đạt từ mức đó trở lên.',
  },
  leakage: {
    vi: 'Rò rỉ dữ liệu',
    en: 'data leakage',
    def: 'Dùng thông tin chỉ có sau thời điểm dự báo. Kết quả đánh giá đẹp hơn thực tế.',
  },
  cdf: {
    vi: 'Hàm phân phối tích lũy',
    en: 'empirical CDF',
    def: 'Tỷ lệ thí sinh có điểm không quá một mức. Luôn tăng, từ 0 đến 1.',
    tex: '\\widehat{\\text{CDF}}(x)=P(\\text{score}\\le x)',
  },
  indicator: {
    vi: 'Hàm chỉ thị',
    en: 'indicator function',
    def: 'Bằng 1 khi điều kiện đúng, bằng 0 khi sai. Cộng các hàm chỉ thị lại là đếm.',
    tex: '\\mathbb{1}(A)=\\begin{cases}1 & A\\ \\text{đúng}\\\\0 & A\\ \\text{sai}\\end{cases}',
  },
  leftlimit: {
    vi: 'Giới hạn trái',
    en: 'left-hand limit',
    def: 'Giá trị ngay trước một điểm. CDF(24⁻) là tỷ lệ có điểm nhỏ hơn hẳn 24.',
    tex: 'F(x^-)=P(\\text{score}<x)',
  },
  cardinality: {
    vi: 'Lực lượng tập hợp',
    en: 'cardinality',
    def: 'Số phần tử của tập. |{A00, A01}| = 2.',
    tex: '|S|',
  },
  pacf: {
    vi: 'Tự tương quan riêng phần',
    en: 'PACF',
    def: 'Mức liên quan giữa năm nay và k năm trước, sau khi đã loại ảnh hưởng của các năm gần hơn.',
  },
  lag1: {
    vi: 'Mốc lag-1',
    en: 'persistence baseline',
    def: '"Năm nay giống năm ngoái": dự báo phân vị năm nay bằng đúng phân vị năm trước.',
  },
  scale: {
    vi: 'Chuẩn hóa Trends',
    en: 'normalization',
    def: 'Google đưa tháng cao nhất về 100. Mức tuyệt đối bị nhân với một hằng số chưa biết.',
    tex: '\\text{interest}=\\text{scale}\\cdot\\text{true\\_interest}',
  },
  ln: {
    vi: 'Logarit tự nhiên',
    en: 'natural log',
    def: 'ln biến phép chia thành phép trừ. Gấp đôi và giảm một nửa cách mốc 0 cùng một khoảng: ±0,69.',
    tex: '\\ln\\tfrac{A}{B}=\\ln A-\\ln B',
  },
  yoy: {
    vi: 'Log tăng trưởng cùng kỳ',
    en: 'year-over-year',
    def: 'So mức quan tâm tháng 1–6 năm nay với cùng kỳ năm trước, trên thang log. Dương là tăng.',
  },
  smoothing: {
    vi: 'Làm trơn cộng',
    en: 'additive smoothing',
    def: 'Cộng một hằng số vào tử và mẫu để tránh chia cho 0 và giảm độ cực đoan.',
  },
  oot: {
    vi: 'Ngoài mẫu theo thời gian',
    en: 'out-of-time',
    def: 'Dự báo năm Y bằng mô hình chỉ học từ các năm trước Y.',
  },
  holdout: {
    vi: 'Năm holdout',
    en: 'holdout',
    def: 'Dữ liệu chỉ dùng một lần cho đánh giá cuối. Xem rồi sửa mô hình thì không còn độc lập.',
  },
  spearman: {
    vi: 'Tương quan Spearman',
    en: 'rank correlation',
    def: 'Tương quan theo thứ hạng, từ −1 đến 1. Gần 0 là không liên quan.',
  },
  residual: {
    vi: 'Phần dư',
    en: 'residual',
    def: 'Phần nhãn mà lag-1 chưa giải thích: cutoff_rank − prog_prior.',
  },
  gain: {
    vi: 'Gain',
    en: 'RMSE gain',
    def: 'Sai số trước trừ sai số sau. Dương là đặc trưng có ích.',
  },
  bootstrap: {
    vi: 'Bootstrap theo cụm',
    en: 'cluster bootstrap',
    def: 'Bốc lại ngẫu nhiên có hoàn lại các trường, tính lại chỉ số, lặp 500 lần.',
  },
  ci: {
    vi: 'Khoảng tin cậy 95%',
    en: 'confidence interval',
    def: 'Khoảng chứa 95% kết quả bootstrap. Chứa 0 nghĩa là chưa biết có ích hay có hại.',
  },
  normal: {
    vi: 'Phân phối chuẩn',
    en: 'normal distribution',
    def: 'Đường chuông xác định bởi trung bình μ và độ lệch chuẩn σ.',
    tex: '\\mathcal{N}(\\mu,\\sigma^2)',
  },
  logit: {
    vi: 'Phép logit',
    en: 'logit',
    def: 'Kéo giãn đoạn (0, 1) thành cả trục số. 0,5 ↦ 0; gần 0 ↦ rất âm.',
    tex: '\\operatorname{logit}(p)=\\ln\\tfrac{p}{1-p}',
  },
  quantreg: {
    vi: 'Hồi quy phân vị',
    en: 'quantile regression',
    def: 'Dự báo mức mà q% kết quả nằm dưới. Dùng pinball loss thay cho bình phương sai số.',
  },
  cqr: {
    vi: 'Hiệu chỉnh conformal',
    en: 'CQR',
    def: 'Nới hoặc thu khoảng dự báo theo sai số năm trước, để đạt đúng độ bao phủ mục tiêu.',
  },
  phi: {
    vi: 'Hàm Φ',
    en: 'standard normal CDF',
    def: 'Xác suất một biến chuẩn tắc nhỏ hơn z. Φ(0) = 0,5; Φ(1) ≈ 0,84.',
    tex: '\\Phi(z)=P(Z\\le z)',
  },
  sigma: {
    vi: 'Độ lệch chuẩn',
    en: 'standard deviation σ',
    def: 'Độ rộng của phân phối dự báo: mức dao động điển hình quanh μ.',
  },
  rmse: {
    vi: 'RMSE',
    en: 'root mean squared error',
    def: 'Căn của trung bình bình phương sai số. Nhạy với các lần sai lớn.',
    tex: '\\sqrt{\\tfrac1n\\sum e_i^2}',
  },
  mae: {
    vi: 'MAE',
    en: 'mean absolute error',
    def: 'Trung bình trị tuyệt đối sai số. Coi mọi sai số như nhau.',
    tex: '\\tfrac1n\\sum|e_i|',
  },
  logloss: {
    vi: 'Log loss',
    en: 'log loss',
    def: 'Phạt rất nặng khi tự tin mà sai, ví dụ nói 99% đỗ nhưng trượt. Càng nhỏ càng tốt.',
  },
  ece: {
    vi: 'Sai số hiệu chỉnh',
    en: 'ECE',
    def: 'Chia dự báo thành 10 nhóm, so xác suất trung bình với tỷ lệ đỗ thật trong từng nhóm.',
  },
};

/** Cảnh nào mở thẻ nào, tại câu thứ mấy */
export const SCENE_TERMS: Record<string, { line: number; key: string }[]> = {
  c01_percentile: [{ line: 1, key: 'percentile' }],
  c01_leakage: [{ line: 6, key: 'leakage' }],
  c05_cdf: [
    { line: 1, key: 'cdf' },
    { line: 3, key: 'indicator' },
  ],
  c05_rank: [{ line: 4, key: 'leftlimit' }],
  c05_label: [{ line: 2, key: 'cardinality' }],
  c06_pacf: [
    { line: 1, key: 'pacf' },
    { line: 5, key: 'lag1' },
  ],
  c06_trends: [
    { line: 2, key: 'scale' },
    { line: 5, key: 'yoy' },
    { line: 6, key: 'ln' },
    { line: 7, key: 'smoothing' },
  ],
  c07_oot: [
    { line: 1, key: 'oot' },
    { line: 4, key: 'holdout' },
  ],
  c07_spearman: [
    { line: 0, key: 'spearman' },
    { line: 2, key: 'residual' },
  ],
  c07_bootstrap: [
    { line: 3, key: 'gain' },
    { line: 4, key: 'bootstrap' },
    { line: 7, key: 'ci' },
  ],
  c08_logit: [
    { line: 0, key: 'normal' },
    { line: 2, key: 'logit' },
  ],
  c08_cqr: [
    { line: 0, key: 'quantreg' },
    { line: 1, key: 'cqr' },
  ],
  c08_prob: [
    { line: 1, key: 'phi' },
    { line: 2, key: 'sigma' },
  ],
  c09_holdout: [{ line: 1, key: 'rmse' }],
  c09_caveat: [{ line: 2, key: 'mae' }],
  c09_prob: [
    { line: 1, key: 'logloss' },
    { line: 2, key: 'ece' },
  ],
};
