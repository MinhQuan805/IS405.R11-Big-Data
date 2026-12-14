"""Sinh scripts-processing/notebooks/model-training.ipynb từ mã nguồn (chạy từ thư mục gốc dự án, rồi jupyter nbconvert --execute)."""
import nbformat as nbf

cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s.strip()))
code = lambda s: cells.append(nbf.v4.new_code_cell(s.strip()))

md(r"""
# Hiệu chỉnh và đánh giá mô hình (Modeler)

Notebook hiệu chỉnh các thành phần của mô hình trên dữ liệu tham chiếu (`prototype.py`) và đánh giá một lần trên holdout.
Kết quả được ghi vào mục "Kết quả hiệu chỉnh" của `docs/problem-specification.md` và dùng làm cấu hình cho Modeler bằng Spark.

| Bước | Hiệu chỉnh gì | Tiêu chí | Dữ liệu dùng để quyết định |
| --- | --- | --- | --- |
| 1 | Tập đặc trưng | RMSE ngoài mẫu, nhận khi cận dưới CI bootstrap 95% của mức giảm > 0 | năm phát triển |
| 2 | Siêu tham số LightGBM | RMSE ngoài mẫu | năm phát triển |
| 3 | Không gian phân phối (raw, logit) và cách tính $\sigma$ | log loss của xác suất trên nhãn thay thế | năm phát triển |
| 4 | Khoảng 80% (CQR) | độ bao phủ thực nghiệm từng năm | năm phát triển |
| 5 | Đánh giá cuối | so với mốc lag-1 và độ bao phủ (chỉ báo cáo, không có cổng chất lượng) | holdout (một lần) |
| 6 | Kiểm chứng năm dự báo | sai số điểm chuẩn thô so với điểm chuẩn thật đã công bố | năm dự báo |

Tập ứng viên của bước 1 là cả bể 38 đặc trưng; kết luận của `feature-analysis.ipynb` chỉ để mô tả, không lọc (đặc tả D20).

**Mục tiêu học** (đặc tả D19): mọi mô hình học phần thay đổi so với lag-1, $g(	ext{cutoff\_rank}) - g(	ext{prog\_prior})$, trong
không gian $g$ của chính nó (thang thô cho mô hình điểm; thô hoặc logit cho mô hình phân phối), và dự báo
$g^{-1}(g(	ext{prog\_prior}) + \hat f)$. Mô hình rỗng có $\hat f$ là hằng số: mức thay đổi trung bình của các năm học.
""")

code(r"""
import json, sys, time, warnings
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

warnings.filterwarnings("ignore")
ROOT = Path.cwd()
while not (ROOT / "config" / "pipeline.yaml").exists():
    ROOT = ROOT.parent
sys.path.insert(0, str(ROOT / "scripts-processing" / "notebooks"))
import prototype as P
from admission_core.probability import LOG_RANK_GRID, calibration_table

pd.set_option("display.width", 200); pd.set_option("display.max_columns", 40)
ref = P.load_reference()
config, lookup, rows, gold = ref["config"], ref["lookup"], ref["rows"], ref["gold"]
ev = config["evaluation"]
DEV, HOLD = list(ev["development_years"]), list(ev["holdout_years"])
LEVEL, REPS, SEED = float(ev["interval_level"]), int(ev["bootstrap_reps"]), int(ev["seed"])
BASE_PARAMS = dict(config["model"]["params"])
analysis = json.loads((config.path("reports") / "feature_analysis.json").read_text(encoding="utf-8"))
data = gold[gold.cutoff_rank.notna()].reset_index(drop=True)
print("Dòng có nhãn:", len(data), "| năm phát triển:", DEV, "| holdout:", HOLD)
""")

