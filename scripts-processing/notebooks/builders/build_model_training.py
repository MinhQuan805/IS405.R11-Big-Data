"""Sinh scripts-processing/notebooks/model-training.ipynb từ mã nguồn (chạy từ thư mục gốc dự án, rồi jupyter nbconvert --execute)."""
import nbformat as nbf

cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s.strip()))
code = lambda s: cells.append(nbf.v4.new_code_cell(s.strip()))

md(r"""
# Chuỗi quyết định và đánh giá mô hình (Modeler)

Notebook ra các quyết định của mô hình trên dữ liệu tham chiếu (`prototype.py`) và đánh giá một lần trên holdout.
Kết quả được ghi vào mục 6 của `docs/draft/problem-specification.md`; Modeler bằng Spark chạy đúng chuỗi quyết định này.

**Một quy tắc cho mọi quyết định** (đặc tả D21). Trạng thái xuất phát là **mốc lag-1** (dự báo điểm chuẩn phân vị năm nay
bằng năm trước). Mỗi bước đề xuất một thay đổi và so "ứng viên với trạng thái hiện tại" trên các năm phát triển, bằng sai
số ngoài mẫu theo năm và bootstrap theo cụm trường. Thay đổi được nhận **chỉ khi cận dưới CI 95% của mức lợi > 0**; bước có
huấn luyện lại còn phải đạt với từng bộ seed trong `model.check_seeds`. Không nhận thì giữ trạng thái hiện tại.

| Bước | Quyết định | Ứng viên | Mức lợi đo bằng | Không nhận thì |
| --- | --- | --- | --- | --- |
| 1 | Đặc trưng (chọn tiến dần) | 38 đặc trưng lẻ và các khối đặc trưng tương quan mạnh | RMSE | dừng thêm |
| 2 | Siêu tham số | bộ tốt nhất của lưới `model.search_space` | RMSE | giữ `model.params` |
| 3 | Phân phối | phương án tốt nhất trong {raw, logit} × {interval, residual} | log loss | giữ phân phối của mốc lag-1 |

Sau chuỗi quyết định: ablation (bỏ từng thay đổi đã nhận khỏi mô hình cuối), độ bao phủ khoảng 80%, đánh giá holdout (chỉ
báo cáo) và kiểm chứng năm dự báo.

**Mục tiêu học** (đặc tả D19): mọi mô hình học phần thay đổi so với lag-1, $g(\text{cutoff\_rank}) - g(\text{prog\_prior})$, trong
không gian $g$ của chính nó, và dự báo $g^{-1}(g(\text{prog\_prior}) + \hat f)$. Không có đặc trưng thì $\hat f = 0$, tức mốc lag-1.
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
## 1. Bước 1: đặc trưng
Chọn tiến dần, xuất phát từ mốc lag-1. Ứng viên là 38 đặc trưng lẻ và các **khối**: mỗi nhóm đặc trưng có |Spearman| > `model.group_threshold`
(thành phần liên thông) được thử như một ứng viên, để không bỏ sót đặc trưng chỉ có ích khi đi cùng nhau. Mỗi vòng lấy ứng
viên giảm RMSE ngoài mẫu nhiều nhất và nhận theo quy tắc chung. Vòng đầu so với lag-1, nên mức lợi vòng đầu của mỗi đặc
trưng chính là "hơn lag-1 bao nhiêu khi dùng một mình".
""")
code(r"""
from admission_core.modeler.training import correlated_groups
from admission_core.probability import row_log_loss
CHECK_SEEDS = [tuple(int(x) for x in seeds) for seeds in config["model"]["check_seeds"]]
GROUPS = correlated_groups(dev_part, list(P.ALL_FEATURES), float(config["model"]["group_threshold"]))
CANDIDATES = {name: [name] for name in P.ALL_FEATURES}
CANDIDATES.update({"group:" + "+".join(g): g for g in GROUPS})
print("Khối ứng viên:", GROUPS)
dev_mask = dev_part.score_year.isin(DEV)
y, clusters, dev_years = dev_part.cutoff_rank[dev_mask], dev_part.school_id[dev_mask], dev_part.score_year[dev_mask]
started = time.perf_counter()

def oof_with_seeds(features, params, seeds=None):
    if seeds is None:
        return P.expanding_oof(dev_part, features, params, DEV)[dev_mask]
    saved, P.SEEDS = P.SEEDS, seeds
    try:
        return P.expanding_oof(dev_part, features, params, DEV)[dev_mask]
    finally:
        P.SEEDS = saved

def compare(old_features, new_features, old_params, new_params, seeds=None, previous=None):
    # Ứng viên (new) so với trạng thái hiện tại (old); gain > 0 nghĩa là ứng viên tốt hơn.
    if previous is None:
        previous = oof_with_seeds(old_features, old_params, seeds)
    trial = oof_with_seeds(new_features, new_params, seeds)
    return trial, P.cluster_bootstrap_gain(y, previous, trial, clusters, dev_years, REPS, SEED)

def seed_checks(old_features, new_features, old_params, new_params):
    return [{"seeds": list(s), **compare(old_features, new_features, old_params, new_params, s)[1]} for s in CHECK_SEEDS]

def accept(stats, checks=()):
    # Quy tắc chung của mọi quyết định (D21); cùng hàm admission_core.modeler.training.accept.
    return stats["ci_low"] > 0 and all(c["ci_low"] > 0 for c in checks)

def forward_select(params):
    # Cùng quy trình với admission_core.modeler.training.forward_feature_selection.
    selected = []
    current = oof_with_seeds(selected, params)
    steps = [{"added": "lag1", "features": [], "rmse": P.rmse(y, current)}]
    remaining = dict(CANDIDATES)
    while remaining:
        trials = {n: compare(selected, selected + [f for f in m if f not in selected], params, params, previous=current)
                  for n, m in remaining.items()}
        best = max(trials, key=lambda n: trials[n][1]["gain"])
        pred_best, stats_best = trials[best]
        added = selected + [f for f in remaining[best] if f not in selected]
        checks = [] if stats_best["ci_low"] <= 0 else seed_checks(selected, added, params, params)
        step = {"best": best, "members": remaining[best], **stats_best, "seed_check": checks,
                "candidates": {n: {k: round(t[1][k], 6) for k in ("gain", "ci_low", "ci_high")} for n, t in trials.items()}}
        if not accept(stats_best, checks):
            step["added"] = None
            steps.append(step)
            break
        selected, current = added, pred_best
        remaining = {n: m for n, m in remaining.items() if not set(m) <= set(selected)}
        step.update({"added": best, "features": list(selected), "rmse": P.rmse(y, current)})
        steps.append(step)
    return selected, steps

selected, steps = forward_select(BASE_PARAMS)
FEATURES = selected
for s in steps:
    print(s.get("added"), "| RMSE", round(s.get("rmse", float("nan")), 5), "| tốt nhất:", s.get("best"),
          "| mức lợi", round(s.get("gain", 0), 5), "CI", (round(s.get("ci_low", 0), 5), round(s.get("ci_high", 0), 5)),
          "| kiểm tra seed (cận dưới):", [round(c["ci_low"], 5) for c in s.get("seed_check", [])])
round1 = pd.DataFrame(steps[1]["candidates"]).T.sort_values("gain", ascending=False)
display(round1.head(10).round(5))
print("Đặc trưng được chọn:", FEATURES, f"| {time.perf_counter() - started:.0f} s")
""")

