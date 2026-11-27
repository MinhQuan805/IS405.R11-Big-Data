"""Suy luận từ một bản phát hành đã kiểm tra checksum.

Dự báo (mu, khoảng, sigma) của mọi chương trình năm dự báo được tính sẵn khi phát hành.
Lúc phục vụ chỉ còn: tra phân vị thí sinh trên CDF (O(log n)) và áp công thức Module 4.
"""
import json
import math
from time import perf_counter

import numpy as np
import pandas as pd

from admission_core.contracts import SUPPORTED_BLOCKS
from admission_core.cleaner.text import normalize_title
from admission_core.probability import admission_probability, decision_tier
from admission_core.release import resolve_release
from admission_core.modeler.training import from_space


class PredictionError(ValueError):
    """Lỗi nghiệp vụ khi dự báo, mang mã trạng thái HTTP để API trả về."""
    def __init__(self, message, status=422):
        """Args:
            message: thông báo lỗi cho người dùng.
            status: mã HTTP (400 request sai, 404 không tìm thấy, 422 chương trình không xét tổ hợp).
        """
        super().__init__(message)
        self.status = status


def _clean(value):
    """Chuyển một giá trị về kiểu JSON hợp lệ.

    Args:
        value: giá trị bất kỳ.

    Returns:
        
        float (None nếu NaN hoặc vô cực), int, list (với mảng numpy, list, tuple), hoặc giữ nguyên.
    """
    if isinstance(value, (np.floating, float)):
        return None if not math.isfinite(float(value)) else float(value)
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.ndarray):
        return [_clean(v) for v in value.tolist()]
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value]
    return value