md(r"""
## 0. Vì sao không dùng K-fold ngẫu nhiên
Cùng đặc trưng nền, so sánh K-fold ngẫu nhiên với cửa sổ mở rộng theo năm trên các năm phát triển. K-fold cho phép mô hình
học từ chính chương trình đó ở năm sau, nên sai số bị đánh giá thấp.
""")
code(r"""
from sklearn.model_selection import KFold
import lightgbm as lgb
pool = [f["feature"] for f in analysis["features"]]
dev_part = data[data.score_year <= max(DEV)].reset_index(drop=True)
mask = dev_part.score_year.isin(DEV)
kfold = np.zeros(len(dev_part))
for tr, te in KFold(5, shuffle=True, random_state=SEED).split(dev_part):
    m = P.SeedEnsemble(**P.BASE_PARAMS, **BASE_PARAMS).fit(dev_part.iloc[tr][pool],
                                                           dev_part.iloc[tr].cutoff_rank - dev_part.iloc[tr].prog_prior)
    kfold[te] = np.clip(dev_part.iloc[te].prog_prior.to_numpy() + m.predict(dev_part.iloc[te][pool]), 0, 1)
expanding = P.expanding_oof(dev_part, pool, BASE_PARAMS, DEV)
print(f"RMSE trên năm phát triển, toàn bộ bể: K-fold ngẫu nhiên {P.rmse(dev_part.cutoff_rank[mask], kfold[mask]):.5f} | "
      f"cửa sổ theo năm {P.rmse(dev_part.cutoff_rank[mask], expanding[mask]):.5f}")
""")

md(r"""
## 1. Chọn đặc trưng
Ứng viên là **cả 38 đặc trưng** (đặc tả D20). Bắt đầu từ **mô hình rỗng**: lag-1 cộng mức thay đổi trung bình của các năm
học. Mỗi vòng thử thêm từng ứng viên còn lại và chọn ứng viên giảm RMSE ngoài mẫu nhiều nhất. Ứng viên chỉ được nhận khi cận
dưới CI bootstrap 95% của mức giảm > 0, và điều này vẫn đúng khi huấn luyện lại với từng bộ seed trong
`model.selection_check_seeds` (kiểm tra độ dao động do huấn luyện lại). Mỗi bước ghi thêm mức cải thiện so với lag-1.
""")
code(r"""
candidates = list(P.ALL_FEATURES)
CHECK_SEEDS = [tuple(int(x) for x in seeds) for seeds in config["model"]["selection_check_seeds"]]
dev_mask = dev_part.score_year.isin(DEV)
y, clusters = dev_part.cutoff_rank[dev_mask], dev_part.school_id[dev_mask]
lag1 = dev_part.prog_prior[dev_mask]
started = time.perf_counter()

def oof_with_seeds(features, params, seeds=None):
    if seeds is None:
        return P.expanding_oof(dev_part, features, params, DEV)[dev_mask]
    saved, P.SEEDS = P.SEEDS, seeds
    try:
        return P.expanding_oof(dev_part, features, params, DEV)[dev_mask]
    finally:
        P.SEEDS = saved

def forward_select(params):
    # Chọn tiến dần từ mô hình rỗng trên năm phát triển; trả về (đặc trưng đã chọn, các bước). Cùng quy trình với
    # admission_core.modeler.training.forward_feature_selection.
    selected = []
    current = oof_with_seeds(selected, params)
    steps = [{"added": "base", "features": [], "rmse": P.rmse(y, current),
              "vs_lag1": P.cluster_bootstrap_gain(y, lag1, current, clusters, REPS, SEED)}]
    remaining = list(candidates)
    while remaining:
        trials = {}
        for name in remaining:
            pred = oof_with_seeds(selected + [name], params)
            trials[name] = (P.cluster_bootstrap_gain(y, current, pred, clusters, REPS, SEED), pred)
        best = max(trials, key=lambda n: trials[n][0]["gain"])
        stats_best, pred_best = trials[best]
        step = {"best": best, **stats_best, "candidates": {n: round(t[0]["gain"], 6) for n, t in trials.items()}}
        step["seed_check"] = [] if stats_best["ci_low"] <= 0 else [
            {"seeds": list(seeds), **P.cluster_bootstrap_gain(y, oof_with_seeds(selected, params, seeds),
                                                              oof_with_seeds(selected + [best], params, seeds),
                                                              clusters, REPS, SEED)} for seeds in CHECK_SEEDS]
        if stats_best["ci_low"] <= 0 or any(c["ci_low"] <= 0 for c in step["seed_check"]):
            step["added"] = None
            steps.append(step)
            break
        selected.append(best); remaining.remove(best); current = pred_best
        step.update({"added": best, "rmse": P.rmse(y, current),
                     "vs_lag1": P.cluster_bootstrap_gain(y, lag1, current, clusters, REPS, SEED)})
        steps.append(step)
    return selected, steps

selected, steps = forward_select(BASE_PARAMS)
FEATURES = selected
for s in steps:
    print(s.get("added"), "| RMSE", round(s.get("rmse", float("nan")), 5), "| gain", round(s.get("gain", 0), 5),
          "CI", (round(s.get("ci_low", 0), 5), round(s.get("ci_high", 0), 5)), "| best:", s.get("best"),
          "| so với lag-1:", {k: round(v, 5) for k, v in s.get("vs_lag1", {}).items()},
          "| kiểm tra seed (cận dưới):", [round(c["ci_low"], 5) for c in s.get("seed_check", [])])
print("Đặc trưng được chọn:", FEATURES, f"| {time.perf_counter() - started:.0f} s")
""")

