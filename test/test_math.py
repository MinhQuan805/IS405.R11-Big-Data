"""Kiểm thử thuần toán (không cần Spark): Module 4, conformal, bootstrap, cửa sổ thời gian."""
import numpy as np
import pandas as pd
import pytest
from scipy.stats import norm

from admission_core.probability import admission_probability, calibration_table, decision_tier, sigma_from_interval
from admission_core.modeler.training import (SeedEnsemble, fit_model, bootstrap_rmse_gain, calibrate, conformal_quantile,
                                             expanding_predictions, predict_model, to_space)


def test_probability_formula_matches_phi():
    assert admission_probability(0.10, 0.20, 0.05) == pytest.approx(norm.cdf(2.0))
    assert admission_probability(0.20, 0.20, 0.05) == pytest.approx(0.5)


def test_probability_decreases_as_rank_worsens():
    values = [admission_probability(r, 0.3, 0.08) for r in np.linspace(0, 1, 21)]
    assert all(a >= b for a, b in zip(values, values[1:]))


def test_logit_space_probability_is_logit_normal_survival():
    # logit(cutoff_rank) ~ N(mu, sigma^2)  =>  P(cutoff_rank >= student_rank) = Phi((mu - logit(student_rank))/sigma)
    mu, s, r = -3.0, 0.8, 0.03
    expected = 1 - norm.cdf((np.log(r / (1 - r)) - mu) / s)
    assert admission_probability(r, mu, s, "logit") == pytest.approx(expected)
    values = [admission_probability(x, mu, s, "logit") for x in np.linspace(0, 1, 41)]
    assert all(a >= b for a, b in zip(values, values[1:]))


def test_space_round_trip_and_monotone():
    from admission_core.modeler.training import from_space, to_space
    r = np.array([0.001, 0.02, 0.4, 0.97])
    assert np.allclose(from_space(to_space(r, "logit"), "logit"), r)
    assert np.all(np.diff(to_space(r, "logit")) > 0)


@pytest.mark.parametrize("bad",[(-0.1, 0.2, 0.1), (0.1, 1.2, 0.1), (0.1, 0.2, 0.0), (float("nan"), 0.2, 0.1)])
def test_probability_rejects_invalid(bad):
    with pytest.raises(ValueError):
        admission_probability(*bad)


def test_tiers_do_not_overlap():
    assert decision_tier(0.80)["code"] == "safe"
    assert decision_tier(0.7999)["code"] == "competitive"
    assert decision_tier(0.50)["code"] == "competitive"
    assert decision_tier(0.4999)["code"] == "risky"


def test_sigma_from_interval_recovers_normal_sd():
    lo, hi = norm.ppf(0.1, 0.4, 0.07), norm.ppf(0.9, 0.4, 0.07)
    assert float(sigma_from_interval(lo, hi)) == pytest.approx(0.07)


def test_conformal_quantile_finite_sample_rank():
    scores = np.arange(1, 10, dtype=float)  # n = 9, ceil(10 * 0.8) = 8
    assert conformal_quantile(scores, 0.8) == 8.0


def test_calibration_perfect_model_is_well_calibrated():
    rng = np.random.default_rng(0)
    mu = rng.uniform(0.1, 0.9, 4000)
    actual = np.clip(mu + rng.normal(0, 0.05, mu.size), 0, 1)
    table = calibration_table(mu, np.full(mu.size, 0.05), actual)
    assert table["ece"] < 0.02


def test_conformal_interval_reaches_nominal_coverage_on_exchangeable_years():
    rng = np.random.default_rng(1)
    frames = []
    for year in range(2018, 2026):
        y = rng.uniform(0, 1, 3000)
        # phân vị dự báo quá hẹp (độ bao phủ thô thấp), conformal phải nới ra
        frames.append(pd.DataFrame({"score_year": year, "cutoff_rank": y, "mu": y + rng.normal(0, 0.1, y.size),
                                    "q10": y + rng.normal(0, 0.1, y.size) - 0.02,
                                    "q90": y + rng.normal(0, 0.1, y.size) + 0.02}))
    calibrated = calibrate(pd.concat(frames, ignore_index=True), 0.8)
    coverage = ((calibrated.cutoff_rank >= calibrated.q10 - calibrated.conformal_q) &
                (calibrated.cutoff_rank <= calibrated.q90 + calibrated.conformal_q)).mean()
    raw = ((calibrated.cutoff_rank >= calibrated.q10) & (calibrated.cutoff_rank <= calibrated.q90)).mean()
    assert raw < 0.5 and abs(coverage - 0.8) < 0.02


