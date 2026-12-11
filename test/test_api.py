"""Kiểm thử suy luận và HTTP API trên một bản phát hành tổng hợp nhỏ."""
import json
import threading
import urllib.error
import urllib.request

import pandas as pd
import pytest
from scipy.stats import norm

from admission_core.api import create_server
from admission_core.inference import Predictor
from admission_core.release import checksum
from conftest import FakeConfig


@pytest.fixture()
def release(tmp_path):
    root = tmp_path / "models"
    target = root / "releases" / "v1"
    target.mkdir(parents=True)
    common = {"school_id": "S1", "school_name": "Trường Một", "score_code": "P1", "program_name": "Kỹ thuật phần mềm",
              "major_name": "Kỹ thuật phần mềm", "major_group_name": "CNTT", "blocks": ["A00", "A01"],
              "offering_carried_forward": 1, "mu": 0.20, "q10": 0.15, "q50": 0.2, "q90": 0.25,
              "lo": 0.12, "hi": 0.28, "dist_mu": 0.20, "dist_sigma": 0.0624, "prog_prior": 0.2,
              "prog_lag1": 0.2, "cutoff_lag1": 24.0, "prog_history_years": 2, "score_prior_proxy_cdf": 1}
    pd.DataFrame([{**common, "score_year": 2026}]).to_parquet(target / "forecast.parquet")
    pd.DataFrame([{**common, "score_year": 2024, "cutoff_rank": 0.22, "cutoff_mean": 23.5, "holdout": True},
                  {**common, "score_year": 2025, "cutoff_rank": 0.18, "cutoff_mean": 24.0, "holdout": True}]).to_parquet(
        target / "backtest.parquet")
    pd.DataFrame([{"school_id": "S1", "score_code": "P1", "score_year": y, "cutoff_mean": m, "cutoff_rank": r,
                   "cutoff_rows": 1, "blocks": ["A00", "A01"]} for y, m, r in ((2024, 23.5, 0.22), (2025, 24.0, 0.18))]
                 ).to_parquet(target / "cutoff_history.parquet")
    scores = [10.0, 20.0, 24.0, 28.0]
    cdf = pd.DataFrame([{"score_year": y, "block": b, "score_value": s, "candidate_count": 1, "candidates_below": i,
                         "total_candidates": 4, "cdf_le": (i + 1) / 4, "rank_ge": 1 - i / 4}
                        for y in (2025,) for b in ("A00", "A01") for i, s in enumerate(scores)])
    cdf.to_parquet(target / "score_distribution.parquet")
    pd.DataFrame([{"keyword_type": "school", "keyword": "Trường Một", "year": 2025, "window_sum": 30.0,
                   "previous_sum": 20.0, "yoy": 0.4}]).to_parquet(target / "trends_yoy.parquet")
    metadata = {"version": "v1", "predictor": "lightgbm", "forecast_year": 2026, "trends_window_months": [1, 6],
                "distribution": {"space": "raw", "sigma_method": "interval"}}
    (target / "metadata.json").write_text(json.dumps(metadata), encoding="utf-8")
    manifest = {p.name: checksum(p) for p in target.iterdir()}
    (target / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (root / "current.json").write_text(json.dumps({"version": "v1", "path": "releases/v1"}), encoding="utf-8")
    return root


def test_rank_ge_and_probability(release):
    predictor = Predictor(release)
    assert predictor.rank(2025, "A00", 24.0) == pytest.approx(0.5)   # #{S >= 24} / 4
    assert predictor.rank(2025, "A00", 24.01) == pytest.approx(0.25)
    out = predictor.predict({"school_id": "S1", "score_code": "P1", "block": "A00", "total_score": 28.0})
    assert out["student_rank"]["basis"] == "proxy_cdf_2025" and out["flags"]["rank_from_proxy_cdf"]
    assert out["probability"] == pytest.approx(norm.cdf((0.20 - 0.25) / 0.0624))
    back = predictor.predict({"school_id": "S1", "score_code": "P1", "block": "A00", "total_score": 28.0,
                              "mode": "backtest", "year": 2025})
    assert back["student_rank"]["basis"] == "same_year_cdf" and back["actual"]["cutoff_rank"] == 0.18
    # Lịch sử điểm chuẩn luôn đi kèm: dự báo 2026 thấy 2024, 2025; backtest 2025 chỉ thấy 2024.
    assert [h["year"] for h in out["cutoff_history"]] == [2024, 2025]
    assert [h["year"] for h in back["cutoff_history"]] == [2024] and back["cutoff_history"][0]["cutoff_mean"] == 23.5
    # Lịch sử dự báo ngoài mẫu cũng luôn đi kèm, cùng quy tắc "chỉ các năm trước".
    assert [h["year"] for h in out["prediction_history"]] == [2024, 2025]
    assert [h["year"] for h in back["prediction_history"]] == [2024]
    first = out["prediction_history"][0]
    # 2024 không có phổ điểm trong bản phát hành tổng hợp nên không quy ra điểm; 2025 có.
    assert first["predicted_rank"] == pytest.approx(0.20) and first["predicted_score"] is None
    assert first["actual_rank"] == 0.22 and first["inside_interval"] and first["actual_cutoff_mean"] == 23.5
    assert out["prediction_history"][1]["predicted_score"] == 28.0


def test_cutoff_forecast_in_points(release):
    predictor = Predictor(release)
    # rank_ge trên phổ 2025: 10 -> 1, 20 -> 0.75, 24 -> 0.5, 28 -> 0.25; điểm = mức thấp nhất có rank_ge <= phân vị.
    assert predictor.score_at_rank(2025, "A00", 0.6) == 24.0 and predictor.score_at_rank(2025, "A00", 0.75) == 20.0
    out = predictor.predict({"school_id": "S1", "score_code": "P1", "block": "A00", "total_score": 20.0})
    forecast = out["cutoff_score_forecast"]
    # Trung vị 0.20 và khoảng [0.12; 0.28] đều dưới 0.25 nên quy về mức cao nhất của phổ điểm.
    assert forecast == {"cdf_year": 2025, "from_proxy_cdf": True, "median": 28.0, "interval_80": [28.0, 28.0]}


def test_rejects_block_not_offered(release):
    from admission_core.inference import PredictionError
    with pytest.raises(PredictionError):
        Predictor(release).predict({"school_id": "S1", "score_code": "P1", "block": "D01", "total_score": 20})


def test_tampered_artifact_is_refused(release):
    target = release / "releases" / "v1" / "forecast.parquet"
    target.write_bytes(target.read_bytes() + b"x")
    with pytest.raises(ValueError, match="toàn vẹn"):
        Predictor(release)


def test_http_endpoints(release, tmp_path):
    config = FakeConfig({"paths": {"models": "models", "reports": "reports"}}, tmp_path)
    server = create_server(config, port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}/api/v1"
    try:
        with urllib.request.urlopen(base + "/health") as response:
            assert json.load(response)["ready"] is True
            assert response.headers["Access-Control-Allow-Origin"] == "*"
        with urllib.request.urlopen(base + "/programs?q=phan+mem") as response:
            assert json.load(response)[0]["score_code"] == "P1"
        body = json.dumps({"items": [{"school_id": "S1", "score_code": "P1", "block": "A01", "total_score": 21},
                                     {"school_id": "S1", "score_code": "XX", "block": "A01", "total_score": 21}]})
        request = urllib.request.Request(base + "/predict/batch", body.encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(request) as response:
            results = json.load(response)["results"]
        assert results[0]["ok"] and not results[1]["ok"]
        with pytest.raises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(urllib.request.Request(base + "/predict", b"{}", {"Content-Type": "application/json"}))
        assert error.value.code == 400
    finally:
        server.shutdown()
        server.server_close()