md(r"""
## 2. Tinh chỉnh siêu tham số
Lưới đầy đủ `model.search_space` trong cấu hình, tiêu chí RMSE ngoài mẫu trên năm phát triển.
""")
code(r"""
grid = config["model"]["search_space"]
trials = []
for leaves in grid["num_leaves"]:
    for child in grid["min_child_samples"]:
        for trees in grid["n_estimators"]:
            params = {**BASE_PARAMS, "num_leaves": leaves, "min_child_samples": child, "n_estimators": trees}
            pred = P.expanding_oof(dev_part, FEATURES, params, DEV)[dev_mask]
            trials.append({"num_leaves": leaves, "min_child_samples": child, "n_estimators": trees, "rmse": P.rmse(y, pred)})
trials = pd.DataFrame(trials).sort_values("rmse").reset_index(drop=True)
best = trials.iloc[0]
PARAMS = {**BASE_PARAMS, **{k: int(best[k]) for k in ("num_leaves", "min_child_samples", "n_estimators")}}
display(trials.head(8).round(5))
print("Siêu tham số chọn:", {k: PARAMS[k] for k in ("num_leaves", "min_child_samples", "n_estimators")},
      "| RMSE", round(float(best.rmse), 5), "| tệ nhất trong lưới", round(float(trials.rmse.max()), 5))
""")

md(r"""
### 2b. Kiểm tra độ bền của tinh chỉnh
1. **Tinh chỉnh có thật sự giúp không:** bootstrap theo trường của RMSE(tham số mặc định) − RMSE(tham số đã chọn) trên cùng
   tập đặc trưng.
2. **Tập đặc trưng có phụ thuộc tham số không:** chạy lại bước chọn tiến dần với tham số đã chọn và so với tập ở mục 1.
   Kết quả chỉ để báo cáo; tập phát hành vẫn là tập ở mục 1 (cùng quy trình với pipeline).
""")
code(r"""
started = time.perf_counter()
default_pred = P.expanding_oof(dev_part, FEATURES, BASE_PARAMS, DEV)[dev_mask]
tuned_pred = P.expanding_oof(dev_part, FEATURES, PARAMS, DEV)[dev_mask]
tuning_gain = P.cluster_bootstrap_gain(y, default_pred, tuned_pred, clusters, REPS, SEED)
print(f"RMSE(mặc định) − RMSE(đã chọn) = {tuning_gain['gain']:.5f}, CI 95% [{tuning_gain['ci_low']:.5f}; {tuning_gain['ci_high']:.5f}]")
reselected, resteps = forward_select(PARAMS)
same = reselected == FEATURES
print("Chọn lại với tham số đã chọn:", reselected)
print("Trùng tập ở mục 1:", same, "| chỉ có ở mục 1:", sorted(set(FEATURES) - set(reselected)),
      "| chỉ có khi chọn lại:", sorted(set(reselected) - set(FEATURES)), f"| {time.perf_counter() - started:.0f} s")
robustness = {"tuning_gain": tuning_gain, "reselected_features": reselected, "reselection_same": bool(same),
              "reselection_steps": [{k: v for k, v in st.items() if k != "candidates"} for st in resteps]}
""")