md(r"""
## 2. Bước 2: siêu tham số
Lưới đầy đủ `model.search_space`, RMSE ngoài mẫu trên năm phát triển. Bộ tốt nhất của lưới là ứng viên; trạng thái hiện tại
là `model.params`. Bộ tốt nhất chỉ được dùng khi được nhận theo quy tắc chung.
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
BEST_PARAMS = {**BASE_PARAMS, **{k: int(best[k]) for k in ("num_leaves", "min_child_samples", "n_estimators")}}
display(trials.head(8).round(5))
_, tuning_gain = compare(FEATURES, FEATURES, BASE_PARAMS, BEST_PARAMS)
tuning_checks = [] if tuning_gain["ci_low"] <= 0 else seed_checks(FEATURES, FEATURES, BASE_PARAMS, BEST_PARAMS)
TUNING_ACCEPTED = accept(tuning_gain, tuning_checks)
PARAMS = BEST_PARAMS if TUNING_ACCEPTED else dict(BASE_PARAMS)
print(f"Bộ tốt nhất của lưới ({len(trials)} bộ):", {k: BEST_PARAMS[k] for k in ("num_leaves", "min_child_samples", "n_estimators")},
      "| RMSE", round(float(best.rmse), 5), "| tệ nhất", round(float(trials.rmse.max()), 5))
print(f"Mức lợi so với model.params = {tuning_gain['gain']:.5f}, CI 95% [{tuning_gain['ci_low']:.5f}; {tuning_gain['ci_high']:.5f}]",
      "| kiểm tra seed:", [round(c["ci_low"], 5) for c in tuning_checks], "| nhận:", TUNING_ACCEPTED)
print("Siêu tham số dùng:", {k: PARAMS[k] for k in ("num_leaves", "min_child_samples", "n_estimators")})
""")