def test_bootstrap_gain_sign():
    rng = np.random.default_rng(2)
    y = rng.uniform(0, 1, 2000)
    frame = pd.DataFrame({"school_id": rng.integers(0, 80, y.size).astype(str), "cutoff_rank": y,
                          "prog_prior": y + rng.normal(0, 0.2, y.size), "mu": y + rng.normal(0, 0.1, y.size)})
    result = bootstrap_rmse_gain(frame, 200, 0)
    assert result["ci_low"] > 0


def test_expanding_predictions_never_train_on_test_or_future_year():
    # Đặc trưng "leak" bằng chính nhãn chỉ ở các năm >= 2022. Nếu mô hình học từ năm kiểm tra hoặc tương lai,
    # dự báo năm 2022 sẽ gần như hoàn hảo; khi đúng giao thức, mô hình chưa từng thấy quan hệ đó.
    rng = np.random.default_rng(3)
    rows = []
    for year in range(2017, 2024):
        y = rng.uniform(0, 1, 400)
        leak = np.where(year >= 2022, y, 0.5)
        rows.append(pd.DataFrame({"school_id": "S", "score_code": np.arange(400).astype(str), "score_year": year,
                                  "cutoff_rank": y, "prog_prior": 0.5, "leak": leak}))
    data = pd.concat(rows, ignore_index=True)
    pred = expanding_predictions(data, ["leak"], {"n_estimators": 50}, [2022], quantiles=False)
    assert np.sqrt(np.mean((pred.cutoff_rank - pred.mu) ** 2)) > 0.2


def test_seed_ensemble_averages_members_and_fit_model_uses_seeds():
    rng = np.random.default_rng(4)
    X = pd.DataFrame({"a": rng.uniform(size=500), "b": rng.uniform(size=500)})
    y = X.a + rng.normal(0, 0.1, 500)
    settings = {"n_estimators": 30, "subsample": 0.8, "subsample_freq": 1, "colsample_bytree": 0.8, "verbosity": -1}
    ensemble = SeedEnsemble([1, 2, 3], **settings).fit(X, y)
    members = np.array([m.predict(X) for m in ensemble.models])
    assert np.allclose(ensemble.predict(X), members.mean(axis=0))
    assert not np.allclose(members[0], members[1])  # các seed thật sự khác nhau
    data = X.assign(cutoff_rank=y.clip(0, 1), prog_prior=0.5)
    model = fit_model(data, ["a", "b"], {**settings, "seeds": [7, 8]})
    assert model.seeds == (7, 8) and len(model.models) == 2


def test_target_is_change_from_lag1_so_null_model_is_lag1():
    # Nhãn đúng bằng prog_prior ở mọi dòng: phần thay đổi luôn bằng 0, nên dự báo phải trùng lag-1 trong cả hai không gian,
    # kể cả với prog_prior nằm ngoài vùng giá trị đã học (cây không cần ngoại suy).
    rng = np.random.default_rng(5)
    prior = rng.uniform(0.05, 0.6, 600)
    data = pd.DataFrame({"prog_prior": prior, "cutoff_rank": prior, "x": rng.normal(size=600)})
    test = pd.DataFrame({"prog_prior": [0.9, 0.95], "x": [0.0, 1.0]})
    settings = {"n_estimators": 20, "verbosity": -1, "seeds": [1]}
    for space in ("raw", "logit"):
        model = fit_model(data, ["prog_prior", "x"], settings, space=space)
        assert np.allclose(predict_model(model, test, ["prog_prior", "x"], space), to_space(test.prog_prior, space))
