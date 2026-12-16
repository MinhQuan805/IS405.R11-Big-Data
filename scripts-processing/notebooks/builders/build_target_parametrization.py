"""Sinh và thực thi notebook so sánh hai cách đặt mục tiêu: cutoff_rank trực tiếp và phần dư cutoff_rank - prog_prior.

Notebook dùng hàm của admission_core (cùng SeedEnsemble, cùng bootstrap, cùng 38 đặc trưng ứng viên, cùng siêu tham số
và seed trong config/pipeline.yaml) để kết quả khớp với pipeline. Chạy từ thư mục gốc:
    .venv\\Scripts\\python.exe scripts-processing\\notebooks\\builders\\build_target_parametrization.py
"""
import sys
from pathlib import Path

import nbformat
from nbclient import NotebookClient

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = HERE.parent / "target-parametrization.ipynb"

cells = []


def md(text):
    cells.append(nbformat.v4.new_markdown_cell(text.strip()))


def code(text):
    cells.append(nbformat.v4.new_code_cell(text.strip()))


md(r"""
# So sánh mục tiêu: cutoff_rank trực tiếp và phần dư so với lag-1

Câu hỏi: học trực tiếp `cutoff_rank` có tốt hơn học phần dư `cutoff_rank − prog_prior` (dự báo = `prog_prior` + f̂) không?

- Dữ liệu: bảng Gold đọc bằng `admission_core.modeler.run.load_gold`, cùng dòng có nhãn như pipeline.
- Cửa sổ: năm phát triển (`evaluation.development_years`), huấn luyện mở rộng (mọi năm trước năm dự báo có nhãn). Năm holdout không dùng.
- Ba mô hình: **lag-1** (dự báo = `prog_prior`), **phần dư** (mục tiêu `cutoff_rank − prog_prior`, `fit_model` của pipeline), **trực tiếp** (mục tiêu `cutoff_rank`, cùng `SeedEnsemble`).
- Đặc trưng: 38 đặc trưng ứng viên (`CANDIDATE_FEATURES`). Siêu tham số và seed: `model.params`, `model.seeds`.
- Khoảng tin cậy: `cluster_bootstrap` (trường × năm, `evaluation.bootstrap_reps` lần, seed `evaluation.seed`).
""")

code(r"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path.cwd()
while not (ROOT / "config" / "pipeline.yaml").exists():
    ROOT = ROOT.parent
sys.path.insert(0, str(ROOT / "src"))

from admission_core.config import load_config
from admission_core.contracts import TARGET
from admission_core.modeler.features import CANDIDATE_FEATURES
from admission_core.modeler.run import load_gold
from admission_core.modeler.training import (BASE_PARAMS, SeedEnsemble, cluster_bootstrap, fit_model,
                                             labelled, predict_model)

config = load_config(ROOT / "config" / "pipeline.yaml")
ev = config["evaluation"]
DEV = list(ev["development_years"])
REPS, SEED = int(ev["bootstrap_reps"]), int(ev["seed"])
PARAMS = {**dict(config["model"]["params"]), "seeds": list(config["model"]["seeds"])}
FEATURES = list(CANDIDATE_FEATURES)
assert len(FEATURES) == 38

data = labelled(load_gold(config))
data = data[data.prog_prior.notna()].reset_index(drop=True)
print("Dòng có nhãn và prog_prior:", len(data), "| năm:", sorted(data.score_year.unique()), "| phát triển:", DEV)
""")

code(r"""
def fit_direct(train, test):
    # Mục tiêu trực tiếp: cùng SeedEnsemble và siêu tham số với fit_model, khác mục tiêu (cutoff_rank, không trừ lag-1).
    settings = {**BASE_PARAMS, **{k: v for k, v in PARAMS.items() if k != "seeds"}, "objective": "regression"}
    model = SeedEnsemble(PARAMS["seeds"], **settings).fit(train[FEATURES], train[TARGET])
    return model.predict(test[FEATURES])

rows = []
for y in DEV:
    train = data[data.score_year < y]
    test = data[data.score_year == y].copy()
    residual = fit_model(train, FEATURES, PARAMS)
    test["pred_lag1"] = test.prog_prior
    # Cắt về [0, 1] như dự báo điểm của pipeline (expanding_predictions).
    test["pred_resid"] = np.clip(predict_model(residual, test, FEATURES), 0, 1)
    test["pred_direct"] = np.clip(fit_direct(train, test), 0, 1)
    rows.append(test[["school_id", "score_year", TARGET, "prog_prior", "pred_lag1", "pred_resid", "pred_direct"]])
pred = pd.concat(rows, ignore_index=True)
print("Dòng đánh giá (năm phát triển):", len(pred))
""")

code(r"""
def rmse(e):
    return float(np.sqrt(np.mean(np.square(e))))

per_year = []
for y, g in pred.groupby("score_year"):
    per_year.append({"năm": int(y), "n": len(g),
                     "lag-1": rmse(g[TARGET] - g.pred_lag1),
                     "phần dư": rmse(g[TARGET] - g.pred_resid),
                     "trực tiếp": rmse(g[TARGET] - g.pred_direct)})
per_year = pd.DataFrame(per_year)
pooled = {c: rmse(pred[TARGET] - pred[p]) for c, p in
          [("lag-1", "pred_lag1"), ("phần dư", "pred_resid"), ("trực tiếp", "pred_direct")]}
display(per_year.round(4))
print("RMSE gộp:", {k: round(v, 4) for k, v in pooled.items()})
""")

code(r"""
# Mức lợi = RMSE(trực tiếp) − RMSE(phần dư): dương nghĩa là phần dư tốt hơn.
stats = cluster_bootstrap(pred.school_id, pred.score_year,
                          (pred[TARGET] - pred.pred_direct) ** 2, (pred[TARGET] - pred.pred_resid) ** 2,
                          REPS, SEED, root=True)
print(f"RMSE(trực tiếp) − RMSE(phần dư) = {stats['gain']:.4f}, CI 95% [{stats['ci_low']:.4f}; {stats['ci_high']:.4f}]")
print("Kết luận:", "phần dư tốt hơn có ý nghĩa" if stats["ci_low"] > 0 else
      ("trực tiếp tốt hơn có ý nghĩa" if stats["ci_high"] < 0 else "không khác biệt có ý nghĩa"))
""")

md(r"""
**Đọc kết quả.** Dương nghĩa là phần dư tốt hơn trực tiếp. Chỉ số này so hai cách đặt mục tiêu bằng cùng mô hình và cùng
đặc trưng; không kiểm tra đặc trưng nào. Bảng `lag-1` cho biết mốc của cả hai.
""")

nb = nbformat.v4.new_notebook(cells=cells)
nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
client = NotebookClient(nb, timeout=4000, kernel_name="python3", resources={"metadata": {"path": str(HERE.parent)}})
client.execute()
nbformat.write(nb, OUT)
print("Đã ghi", OUT)