md(r"""
### Ablation của mô hình cuối
Bỏ từng thay đổi đã nhận khỏi mô hình cuối và đo mức mất RMSE trên năm phát triển (cùng cách so). Với một đặc trưng duy nhất,
bỏ nó là quay về lag-1.
""")
code(r"""
ablation = {f: compare([x for x in FEATURES if x != f], FEATURES, PARAMS, PARAMS)[1] for f in FEATURES}
if TUNING_ACCEPTED:
    ablation["params"] = compare(FEATURES, FEATURES, BASE_PARAMS, PARAMS)[1]
display(pd.DataFrame(ablation).T.round(5))
""")

md(r"""
## 3. Bước 3: phân phối
Với đặc trưng và siêu tham số đã chọn, dự báo ngoài mẫu mọi năm từ năm thứ hai (năm đầu chỉ để hiệu chỉnh năm kế tiếp)
trong hai không gian:
- **raw:** $\text{cutoff\_rank} \sim \mathcal{N}(\mu, \sigma^2)$ cắt về $[0, 1]$;
- **logit:** $\ln\frac{\text{cutoff\_rank}}{1 - \text{cutoff\_rank}} \sim \mathcal{N}(\mu, \sigma^2)$.

Hai cách tính $\sigma$: từ độ rộng khoảng conformal 80% (`interval`) và độ lệch chuẩn sai số năm trước (`residual`).
Phương án có log loss thấp nhất trên nhãn thay thế $\text{proxy\_admitted} = \mathbb{1}\{\text{student\_rank} \le \text{cutoff\_rank}\}$
(lưới đều $0{,}01..0{,}99$, năm phát triển) là ứng viên. Trạng thái hiện tại là **phân phối của mốc lag-1**: mô hình không
đặc trưng, raw / interval (tâm `prog_prior`, khoảng CQR từ phân vị thực nghiệm của phần thay đổi, D23). Mức lợi là log loss
của lag-1 trừ log loss của ứng viên, bootstrap hai chiều (trường, năm) trên log loss từng chương trình. Không nhận thì phát
hành phân phối lag-1.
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
dist = oofs[SPACE]

# Phân phối của mốc lag-1: mô hình không đặc trưng, raw / interval (như run.lag1_oof, D23).
lag1 = oofs["raw"] if not FEATURES else P.calibrate_cqr(P.distribution_oof(data, [], PARAMS, years, "raw"),
                                                        data.score_year, LEVEL, "raw")
dev_rows = data.loc[dist[dist.score_year.isin(DEV)].index]
dd, base = dist.loc[dev_rows.index], lag1.loc[dev_rows.index]
dist_test = P.cluster_bootstrap_gain_loss(
    dev_rows.school_id, dev_rows.score_year, row_log_loss(base.mu_space, base.sigma_interval, dev_rows.cutoff_rank),
    row_log_loss(dd.mu_space, dd[f"sigma_{SIGMA}"], dev_rows.cutoff_rank, space=SPACE), REPS, SEED)
DIST_ACCEPTED = accept(dist_test)
if not DIST_ACCEPTED:  # giữ phân phối lag-1 (D21, D23)
    CANDIDATE = CHOSEN
    FEATURES, PARAMS, CHOSEN, SPACE, SIGMA = [], dict(BASE_PARAMS), "raw/interval", "raw", "interval"
    oofs = {"raw": lag1}
    dist = lag1
print("Ứng viên:", CHOSEN if DIST_ACCEPTED else CANDIDATE, f"| mức lợi log loss so với lag-1 = {dist_test['gain']:.5f}, CI 95% [{dist_test['ci_low']:.5f}; {dist_test['ci_high']:.5f}]",
      "| nhận:", DIST_ACCEPTED)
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
Mọi quyết định ở mục 1–3 đã cố định trên năm phát triển trước khi xem holdout. Bản phát hành là kết quả của chuỗi quyết định
(đặc tả D21); các số dưới đây chỉ để báo cáo, và người dùng thấy lịch sử dự báo ngoài mẫu đi kèm mỗi dự báo.
""")
code(r"""
point = P.expanding_oof(data, FEATURES, PARAMS, HOLD)
hold = data[data.score_year.isin(HOLD)].assign(mu=point.loc[data.score_year.isin(HOLD)])
gain = P.cluster_bootstrap_gain(hold.cutoff_rank, hold.prog_prior, hold.mu, hold.school_id, hold.score_year, REPS, SEED)
by = []
for key, g in [("tổng", hold)] + [(int(yr), g) for yr, g in hold.groupby("score_year")]:
    by.append({"phần": key, "n": len(g), "RMSE phát hành": P.rmse(g.cutoff_rank, g.mu), "RMSE lag-1": P.rmse(g.cutoff_rank, g.prog_prior),
               "MAE phát hành": float(np.mean(np.abs(g.cutoff_rank - g.mu))), "MAE lag-1": float(np.mean(np.abs(g.cutoff_rank - g.prog_prior)))})
by = pd.DataFrame(by); display(by.round(4))
print(f"RMSE(lag-1) − RMSE(phát hành) = {gain['gain']:.5f}, CI 95% [{gain['ci_low']:.5f}; {gain['ci_high']:.5f}]")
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
future = gold[gold.score_year == FY].copy()
shift = 0.0  # không đặc trưng: dự báo là mốc lag-1 (D23)
if FEATURES:
    final = P.SeedEnsemble(**P.BASE_PARAMS, **PARAMS).fit(data[FEATURES], data.cutoff_rank - data.prog_prior)
    shift = final.predict(future[FEATURES])
future["mu"] = np.clip(future.prog_prior.to_numpy() + shift, 0, 1)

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
summary = {"features": FEATURES, "groups": GROUPS, "selection_steps": steps,
           "tuning": {"accepted": TUNING_ACCEPTED, **tuning_gain, "seed_check": tuning_checks,
                      "best": {k: BEST_PARAMS[k] for k in ("num_leaves", "min_child_samples", "n_estimators")},
                      "grid_size": int(len(trials)), "best_rmse": float(best.rmse), "worst_rmse": float(trials.rmse.max())},
           "params": {k: PARAMS[k] for k in PARAMS}, "tuning_top": trials.head(8).to_dict("records"),
           "ablation": ablation,
           "distribution": {"chosen": CHOSEN, "space": SPACE, "sigma_method": SIGMA, "development": choice.round(6).to_dict("index"),
                            "vs_lag1": dist_test, "accepted": DIST_ACCEPTED},
           "coverage": cov.round(6).to_dict("records"),
           "holdout": {"by": by.round(6).to_dict("records"), "rmse_gain_bootstrap": gain, "coverage_calibrated": coverage,
                       "probability": {k: prob[k] for k in ("brier", "log_loss", "ece")},
                       "probability_log_grid": {k: prob_log[k] for k in ("brier", "log_loss", "ece")}},
           "forecast_year_check": {"year": FY, **fy_check}}
out = config.path("reports") / "model_training.json"
out.write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
t = by.set_index("phần")
print(f"- Đặc trưng ({len(FEATURES)}): {', '.join(FEATURES)}.")
print(f"- Siêu tham số (bước 2 {'nhận' if TUNING_ACCEPTED else 'không nhận'}): num_leaves={PARAMS['num_leaves']}, min_child_samples={PARAMS['min_child_samples']}, n_estimators={PARAMS['n_estimators']}.")
print(f"- Phân phối: {CHOSEN}.")
print(f"- Holdout: RMSE bản phát hành {t.loc['tổng', 'RMSE phát hành']:.4f} so với lag-1 {t.loc['tổng', 'RMSE lag-1']:.4f}; "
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