class Predictor:
    """Bộ suy luận nạp một bản phát hành đã kiểm tra checksum và phục vụ Module 2, Module 4 và danh mục."""
    def __init__(self, models_root):
        """Nạp bản phát hành hiện hành: metadata, forecast, backtest, CDF và Trends.

        Args:
            models_root: thư mục models chứa current.json.

        Lỗi:
            Các lỗi của resolve_release khi bản phát hành không tồn tại hoặc không toàn vẹn.
        """
        self.release = resolve_release(models_root)
        self.metadata = json.loads((self.release / "metadata.json").read_text(encoding="utf-8"))
        self.forecast = pd.read_parquet(self.release / "forecast.parquet")
        self.backtest = pd.read_parquet(self.release / "backtest.parquet")
        for frame in (self.forecast, self.backtest):
            frame["blocks"] = frame["blocks"].map(list)
            frame["search_key"] = (frame.school_name.map(normalize_title) + " " +
                                   frame.program_name.map(normalize_title) + " " + frame.score_code.str.lower())
        self.forecast_index = self.forecast.set_index(["school_id", "score_code"])
        self.backtest_index = self.backtest.set_index(["school_id", "score_code", "score_year"])
        cdf = pd.read_parquet(self.release / "score_distribution.parquet")
        self.cdf = {(int(y), b): (g.score_value.to_numpy(), g.candidates_below.to_numpy(), int(g.total_candidates.iloc[0]))
                    for (y, b), g in cdf.groupby(["score_year", "block"])}
        self.cdf_years = sorted({year for year, _ in self.cdf})
        self.trends = pd.read_parquet(self.release / "trends_yoy.parquet")

    # ----- Module 2 -----
    def rank(self, year: int, block: str, score: float) -> float:
        """Phân vị thí sinh rank_ge = 1 - #{score < điểm}/N, tra bằng tìm kiếm nhị phân O(log n).

        Args:
            year: năm phổ điểm.
            block: mã tổ hợp.
            score: tổng điểm của thí sinh.

        Returns:
        
            rank_ge trong [0, 1].

        Lỗi:
            PredictionError (422) nếu không có phổ điểm của (year, block).
        """
        key = (int(year), block)
        if key not in self.cdf:
            raise PredictionError(f"Không có phổ điểm năm {year} cho tổ hợp {block}")
        scores, below, total = self.cdf[key]
        index = int(np.searchsorted(scores, score, side="left"))
        count_below = below[index] if index < len(scores) else total
        return float(1 - count_below / total)

    def cdf_curve(self, year: int, block: str, points: int = 241) -> dict:
        """Đường rank_ge theo điểm trên lưới đều [0, 30], dùng để vẽ biểu đồ.

        Args:
            year: năm phổ điểm.
            block: mã tổ hợp.
            points: số điểm của lưới.

        Returns:
        
            dict year, block, total_candidates, points (danh sách {score, rank_ge}).

        Lỗi:
            PredictionError (404) nếu không có phổ điểm của (year, block).
        """
        key = (int(year), block)
        if key not in self.cdf:
            raise PredictionError(f"Không có phổ điểm năm {year} cho tổ hợp {block}", 404)
        grid = np.round(np.linspace(0, 30, points), 3)
        return {"year": int(year), "block": block, "total_candidates": self.cdf[key][2],
                "points": [{"score": float(s), "rank_ge": self.rank(year, block, float(s))} for s in grid]}

    # ----- Module 4 -----
    def predict(self, request: dict) -> dict:
        """Một dự báo xác suất trúng tuyển (Module 4) cho một thí sinh và một chương trình.

        Args:
            request: dict gồm
                school_id, score_code, block: định danh chương trình và tổ hợp (bắt buộc);
                total_score (điểm trong [0, 30]) hoặc rank (phân vị trong [0, 1]);
                mode: "forecast" (mặc định) hoặc "backtest";
                cdf_year: năm phổ điểm để tra phân vị (forecast; mặc định năm phổ điểm mới nhất);
                year: năm holdout (bắt buộc khi backtest).

        Returns:
        
            dict gồm student_rank, cutoff_percentile_forecast, probability, tier, scenario, flags, predictor,
            model_version, latency_ms, và actual khi backtest.

        Lỗi:
            PredictionError: 400 request sai, 404 không có dự báo cho chương trình, 422 chương trình không xét tổ hợp
            hoặc thiếu phổ điểm.
        """
        started = perf_counter()
        if not isinstance(request, dict):
            raise PredictionError("Request phải là JSON object", 400)
        for name in ("school_id", "score_code", "block"):
            if not isinstance(request.get(name), str) or not request[name].strip():
                raise PredictionError(f"{name} phải là chuỗi không rỗng", 400)
        block = request["block"].strip().upper()
        if block not in SUPPORTED_BLOCKS:
            raise PredictionError(f"Tổ hợp {block} chưa được hỗ trợ", 400)
        mode = request.get("mode", "forecast")
        school_id, score_code = request["school_id"].strip(), request["score_code"].strip()
        if mode == "forecast":
            year = int(self.metadata["forecast_year"])
            key = (school_id, score_code)
            if key not in self.forecast_index.index:
                raise PredictionError("Không có dự báo cho chương trình này", 404)
            row = self.forecast_index.loc[key]
            cdf_year = int(request.get("cdf_year") or self.cdf_years[-1])
        elif mode == "backtest":
            year = request.get("year")
            if isinstance(year, bool) or not isinstance(year, int):
                raise PredictionError("year phải là số nguyên ở chế độ backtest", 400)
            key = (school_id, score_code, year)
            if key not in self.backtest_index.index:
                raise PredictionError("Không có dự báo ngoài mẫu cho chương trình-năm này", 404)
            row = self.backtest_index.loc[key]
            cdf_year = year
        else:
            raise PredictionError("mode phải là forecast hoặc backtest", 400)
        if block not in row.blocks:
            raise PredictionError(f"Chương trình không xét tổ hợp {block}", 422)

        if request.get("rank") is not None:
            rank = request["rank"]
            if isinstance(rank, bool) or not isinstance(rank, (int, float)) or not 0 <= rank <= 1:
                raise PredictionError("rank phải thuộc [0, 1]", 400)
            rank, basis = float(rank), "user_supplied_rank"
        else:
            score = request.get("total_score")
            if isinstance(score, bool) or not isinstance(score, (int, float)) or not math.isfinite(score) \
                    or not 0 <= score <= 30:
                raise PredictionError("total_score phải thuộc [0, 30]", 400)
            rank = self.rank(cdf_year, block, float(score))
            basis = "same_year_cdf" if cdf_year == year else f"proxy_cdf_{cdf_year}"

        space = self.metadata["distribution"]["space"]
        dist_mu, dist_sigma = float(row.dist_mu), float(row.dist_sigma)
        probability = admission_probability(rank, dist_mu, dist_sigma, space)
        median = float(from_space(dist_mu, space))
        result = {
            "mode": mode, "year": int(year), "school_id": school_id, "school_name": row.school_name,
            "score_code": score_code, "program_name": row.program_name, "block": block,
            "student_rank": {"rank_ge": rank, "cdf_year": cdf_year if basis != "user_supplied_rank" else None,
                             "basis": basis},
            "cutoff_percentile_forecast": {"mu": float(row.mu), "median": median,
                                           "interval_80": [float(row.lo), float(row.hi)],
                                           "distribution": {"space": space, "mu": dist_mu, "sigma": dist_sigma}},
            "probability": probability, "tier": decision_tier(probability),
            # lo là kịch bản cạnh tranh nhất (cutoff_rank nhỏ), hi là kịch bản hạ nhiệt (cutoff_rank lớn).
            "scenario": ("passes_even_competitive" if rank <= row.lo
                         else "fails_even_relaxed" if rank > row.hi else "within_interval"),
            "flags": {"is_new_program": bool(row.is_new_program),
                      "offering_carried_forward": bool(row.get("offering_carried_forward", 0)),
                      "rank_from_proxy_cdf": basis.startswith("proxy")},
            "predictor": self.metadata["predictor"], "model_version": self.metadata["version"],
        }
        if mode == "backtest":
            actual = float(row.cutoff_rank)
            result["actual"] = {"cutoff_rank": actual, "cutoff_mean": _clean(row.cutoff_mean),
                                "admitted_proxy": bool(rank <= actual)}
        result["latency_ms"] = (perf_counter() - started) * 1000
        return _clean_dict(result)

    # ----- danh mục -----
    def schools(self) -> list:
        """Danh sách trường có trong năm dự báo.

        Returns:
        
            Danh sách dict school_id, school_name, programs (số chương trình), sắp theo tên trường.
        """
        grouped = self.forecast.groupby(["school_id", "school_name"]).size().reset_index(name="programs")
        return grouped.sort_values("school_name").to_dict("records")

    def programs(self, school_id=None, query=None, mode="forecast", year=None, limit=200) -> list:
        """Tìm chương trình theo trường và từ khóa.

        Args:
            school_id: lọc theo trường; None thì không lọc.
            query: từ khóa; mọi từ (đã chuẩn hóa) phải xuất hiện trong tên trường, tên chương trình hoặc mã.
            mode: "forecast" (năm dự báo) hoặc "backtest" (các năm holdout).
            year: lọc năm khi backtest.
            limit: số kết quả tối đa.

        Returns:
        
            Danh sách dict thông tin chương trình kèm mu, lo, hi (thêm cutoff_rank, cutoff_mean khi backtest).
        """
        frame = self.forecast if mode == "forecast" else self.backtest
        if mode == "backtest" and year is not None:
            frame = frame.loc[frame.score_year == int(year)]
        if school_id:
            frame = frame.loc[frame.school_id == school_id]
        if query:
            for token in normalize_title(query).split():
                frame = frame.loc[frame.search_key.str.contains(token, regex=False)]
        columns = ["school_id", "school_name", "score_code", "program_name", "score_year", "major_name",
                   "major_group_name", "blocks", "mu", "lo", "hi", "is_new_program"]
        if mode == "backtest":
            columns += ["cutoff_rank", "cutoff_mean"]
        return [_clean_dict(r) for r in frame[columns].head(limit).to_dict("records")]

    def trend_series(self, keyword_type: str, keyword: str) -> dict:
        """Chuỗi window_sum và yoy theo năm của một từ khóa.

        Args:
            keyword_type: "school", "major" hoặc "major_group".
            keyword: từ khóa.

        Returns:
        
            dict keyword_type, keyword, window_months, years (danh sách {year, window_sum, previous_sum, yoy}).
        """
        frame = self.trends.loc[(self.trends.keyword_type == keyword_type) & (self.trends.keyword == keyword)]
        return {"keyword_type": keyword_type, "keyword": keyword,
                "window_months": self.metadata["trends_window_months"],
                "years": [_clean_dict(r) for r in frame.sort_values("year")[
                    ["year", "window_sum", "previous_sum", "yoy"]].to_dict("records")]}

    def trend_keywords(self, keyword_type: str) -> list:
        """Danh sách từ khóa Trends của một loại.

        Args:
            keyword_type: "school", "major" hoặc "major_group".

        Returns:
        
            Danh sách từ khóa đã sắp xếp.
        """
        return sorted(self.trends.loc[self.trends.keyword_type == keyword_type, "keyword"].unique().tolist())


def _clean_dict(value):
    """Áp _clean đệ quy cho dict và list lồng nhau.

    Args:
        value: dict, list hoặc giá trị đơn.

    Returns:
        
        Bản sao đã làm sạch.
    """
    if isinstance(value, dict):
        return {k: _clean_dict(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_clean_dict(v) for v in value]
    return _clean(value)