md(r"""
## 3. Mô hình phân phối: không gian và cách tính $\sigma$
Với tập đặc trưng và siêu tham số đã chọn, dự báo ngoài mẫu mọi năm từ năm thứ hai (năm đầu chỉ để hiệu chỉnh năm kế tiếp)
trong hai không gian:
- **raw:** $\text{cutoff\_rank} \sim \mathcal{N}(\mu, \sigma^2)$ cắt về $[0, 1]$;
- **logit:** $\ln\frac{\text{cutoff\_rank}}{1 - \text{cutoff\_rank}} \sim \mathcal{N}(\mu, \sigma^2)$.

Hai cách tính $\sigma$: từ độ rộng khoảng conformal 80% (`interval`) và độ lệch chuẩn sai số năm trước (`residual`).
Chọn tổ hợp có log loss thấp nhất trên nhãn thay thế $\text{proxy\_admitted} = \mathbb{1}\{\text{student\_rank} \le \text{cutoff\_rank}\}$,
lưới đều $0{,}01..0{,}99$, **chỉ trên năm phát triển**.
""")
code(r"""
years = sorted(data.score_year.unique())[1:]
oofs = {}
for space in ("raw", "logit"):
    oofs[space] = P.calibrate_cqr(P.distribution_oof(data, FEATURES, PARAMS, years, space), data.score_year, LEVEL, space)
choice = {}
for space, oof in oofs.items():
    part = oof[oof.score_year.isin(DEV)]
    actual = data.loc[part.index, "cutoff_rank"].to_numpy()
    for method in ("interval", "residual"):
        res = calibration_table(part.mu_space.to_numpy(), part[f"sigma_{method}"].to_numpy(), actual, space=space)
        choice[f"{space}/{method}"] = {k: res[k] for k in ("brier", "log_loss", "ece")}
choice = pd.DataFrame(choice).T.sort_values("log_loss")
display(choice.round(5))
CHOSEN = choice.index[0]
SPACE, SIGMA = CHOSEN.split("/")
print("Phân phối được chọn:", CHOSEN)
""")

md(r"""
## 4. Khoảng 80% (CQR) trên năm phát triển
Độ bao phủ thô của hồi quy phân vị so với độ bao phủ sau hiệu chỉnh conformal, trong không gian đã chọn.
""")
code(r"""
dist = oofs[SPACE]
cov = []
for year, g in dist.groupby("score_year"):
    actual = data.loc[g.index, "cutoff_rank"]
    cov.append({"năm": int(year), "tập": "phát triển" if year in DEV else ("holdout" if year in HOLD else "khác"),
                "bao phủ thô": float(((g.y_space >= g.q10) & (g.y_space <= g.q90)).mean()),
                "bao phủ sau CQR": float(((actual >= g.lo) & (actual <= g.hi)).mean()),
                "độ rộng TB": float((g.hi - g.lo).mean()), "tỷ lệ phân vị cắt nhau": float(g.quantiles_crossed.mean())})
cov = pd.DataFrame(cov)
display(cov[cov["tập"] == "phát triển"].round(4))
""")

