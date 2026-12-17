"""Hằng số hợp đồng dữ liệu dùng chung cho mọi giai đoạn Spark, huấn luyện và phục vụ."""

SCHEMA_VERSION = "5.2"

# Tổ hợp được hỗ trợ và ba môn cấu thành. Tổng điểm tổ hợp được tính lại từ điểm môn
# cho cả CT2006 và CT2018, vì nguồn CT2018 không có sẵn cột D07.
BLOCK_SUBJECTS = {
    "A00": ("Toan", "VatLy", "HoaHoc"),
    "A01": ("Toan", "VatLy", "NgoaiNgu"),
    "A02": ("Toan", "VatLy", "SinhHoc"),
    "B00": ("Toan", "HoaHoc", "SinhHoc"),
    "C00": ("NguVan", "LichSu", "DiaLy"),
    "C01": ("NguVan", "Toan", "VatLy"),
    "D01": ("Toan", "NguVan", "NgoaiNgu"),
    "D07": ("Toan", "HoaHoc", "NgoaiNgu"),
}
SUPPORTED_BLOCKS = tuple(sorted(BLOCK_SUBJECTS)) # ("A00", "A01", "A02", "B00", "C00", "C01", "D01", "D07")

PROGRAM_KEYS = ["school_id", "score_code", "score_year"]
CDF_COLUMNS = ["score_year", "block", "score_value", "candidate_count", "candidates_below",
               "total_candidates", "cdf_le", "rank_ge"]

# Biến mục tiêu của Modeler: phân vị điểm chuẩn của chương trình-năm (đặc tả mục 5.2).
TARGET = "cutoff_rank"

QUANTILES = (0.1, 0.5, 0.9)
Z_90 = 1.2815515655446004  # Phi^{-1}(0.9)

# Ngưỡng theo mức rủi ro mục tiêu của từng thí sinh (đặc tả D24): An toàn khi tỷ lệ đỗ thực tế (nhãn thay thế) của mọi dãy
# xác suất rộng 0,05 từ ngưỡng trở lên có cận dưới CI 95% >= 0,90; Rủi ro cao khi mọi dãy dưới ngưỡng có cận trên <= 0,50.
# Tính trên năm phát triển bằng scripts-processing/verify_spec_numbers.py (mục 6.7); kiểm lại sau mỗi bản phát hành.
DECISION_TIERS = (
    (0.91, "safe", "An toàn"),
    (0.31, "competitive", "Cạnh tranh"),
    (0.0, "risky", "Rủi ro cao"),
)
