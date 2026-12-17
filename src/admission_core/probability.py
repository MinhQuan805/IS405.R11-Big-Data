"""Module 4: xác suất trúng tuyển probability = P(cutoff_rank >= student_rank)
với cutoff_rank ~ N(mu, sigma^2).

    probability(student_rank) = 1 - Phi((student_rank - mu) / sigma) = Phi((mu - student_rank) / sigma)

Đặc tả gán nhãn đỗ/trượt proxy_admitted cho hậu kiểm. Dữ liệu không có kết quả từng thí sinh, nên hậu kiểm
dùng nhãn thay thế trên các năm ngoài mẫu: với chương trình program có cutoff_rank thực tế và một phân vị
thí sinh student_rank, proxy_admitted = 1{student_rank <= cutoff_rank_program}. Điều này đúng với định nghĩa
đỗ score >= cutoff <=> rank_ge(score) <= rank_ge(cutoff) (bỏ qua
trường hợp thí sinh trùng điểm hoặc có điểm ưu tiên).
"""
import math

import numpy as np
from scipy.stats import norm

from admission_core.contracts import DECISION_TIERS, Z_90


LOGIT_EPS = 1e-4


def transform_rank(rank, space: str):
    """Đưa phân vị thí sinh student_rank về không gian của phân phối cutoff_rank (raw hoặc logit).

    Args:
        rank: phân vị trong [0, 1] (số hoặc mảng).
        space: "raw" (giữ nguyên) hoặc "logit" (kẹp về [LOGIT_EPS, 1 - LOGIT_EPS] rồi lấy ln(r / (1 - r))).

    Returns:
        
        numpy array cùng hình dạng với `rank`.
    """
    r = np.asarray(rank, dtype=float)
    if space == "raw":
        return r
    r = np.clip(r, LOGIT_EPS, 1 - LOGIT_EPS)
    return np.log(r / (1 - r))


def admission_probability(rank: float, mu: float, sigma: float, space: str = "raw") -> float:
    """Xác suất trúng tuyển P(cutoff_rank >= student_rank) = Phi((mu - T(student_rank)) / sigma).

    Với space="logit", mu và sigma thuộc thang logit(cutoff_rank); vì logit đồng biến,
    P(cutoff_rank >= student_rank) = P(logit(cutoff_rank) >= logit(student_rank))
                                   = Phi((mu - logit(student_rank)) / sigma).

    Args:
        rank: phân vị của thí sinh (student_rank) trong [0, 1].
        mu: trung bình phân phối dự báo trong không gian `space`.
        sigma: độ lệch chuẩn phân phối dự báo, > 0.
        space: "raw" hoặc "logit".

    Returns:
        
        Xác suất trong [0, 1].

    Lỗi:
        ValueError nếu tham số không hữu hạn, rank ngoài [0, 1], sigma <= 0, hoặc mu ngoài [0, 1] khi space="raw".
    """
    for value in (rank, mu, sigma):
        if not math.isfinite(value):
            raise ValueError("Tham số xác suất phải hữu hạn")
    if not 0 <= rank <= 1 or sigma <= 0 or (space == "raw" and not 0 <= mu <= 1):
        raise ValueError("Phân vị phải thuộc [0,1] và sigma > 0")
    return float(norm.cdf((mu - float(transform_rank(rank, space))) / sigma))


def sigma_from_interval(lo, hi):
    """Độ lệch chuẩn của phân phối chuẩn có khoảng trung tâm 80% là [lo, hi]: (hi - lo) / (2 * Phi^-1(0.9)).

    Args:
        lo: cận dưới khoảng 80% (số hoặc mảng).
        hi: cận trên khoảng 80% (số hoặc mảng).

    Returns:
        
        numpy array sigma, tối thiểu 1e-4 để tránh sigma bằng 0.
    """
    return np.maximum((np.asarray(hi) - np.asarray(lo)) / (2 * Z_90), 1e-4)