md(r"""
## 5. Đánh giá holdout (một lần)
Mọi lựa chọn ở mục 1–4 đã cố định trước khi xem holdout. Không có cổng chất lượng (đặc tả D18): LightGBM luôn được phát
hành; các số dưới đây chỉ để báo cáo, và người dùng thấy lịch sử dự báo ngoài mẫu đi kèm mỗi dự báo.
""")
code(r"""
point = P.expanding_oof(data, FEATURES, PARAMS, HOLD)
hold = data[data.score_year.isin(HOLD)].assign(mu=point.loc[data.score_year.isin(HOLD)])
gain = P.cluster_bootstrap_gain(hold.cutoff_rank, hold.prog_prior, hold.mu, hold.school_id, REPS, SEED)
by = []
for key, g in [("tổng", hold)] + [(int(yr), g) for yr, g in hold.groupby("score_year")]:
    by.append({"phần": key, "n": len(g), "RMSE LightGBM": P.rmse(g.cutoff_rank, g.mu), "RMSE lag-1": P.rmse(g.cutoff_rank, g.prog_prior),
               "MAE LightGBM": float(np.mean(np.abs(g.cutoff_rank - g.mu))), "MAE lag-1": float(np.mean(np.abs(g.cutoff_rank - g.prog_prior)))})
by = pd.DataFrame(by); display(by.round(4))
print(f"RMSE(lag-1) − RMSE(LightGBM) = {gain['gain']:.5f}, CI 95% [{gain['ci_low']:.5f}; {gain['ci_high']:.5f}]")
hd = dist[dist.score_year.isin(HOLD)]
actual = data.loc[hd.index, "cutoff_rank"]
coverage = float(((actual >= hd.lo) & (actual <= hd.hi)).mean())
display(cov[cov["tập"] == "holdout"].round(4))
prob = calibration_table(hd.mu_space.to_numpy(), hd[f"sigma_{SIGMA}"].to_numpy(), actual.to_numpy(), space=SPACE)
prob_log = calibration_table(hd.mu_space.to_numpy(), hd[f"sigma_{SIGMA}"].to_numpy(), actual.to_numpy(), grid=LOG_RANK_GRID, space=SPACE)
print("Xác suất trên holdout:", {k: round(prob[k], 4) for k in ("brier", "log_loss", "ece")},
      "| lưới log:", {k: round(prob_log[k], 4) for k in ("brier", "log_loss", "ece")})
print("Độ bao phủ khoảng 80% trên holdout:", round(coverage, 4))
rel = pd.DataFrame(prob["reliability"])
plt.figure(figsize=(5, 5)); plt.plot([0, 1], [0, 1], "k--", lw=1)
plt.plot(rel.mean_predicted, rel.observed_rate, "o-"); plt.xlabel("xác suất dự báo"); plt.ylabel("tỷ lệ đỗ (nhãn thay thế)")
plt.title("Biểu đồ tin cậy, holdout"); plt.tight_layout(); plt.show()
""")

md(r"""
## 6. Kiểm chứng năm dự báo bằng điểm chuẩn thật đã công bố
Dữ liệu thô có điểm chuẩn THPT của năm dự báo, nhưng chưa có phổ điểm năm đó nên không tính được nhãn `cutoff_rank`.
Phép kiểm chứng đặt trên **thang điểm thô**:
- mô hình học trên mọi năm có nhãn, dự báo `cutoff_rank` của năm dự báo;
- dự báo được đổi sang điểm thô bằng phổ điểm gần nhất: mức điểm thấp nhất có `rank_ge` ≤ dự báo, trung bình theo tổ hợp;
- mốc so sánh: giữ nguyên điểm chuẩn thô năm trước (`cutoff_lag1`).

Chỉ các chương trình trong phạm vi mô hình (có điểm chuẩn năm trước và đủ lịch sử) có dòng dự báo.

Cả hai cách cùng chịu sai số do độ khó đề năm dự báo chưa biết, nên phép so sánh là công bằng.
""")
code(r"""
FY = int(config.scope["forecast_year"]); last_cdf = max(lookup.years)
actual_rows = rows[(rows.scope_reason == "forecast_year") & rows.score_mark.between(0, 30) & (rows.blocks.map(len) > 0)]
actual = actual_rows.groupby(P.KEYS).score_mark.mean().rename("actual_cutoff").reset_index()
final = P.SeedEnsemble(**P.BASE_PARAMS, **PARAMS).fit(data[FEATURES], data.cutoff_rank - data.prog_prior)
future = gold[gold.score_year == FY].copy()
future["mu"] = np.clip(future.prog_prior.to_numpy() + final.predict(future[FEATURES]), 0, 1)

def to_score(rank, blocks):
    values = []
    for b in blocks:
        knots, below, total = lookup.tables[(last_cdf, b)]
        r = 1 - below / total
        idx = np.nonzero(r <= rank)[0]
        values.append(knots[idx[0]] if len(idx) else knots[-1])
    return float(np.mean(values)) if values else np.nan

future["pred_cutoff"] = [to_score(r, b) for r, b in zip(future.mu, future.blocks)]
check = future.merge(actual, on=P.KEYS)
check = check[check.cutoff_lag1.notna()]
err_model, err_lag = check.pred_cutoff - check.actual_cutoff, check.cutoff_lag1 - check.actual_cutoff
fy_check = {"programs": len(check), "mae_model": float(err_model.abs().mean()), "mae_lag1_raw": float(err_lag.abs().mean()),
            "within_1_model": float((err_model.abs() <= 1).mean()), "within_1_lag1_raw": float((err_lag.abs() <= 1).mean()),
            "bias_model": float(err_model.mean()), "bias_lag1_raw": float(err_lag.mean())}
print(f"Năm {FY}: {len(actual)} chương trình có điểm chuẩn thật | dòng dự báo trong phạm vi mô hình: {len(future)} | "
      f"ghép được: {len(check)}")
fy_check["actual_programs"], fy_check["forecast_rows"] = int(len(actual)), int(len(future))
print({k: round(v, 4) if isinstance(v, float) else v for k, v in fy_check.items()})
""")

md(r"""
## 7. Tóm tắt (sinh tự động) và xuất kết quả
Kết quả được ghi vào `reports/model_training.json`.
""")
code(r"""
summary = {"features": FEATURES, "candidates": candidates, "selection_steps": steps, "robustness": robustness,
           "params": {k: PARAMS[k] for k in PARAMS}, "tuning_top": trials.head(8).to_dict("records"),
           "distribution": {"chosen": CHOSEN, "space": SPACE, "sigma_method": SIGMA, "development": choice.round(6).to_dict("index")},
           "coverage": cov.round(6).to_dict("records"),
           "holdout": {"by": by.round(6).to_dict("records"), "rmse_gain_bootstrap": gain, "coverage_calibrated": coverage,
                       "probability": {k: prob[k] for k in ("brier", "log_loss", "ece")},
                       "probability_log_grid": {k: prob_log[k] for k in ("brier", "log_loss", "ece")}},
           "forecast_year_check": {"year": FY, **fy_check}}
out = config.path("reports") / "model_training.json"
out.write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
t = by.set_index("phần")
print(f"- Đặc trưng ({len(FEATURES)}): {', '.join(FEATURES)}.")
print(f"- Siêu tham số: num_leaves={PARAMS['num_leaves']}, min_child_samples={PARAMS['min_child_samples']}, n_estimators={PARAMS['n_estimators']}.")
print(f"- Phân phối: {CHOSEN}.")
print(f"- Holdout: RMSE LightGBM {t.loc['tổng', 'RMSE LightGBM']:.4f} so với lag-1 {t.loc['tổng', 'RMSE lag-1']:.4f}; "
      f"mức giảm {gain['gain']:.4f} [{gain['ci_low']:.4f}; {gain['ci_high']:.4f}]; độ bao phủ 80% = {coverage:.3f}.")
print(f"- Năm {FY}: MAE điểm chuẩn thô {fy_check['mae_model']:.3f} (mô hình) so với {fy_check['mae_lag1_raw']:.3f} (giữ điểm năm trước), "
      f"{len(check)} chương trình.")
print("Đã ghi", out)
""")

nb = nbf.v4.new_notebook()
nb["cells"] = cells
nb["metadata"] = {"kernelspec": {"display_name": "admission-venv", "language": "python", "name": "admission-venv"},
                  "language_info": {"name": "python"}}
nbf.write(nb, "scripts-processing/notebooks/model-training.ipynb")
print("ok", len(cells))