def decision_tier(probability: float) -> dict:
    """Phân tầng nguyện vọng chỉ dựa trên xác suất, theo các ngưỡng trong DECISION_TIERS.

    Args:
        probability: xác suất trúng tuyển trong [0, 1].

    Returns:
        
        dict {"code", "label"}: safe/"An toàn" (>= 0.91), competitive/"Cạnh tranh" (>= 0.31), risky/"Rủi ro cao" (D24).

    Lỗi:
        ValueError nếu probability < 0.
    """
    for threshold, code, label in DECISION_TIERS:
        if probability >= threshold:
            return {"code": code, "label": label}
    raise ValueError("Xác suất không hợp lệ")


# Phân vị của một thí sinh ngẫu nhiên phân phối đều trên [0, 1], nên lưới đều tương ứng trọng số theo dân số thí sinh.
RANK_GRID = np.round(np.arange(0.01, 1.0, 0.01), 2)
# Lưới log: trọng số bằng nhau cho mỗi bậc độ lớn, nhấn vào vùng thí sinh điểm cao.
LOG_RANK_GRID = np.logspace(-4, np.log10(0.99), 60)


def _grid_probabilities(mu, sigma, actual, grid, space):
    """Ma trận xác suất dự báo (kẹp vào [1e-6, 1 - 1e-6]) và nhãn thay thế, mỗi dòng một chương trình, mỗi cột một điểm lưới.

    Args:
        mu, sigma, actual: mảng theo chương trình (mu, sigma trong không gian `space`).
        grid: lưới student_rank.
        space: "raw" hoặc "logit".

    Returns:
        (p, y): hai mảng kích thước (số chương trình, số điểm lưới).
    """
    mu, sigma, actual = (np.asarray(x, dtype=float)[:, None] for x in (mu, sigma, actual))
    r = np.asarray(grid, dtype=float)[None, :]
    p = np.clip(norm.cdf((mu - transform_rank(r, space)) / sigma), 1e-6, 1 - 1e-6)
    return p, (r <= actual).astype(float)


def row_log_loss(mu, sigma, actual, grid=RANK_GRID, space="raw") -> np.ndarray:
    """Log loss của từng chương trình, trung bình trên lưới; trung bình của mảng này là log_loss của calibration_table.

    Dùng để bootstrap theo trường khi so hai phân phối (đặc tả D21).

    Args:
        mu, sigma, actual: như calibration_table.
        grid: lưới student_rank.
        space: "raw" hoặc "logit".

    Returns:
        numpy array log loss theo chương trình.
    """
    p, y = _grid_probabilities(mu, sigma, actual, grid, space)
    return -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p), axis=1)


def calibration_table(mu, sigma, actual, grid=RANK_GRID, bins=10, space="raw") -> dict:
    """Brier, log loss và bảng tin cậy cho nhãn thay thế proxy_admitted = 1{student_rank <= cutoff_rank}
    trên lưới phân vị student_rank.

    Mỗi chương trình được ghép với mọi điểm của lưới (student_rank ảo). Xác suất dự đoán được kẹp vào [1e-6, 1 - 1e-6]
    trước khi tính log loss.

    Args:
        mu: mảng trung bình phân phối dự báo của từng chương trình, trong không gian `space`.
        sigma: mảng độ lệch chuẩn tương ứng.
        actual: mảng cutoff_rank thực tế của từng chương trình.
        grid: lưới student_rank, mặc định RANK_GRID (0.01..0.99).
        bins: số bin của bảng tin cậy.
        space: "raw" hoặc "logit".

    Returns:
        
        dict brier, log_loss, ece, pairs (số cặp chương trình × điểm lưới) và reliability (danh sách bin với
        bin_low, bin_high, count, mean_predicted, observed_rate).
    """
    p, y = (values.ravel() for values in _grid_probabilities(mu, sigma, actual, grid, space))
    edges = np.linspace(0, 1, bins + 1)
    index = np.clip(np.digitize(p, edges) - 1, 0, bins - 1)
    table = []
    for b in range(bins):
        mask = index == b
        if mask.any():
            table.append({"bin_low": float(edges[b]), "bin_high": float(edges[b + 1]), "count": int(mask.sum()),
                          "mean_predicted": float(p[mask].mean()), "observed_rate": float(y[mask].mean())})
    ece = sum(row["count"] * abs(row["mean_predicted"] - row["observed_rate"]) for row in table) / len(p)
    return {"brier": float(np.mean((p - y) ** 2)),
            "log_loss": float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))),
            "ece": float(ece), "pairs": int(len(p)), "reliability": table}
