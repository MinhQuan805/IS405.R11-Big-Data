"""Sinh và thực thi scripts-processing/notebooks/feature-analysis.ipynb.

Notebook khảo sát dữ liệu và mô tả 38 đặc trưng ứng viên trước khi đưa vào training. Nó không dựng lại dữ liệu: mọi bảng
đọc từ lakehouse do pipeline sinh ra (`python -m admission_core clean` rồi `data`), mọi phép huấn luyện và bootstrap gọi
hàm của admission_core. Chạy từ thư mục gốc:
    .venv\\Scripts\\python.exe scripts-processing\\notebooks\\builders\\build_feature_analysis.py
"""
from pathlib import Path

import nbformat as nbf
from nbclient import NotebookClient

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "feature-analysis.ipynb"

cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s.strip()))  # noqa: E731
code = lambda s: cells.append(nbf.v4.new_code_cell(s.strip()))  # noqa: E731

md(r"""
# Phân tích dữ liệu và khảo sát đặc trưng (Modeler)

Notebook kiểm nghiệm bằng dữ liệu các giả định của Modeler và **mô tả từng đặc trưng ứng viên** trước khi đưa vào training.
Notebook không thuộc pipeline và không quyết định đặc trưng nào vào mô hình: việc chọn đặc trưng là bước 1 của pipeline
(`python -m admission_core train`, kết quả ở `reports/evaluation.json`, đặc tả D21). Kết quả được ghi vào mục 5 của
`docs/draft/problem-specification.md`.

- **Đầu vào:** bảng Silver (Cleaner) và bảng Gold (Modeler, `python -m admission_core data`) trong lakehouse, cùng
  `reports/clean_audit.json` và `reports/modeler_audit.json`. Notebook không dựng lại phổ điểm, nhãn hay đặc trưng.
- **Huấn luyện và bootstrap:** hàm của `admission_core` (`expanding_predictions`, `cluster_bootstrap`), cùng siêu tham số và
  seed trong `config/pipeline.yaml`.
- **Thông tin có tại thời điểm dự báo:** điểm chuẩn đến năm trước, phổ điểm năm nay (chưa có thì dùng phổ điểm mới nhất)
  và Google Trends tháng 1–6. Không có đề án tuyển sinh năm nay: tổ hợp, ngành, tỉnh của chương trình lấy từ dòng điểm
  chuẩn năm trước.
- **Phạm vi mô hình:** chương trình-năm có điểm chuẩn năm trước và ít nhất `scope.min_history_years` năm có nhãn trước đó.
- **Giao thức:** mọi phép đo chạy trên các **năm phát triển** (dự báo năm $y$ bằng mô hình học từ các năm $< y$). Năm holdout
  không được dùng trong notebook này.
""")

code(r"""
import json, sys, warnings
from dataclasses import replace
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import duckdb
from scipy import stats

warnings.filterwarnings("ignore")
ROOT = Path.cwd()
while not (ROOT / "config" / "pipeline.yaml").exists():
    ROOT = ROOT.parent
sys.path.insert(0, str(ROOT / "src"))

from admission_core.config import load_config
from admission_core.contracts import PROGRAM_KEYS as KEYS, TARGET
from admission_core.modeler.features import CANDIDATE_FEATURES as FEATURES, FEATURE_SOURCES
from admission_core.modeler.labels import THPT
from admission_core.modeler.run import load_gold
from admission_core.modeler.training import cluster_bootstrap, correlated_groups, expanding_predictions, rmse

pd.set_option("display.width", 200); pd.set_option("display.max_columns", 40); pd.set_option("display.max_colwidth", 80)
config = load_config(ROOT / "config" / "pipeline.yaml")
DEV = list(config["evaluation"]["development_years"])
PARAMS = {**dict(config["model"]["params"]), "seeds": list(config["model"]["seeds"])}
REPS, SEED = int(config["evaluation"]["bootstrap_reps"]), int(config["evaluation"]["seed"])
# Đặc trưng thêm ở bản 5.0 so với bể cũ (chỉ để đánh dấu cột "mới" trong bảng mô tả).
NEW_FEATURES = {"prog_std_lag13", "prog_history_years", "cutoff_floor_lag1", "cutoff_rows_lag1",
                "score_prior_delta", "score_density_at_prior", "block_population_ratio", "school_change_lag12",
                "school_major_city", "major_std_lag1", "major_change_lag12", "group_n_lag1", "trend_major_yoy_clean"}

lake = lambda layer, name: pd.read_parquet(config.lake(layer, name))
audit = json.loads((config.path("reports") / "clean_audit.json").read_text(encoding="utf-8"))
modeler_audit = json.loads((config.path("reports") / "modeler_audit.json").read_text(encoding="utf-8"))
cdf = lake("gold", "score_distribution")      # phổ điểm
rows = lake("gold", "cutoff_scope")           # dòng điểm chuẩn hợp lệ kèm scope_reason
programs = lake("gold", "programs")           # nhãn cutoff_rank của chương trình-năm trong phạm vi
yoy = lake("gold", "trends_yoy")
gold = load_gold(config)                      # bảng huấn luyện và dự báo (program_features)
labelled = gold[gold[TARGET].notna()].reset_index(drop=True)
train_view = labelled[labelled.score_year <= max(DEV)].reset_index(drop=True)   # chỉ năm phát triển và trước đó
assert len(FEATURES) == 38
print("Gold:", gold.shape, "| dòng có nhãn:", len(labelled), "| dùng cho mô tả (<= năm phát triển cuối):", len(train_view))
print("Năm phát triển:", DEV)

# Tra rank_ge = 1 − #{điểm < x} / N trên bảng Gold score_distribution, cùng định nghĩa với rank_lookup của pipeline.
TABLES = {(int(y), b): (g.score_value.to_numpy(), g.candidates_below.to_numpy(), int(g.total_candidates.iloc[0]))
          for (y, b), g in cdf.sort_values("score_value").groupby(["score_year", "block"])}
YEARS = sorted({y for y, _ in TABLES})
def rank_ge(year, block, score):
    values, below, total = TABLES[(int(year), block)]
    i = int(np.searchsorted(values, round(float(score), 9), side="left"))
    return 1 - (below[i] if i < len(values) else total) / total

def oof_rmse(frame, features, params):
    pred = expanding_predictions(frame, features, params, DEV, quantiles=False)
    return rmse(pred[TARGET], pred.mu)
""")

md(r"""
## 0. Kết quả làm sạch (Cleaner)
Tóm tắt từ `reports/clean_audit.json`.
""")
code(r"""
ex, cu = audit["exam_scores"], audit["cutoff_scores"]
print("Điểm thi: đọc", f"{ex['rows_read']:,}", "| loại đợt trùng", ex["excluded_exam_rounds"],
      "| thí sinh không có điểm môn nào", ex["candidates_without_any_subject"], "| điểm môn ngoài [0, 10]:", ex["subject_scores_out_of_range_set_null"] or 0)
print("Dòng điểm chuẩn theo clean_issue:", cu["clean_issue"])
print("Tên phương thức hỏng mã hóa đã sửa:", len(cu["admission_method_repairs"]))
print("Dòng hợp lệ có môn hệ số / thang 40:", cu["valid_weighted_subject"])
print("Phân giải ngành (dòng hợp lệ):", cu["valid_major_mapping_method"])
print("Số dòng các bảng Silver:", audit["rows"])
""")

# ------------------------------------------------------------------ 1. phổ điểm
md(r"""
## 1. Dữ liệu phổ điểm (`silver/exam_scores`, `gold/score_distribution`)

### 1.1 Đặc điểm
""")
code(r"""
raw = config.path("raw_score_distribution_ct2006").as_posix()
cols = "Tinh,Toan,NguVan,VatLy,HoaHoc,SinhHoc,LichSu,DiaLy,GDCD,NgoaiNgu,MaMonNgoaiNgu"
dup = []
for extra, main in [("20-2", "20"), ("21-2", "21")]:
    total = duckdb.sql(f"select count(*) from '{raw}' where Nam='{extra}'").fetchone()[0]
    same = duckdb.sql(f"select count(*) from (select {cols} from '{raw}' where Nam='{extra}' intersect all "
                      f"select {cols} from '{raw}' where Nam='{main}')").fetchone()[0]
    dup.append({"đợt": extra, "số dòng": total, "trùng hoàn toàn với đợt chính": same, "tỷ lệ": same / total})
display(pd.DataFrame(dup))
exam = config.lake("silver", "exam_scores").as_posix() + "/*.parquet"
size = duckdb.sql(f"select score_year, program, count(*) n from read_parquet('{exam}') group by all order by 1, 2").df()
display(size.pivot(index="score_year", columns="program", values="n").fillna(0).astype(int).T)
""")
code(r"""
# Kiểm chứng độc lập phép tra phân vị: numpy trên điểm thô so với bảng phổ điểm Gold.
s = np.sort(duckdb.sql(f"select round(Toan+VatLy+HoaHoc, 2) s from read_parquet('{exam}') where score_year=2023 "
                       "and Toan is not null and VatLy is not null and HoaHoc is not null").df().s.to_numpy())
check = pd.DataFrame([{"điểm": c, "numpy": 1 - np.searchsorted(s, c, side="left") / len(s),
                       "bảng phổ điểm": rank_ge(2023, "A00", c)} for c in [12.0, 18.5, 21.25, 24.75, 27.3]])
check["chênh lệch"] = (check.numpy - check["bảng phổ điểm"]).abs()
display(check)
pop = cdf.groupby(["score_year", "block"]).total_candidates.first().unstack()
display(pop.astype(int))
share = (pop.loc[2025] / pop.loc[2024]).round(3)
print("Tỷ lệ số thí sinh đủ 3 môn 2025/2024 theo tổ hợp:", share.to_dict())
""")
code(r"""
fig, axes = plt.subplots(1, 2, figsize=(12, 4))
for ax, block in zip(axes, ["A00", "D01"]):
    for year in [2018, 2021, 2024, 2025]:
        g = cdf[(cdf.score_year == year) & (cdf.block == block)].sort_values("score_value")
        ax.plot(g.score_value, g.rank_ge, label=str(year))
    ax.set(title=f"rank_ge theo điểm, {block}", xlabel="tổng điểm", ylabel="tỷ lệ đạt ít nhất mức điểm"); ax.legend()
plt.tight_layout(); plt.show()
at24 = {b: {y: round(rank_ge(y, b, 24.0), 4) for y in YEARS if (y, b) in TABLES} for b in ["A00", "D01"]}
print("Tỷ lệ thí sinh đạt >= 24 điểm theo năm:", at24)
""")
md(r"""
### 1.2 Đặc trưng dự đoán từ phổ điểm
Phổ điểm năm $\text{year}$ công bố (tháng 7) trước điểm chuẩn (tháng 8), nên được phép dùng.

| Đặc trưng | Giả thuyết |
| --- | --- |
| `score_prior` | Điểm chuẩn năm trước tra trên phổ điểm năm nay: nếu chương trình giữ nguyên điểm chuẩn thô thì lấy top bao nhiêu |
| `score_prior_delta` (mới) | `score_prior − prog_lag1`: phần dịch chuyển phân vị chỉ do độ khó đề và quần thể thay đổi |
| `score_density_at_prior` (mới) | Tỷ lệ thí sinh trong ±0,5 điểm quanh điểm chuẩn năm trước: mật độ cao thì điểm chuẩn thô ít dao động nhưng phân vị nhạy |
| `block_population_ratio` (mới) | $\ln(N_{\text{year}}/N_{\text{year}-1})$ trung bình theo tổ hợp của chương trình: quần thể thu hẹp (như A02, D07 năm 2025) làm phân vị khó so sánh |
""")

# ------------------------------------------------------------------ 2. điểm chuẩn
md(r"""
## 2. Dữ liệu điểm chuẩn (`gold/cutoff_scope`) và nhãn `cutoff_rank` (`gold/programs`)

### 2.1 Phạm vi và nhãn
""")
code(r"""
display(rows.scope_reason.fillna("trong phạm vi").value_counts().rename("số dòng").to_frame())
print("Chương trình-năm có nhãn:", len(programs), "| không xác định được ngành:", int(programs.major_name.isna().sum()))
print("Số dòng điểm chuẩn trên một chương trình-năm:", programs.cutoff_rows.value_counts().sort_index().head(8).to_dict())
model_scope = pd.DataFrame(modeler_audit["model_scope_by_year"]).T
print("Phạm vi mô hình theo năm (reports/modeler_audit.json; năm dự báo là danh sách chương trình năm cuối có nhãn):")
display(model_scope)
fy = rows[rows.scope_reason == "forecast_year"]
print(f"Dòng THPT đại học của năm dự báo {config.scope['forecast_year']} có trong dữ liệu thô:", len(fy),
      "| chương trình:", fy[["school_id", "score_code"]].drop_duplicates().shape[0])
w = rows[rows.score_admission_name.eq(THPT) & rows.school_type.eq("Đại học") & rows.weighted_subject.astype(bool)]
print("Dòng THPT đại học có môn hệ số/thang 40:", len(w), "| trong đó điểm > 30:", int((w.score_mark > 30).sum()),
      "| điểm <= 30 (trong phạm vi):", int(w.score_mark.between(0, 30).sum()))
""")
code(r"""
fig, axes = plt.subplots(1, 2, figsize=(12, 4))
axes[0].hist(programs.cutoff_rank, bins=50); axes[0].set(title="Phân phối cutoff_rank", xlabel="cutoff_rank")
axes[1].hist(programs.cutoff_mean, bins=60); axes[1].set(title="Phân phối điểm chuẩn thô", xlabel="điểm")
plt.tight_layout(); plt.show()
floor = programs.groupby("score_year").cutoff_mean.apply(lambda s: round(float((s <= 16).mean()), 3))
print("Tỷ lệ điểm chuẩn <= 16 theo năm:", floor.to_dict())
print("8 mức điểm chuẩn phổ biến nhất:", programs.cutoff_mean.round(2).value_counts().head(8).to_dict())
""")
md(r"""
### 2.2 Quán tính của nhãn
So sánh hai dự báo ngây thơ dùng thông tin có trước ngày công bố điểm chuẩn: lag-1 trong không gian phân vị (`prog_lag1`)
và điểm chuẩn năm trước tra trên phổ điểm năm nay (`score_prior`). PACF bậc $k$: tương quan giữa phần dư của nhãn và phần dư
của trễ $k$ sau khi hồi quy lên các trễ $1..k-1$, trên các chương trình có đủ $k$ năm trễ.
""")
code(r"""
lab = labelled[labelled.prog_lag1.notna() & labelled.score_prior.notna()]
persist = pd.DataFrame([{"năm": int(y), "n": len(g), "RMSE lag-1 phân vị": rmse(g[TARGET], g.prog_lag1),
                         "RMSE điểm chuẩn năm trước tra phổ năm nay": rmse(g[TARGET], g.score_prior)}
                        for y, g in lab.groupby("score_year")]).round(4)
display(persist)
records = []
panel = train_view[[TARGET, "prog_lag1", "prog_lag2", "prog_lag3"]]
for k in (1, 2, 3):
    lags = [f"prog_lag{i}" for i in range(1, k + 1)]
    d = panel.dropna(subset=lags)
    y, x = d[TARGET].to_numpy(), d[lags[-1]].to_numpy()
    if k > 1:
        Z = np.column_stack([np.ones(len(d))] + [d[c].to_numpy() for c in lags[:-1]])
        y = y - Z @ np.linalg.lstsq(Z, y, rcond=None)[0]; x = x - Z @ np.linalg.lstsq(Z, x, rcond=None)[0]
    records.append({"bậc": k, "n": len(d), "PACF": np.corrcoef(y, x)[0, 1], "CI 95%": 1.96 / np.sqrt(len(d))})
pacf = pd.DataFrame(records); display(pacf.round(4))
""")
md(r"""
### 2.3 Đặc trưng dự đoán từ nhãn lịch sử và dòng điểm chuẩn

| Nhóm | Đặc trưng | Giả thuyết |
| --- | --- | --- |
| program_history | `prog_prior` | Quán tính: nhãn năm trước (luôn có trong phạm vi mô hình) |
| | `prog_lag2`, `prog_lag3`, `prog_mean_lag13`, `prog_change_lag12` | Lịch sử dài hơn, mức trung bình và xu hướng |
| | `prog_std_lag13` (mới), `prog_history_years` (mới) | Độ biến động và độ dài lịch sử: chương trình biến động mạnh khó dự báo hơn |
| cutoff_rows | `cutoff_lag1` | Điểm chuẩn thô năm trước |
| | `cutoff_floor_lag1` (mới) | Điểm chuẩn năm trước là mức sàn tròn (≤ 18, nguyên hoặc ,5): điểm thô có xu hướng đứng yên |
| | `cutoff_rows_lag1` (mới) | Số dòng điểm chuẩn năm trước: chương trình công bố điểm riêng theo tổ hợp |

Các đặc trưng từ đề án năm nay của bản trước (`num_blocks`, `num_blocks_listed`, `weighted_subject`,
`block_science_share`) bị loại khỏi bể vì đề án năm nay không có tại thời điểm dự báo.
""")

# ------------------------------------------------------------------ 3. trường, ngành
md(r"""
## 3. Dữ liệu trường và danh mục ngành (`silver/majors`, phân giải ngành trong `gold/cutoff_scope`)

### 3.1 Đặc điểm
""")
code(r"""
valid = rows[rows.scope_reason.isna()]
print("Cách phân giải ngành của dòng trong phạm vi:", valid.major_mapping_method.value_counts().to_dict())
majors = lake("silver", "majors")
multi = majors.groupby("major_name").major_group_name.nunique()
print("Ngành xuất hiện ở nhiều nhóm ngành trong danh mục:", int((multi > 1).sum()), "/", len(multi))
cat = majors.explode("score_codes")
cand = cat.groupby("score_codes").apply(lambda g: (g.major_name.nunique(), g.major_group_name.nunique()))
amb = valid[valid.major_mapping_method == "ambiguous"][["score_code"]].drop_duplicates()
same_name = amb.score_code.map(lambda c: cand.get(c, (0, 0))[0] == 1)
print("Mã 'ambiguous' mà mọi ứng viên cùng một tên ngành (chỉ khác nhóm):", int(same_name.sum()), "/", len(amb))
sizes = labelled.groupby(["school_id", "score_year"]).size()
print("Số chương trình có nhãn mỗi trường-năm: trung vị", int(sizes.median()), "| tối đa", int(sizes.max()))
""")
md(r"""
### 3.2 Đặc trưng dự đoán từ mặt bằng trường, ngành, nhóm ngành (năm trước)

| Nhóm | Đặc trưng | Giả thuyết |
| --- | --- | --- |
| school | `school_mean/median/min/max/std/n_lag1` | Vị thế và độ phân tán của trường năm trước |
| | `school_change_lag12` (mới) | Xu hướng mặt bằng trường |
| | `school_major_city` (mới) | Trường ở Hà Nội (1), TP Hồ Chí Minh (2) hay nơi khác (0) |
| | `delta_prog_school`, `inter_prior_school` | Vị thế của chương trình trong trường |
| major | `major_mean/median/n_lag1`, `major_std_lag1` (mới), `major_change_lag12` (mới) | Mặt bằng, độ phân tán và xu hướng của ngành toàn quốc |
| | `group_mean_lag1`, `group_n_lag1` (mới) | Mặt bằng nhóm ngành |
| | `delta_prog_major`, `delta_major_group`, `inter_school_major` | Vị thế tương đối và tương tác |
""")

# ------------------------------------------------------------------ 4. Trends
md(r"""
## 4. Dữ liệu Google Trends (`silver/trend_*`, `gold/trends_yoy`)

### 4.1 Đặc điểm
""")
code(r"""
queries = lake("silver", "trend_queries")
timeline = lake("silver", "trend_timeline")
peak = timeline.groupby("query_id").interest.max()
print("Tỷ lệ chuỗi có đỉnh < 100 (dấu hiệu chuẩn hóa theo lô):", round(float((queries.max_interest < 100).mean()), 4),
      "| tính lại từ chuỗi tháng:", round(float((peak < 100).mean()), 4), "| chuỗi toàn 0:", round(float((peak == 0).mean()), 4))
batches = queries.assign(batch=queries.request_terms.map(tuple), peak=queries.query_id.map(peak))
per_batch = batches.groupby("batch").agg(size=("query_id", "size"), at_100=("peak", lambda v: int((v == 100).sum())))
print("Số lô gửi Google:", len(per_batch), "| kích thước lô:", per_batch["size"].value_counts().to_dict(),
      "| số chuỗi đạt 100 trong mỗi lô:", per_batch.at_100.value_counts().to_dict())
others = batches[batches.peak < 100].peak
print("Đỉnh của các chuỗi không dẫn đầu lô: trung vị", float(others.median()), "| tỷ lệ đỉnh <= 5:", round(float((others <= 5).mean()), 4))
tl = timeline[timeline.year.between(2016, 2025)]
mean = tl.groupby("query_id").interest.transform("mean")
tl = tl[mean > 0].assign(rel=lambda f: f.interest / f.groupby("query_id").interest.transform("mean"))
profile = tl.groupby("month").rel.mean().round(3)
print("Hồ sơ theo tháng (chuẩn hóa về trung bình của từng chuỗi):", profile.to_dict())
t = yoy[yoy.year.between(2017, 2025)]
display(t.groupby("keyword_type").agg(chuỗi=("keyword", "nunique"), tỷ_lệ_năm_tổng_bằng_0=("window_sum", lambda s: (s == 0).mean()),
                                      tỷ_lệ_yoy_khuyết=("yoy", lambda s: s.isna().mean())).round(3))
kw = lake("silver", "trend_keywords")
print("Từ khóa ngành/nhóm ngành ghép nhầm chủ đề là một trường:",
      kw[kw.keyword_type.isin(["major", "major_group"]) & kw.topic_is_school].groupby("keyword_type").size().to_dict())
regions = lake("silver", "trend_regions"); related = lake("silver", "trend_related_queries")
print("Theo vùng:", regions.query_id.nunique(), "truy vấn | truy vấn liên quan:", related.query_id.nunique(),
      "truy vấn. Cả hai là ảnh chụp toàn kỳ (date_range =", queries.date_range.unique().tolist(), ").")
""")
md(r"""
Dữ liệu theo vùng và truy vấn liên quan là **ảnh chụp tổng hợp toàn kỳ** (không theo năm), nên chứa thông tin của cả các năm
sau năm dự báo. Dùng chúng làm đặc trưng sẽ rò rỉ thông tin tương lai, nên chúng không vào bể ứng viên.

### 4.2 Đặc trưng dự đoán

| Đặc trưng | Giả thuyết |
| --- | --- |
| `trend_school_yoy`, `trend_major_yoy`, `trend_group_yoy` | Log tăng trưởng cùng kỳ tháng 1–6: nhu cầu tăng thì cạnh tranh tăng |
| `trend_major_yoy_clean` (mới) | Như `trend_major_yoy` nhưng để trống khi từ khóa ngành bị ghép nhầm chủ đề là một trường |
""")

# ------------------------------------------------------------------ 5. mô tả từng đặc trưng
md(r"""
## 5. Mô tả từng đặc trưng

Phần này **chỉ mô tả**; nó không quyết định đặc trưng nào vào mô hình. Quyết định thuộc bước 1 của pipeline (chọn tiến dần
từ mốc lag-1, đặc tả D21), nơi mức lợi vòng đầu của từng đặc trưng so với lag-1 được đo (`reports/evaluation.json`,
`feature_selection.steps[1].candidates`).

1. **Mô tả:** tỷ lệ khuyết; tương quan Spearman với nhãn và với phần nhãn chưa được quán tính giải thích
   (`cutoff_rank − prog_prior`), trên các năm đến năm phát triển cuối.
2. **Tương quan giữa các đặc trưng:** các cặp |Spearman| > `model.group_threshold` và các nhóm (thành phần liên thông) mà bước 1
   thử như một ứng viên khối.
3. **Độ dao động do seed:** lý do mỗi "mô hình" là trung bình của 5 LightGBM chỉ khác `random_state` (`model.seeds`). Mô hình có
   lấy mẫu con dòng và cột (`subsample`, `colsample_bytree` = 0,8); một lần huấn luyện đơn lẻ dao động theo seed, và với các
   đặc trưng có tác dụng cỡ 0,001 RMSE, dao động này làm kết luận đổi khi dữ liệu chỉ đổi rất ít. Khoảng tin cậy bootstrap không
   đo được dao động đó.
""")
code(r"""
# Độ dao động do seed: RMSE của từng mô hình đơn lẻ so với RMSE của trung bình 5 seed, cho {prog_prior} và toàn bể.
seed_check = []
for label, feats in (("{prog_prior}", ["prog_prior"]), ("toàn bể", FEATURES)):
    ensemble = oof_rmse(train_view, feats, PARAMS)
    per_seed = [oof_rmse(train_view, feats, {**PARAMS, "seeds": [s]}) for s in PARAMS["seeds"]]
    seed_check.append({"mô hình": label, "RMSE trung bình 5 seed": ensemble, "RMSE từng seed: min": min(per_seed),
                       "RMSE từng seed: max": max(per_seed), "độ lệch chuẩn giữa các seed": float(np.std(per_seed, ddof=1))})
seed_check = pd.DataFrame(seed_check)
display(seed_check.round(5))
""")
code(r"""
desc = []
residual = train_view[TARGET] - train_view.prog_prior
for name in FEATURES:
    x = train_view[name]
    ok = x.notna()
    desc.append({"feature": name,
                 "nguồn": next(s for s, f in FEATURE_SOURCES.items() if name in f),
                 "mới": name in NEW_FEATURES,
                 "tỷ lệ khuyết": float(1 - ok.mean()),
                 "Spearman với nhãn": stats.spearmanr(x[ok], train_view[TARGET][ok]).statistic if x[ok].nunique() > 1 else np.nan,
                 "Spearman với phần dư": stats.spearmanr(x[ok], residual[ok]).statistic if x[ok].nunique() > 1 else np.nan})
table = pd.DataFrame(desc).set_index("feature")
display(table.round(4))
""")
code(r"""
THRESHOLD = float(config["model"]["group_threshold"])
corr = train_view[FEATURES].corr(method="spearman")
pairs = corr.where(np.triu(np.ones(corr.shape, dtype=bool), 1)).stack()
print(f"Các cặp đặc trưng có |Spearman| > {THRESHOLD}:")
print(pairs[pairs.abs() > THRESHOLD].round(3).sort_values(ascending=False).to_string())
groups = correlated_groups(train_view, list(FEATURES), THRESHOLD)
print("Nhóm (ứng viên khối ở bước 1):", groups)
""")

# ------------------------------------------------------------------ 6. quyết định dữ liệu
md(r"""
## 6. Quyết định dữ liệu: dòng điểm chuẩn có môn nhân hệ số

Cleaner không quy đổi điểm của các dòng có môn hệ số hoặc thang 40 (cờ `weighted_subject`), vì không xác định được điểm đã
được trường quy về thang 30 hay chưa. Hai phương án được so sánh trên **cùng một tập đánh giá**: các chương trình-năm
phát triển không có dòng hệ số.
- **Giữ:** dòng hệ số có điểm trong [0, 30] được dùng làm nhãn và làm nguồn đặc trưng trễ.
- **Loại:** dòng hệ số bị loại khỏi phạm vi (`scope_reason = weighted_subject`).

Hai phương án được dựng bằng chính các hàm Spark của Modeler (`scope_rows`, `build_programs`, `build_gold`) với
`modeler.exclude_weighted_subject` đặt tạm thời là `false` và `true`; kết quả chỉ giữ trong bộ nhớ, không ghi vào lakehouse.
""")
code(r"""
from pyspark.sql import functions as F
from admission_core.modeler.features import build_gold
from admission_core.modeler.labels import build_programs, scope_rows
from admission_core.spark import build_spark, to_uri

spark = build_spark(config, "feature-analysis")
try:
    distribution = spark.read.parquet(to_uri(config.lake("gold", "score_distribution")))
    trends = spark.read.parquet(to_uri(config.lake("gold", "trends_yoy")))

    def dev_gold(include_weighted):
        modeler = {**config.raw.get("modeler", {}), "exclude_weighted_subject": not include_weighted}
        variant = replace(config, raw={**config.raw, "modeler": modeler})
        progs = build_programs(scope_rows(spark, variant).filter(F.col("scope_reason").isNull()), distribution).cache()
        g = build_gold(progs, trends, distribution, variant).toPandas()
        flags = progs.select(*KEYS, "weighted_subject").toPandas()
        g = g.merge(flags, on=KEYS, how="left").sort_values(KEYS).reset_index(drop=True)
        return g[g[TARGET].notna() & (g.score_year <= max(DEV))].reset_index(drop=True)

    gold_keep, gold_ex = dev_gold(True), dev_gold(False)
finally:
    spark.stop()

keep_pred = expanding_predictions(gold_keep, FEATURES, PARAMS, DEV, quantiles=False)
ex_pred = expanding_predictions(gold_ex, FEATURES, PARAMS, DEV, quantiles=False)
a = keep_pred.merge(gold_keep[KEYS + ["weighted_subject"]], on=KEYS)
m = a[a.weighted_subject == 0].merge(ex_pred, on=KEYS, suffixes=("_keep", "_ex"))
weighted_test = cluster_bootstrap(m.school_id, m.score_year, (m[f"{TARGET}_keep"] - m.mu_ex) ** 2,
                                  (m[f"{TARGET}_keep"] - m.mu_keep) ** 2, REPS, SEED, root=True)
in_dev = gold_keep.score_year.isin(DEV)
print("Chương trình-năm có dòng hệ số (năm phát triển):", int((gold_keep.loc[in_dev, "weighted_subject"] == 1).sum()),
      "| tập đánh giá chung:", len(m), "| nhãn trùng nhau trên tập chung:", bool(np.allclose(m[f"{TARGET}_keep"], m[f"{TARGET}_ex"])))
print(f"RMSE(loại) − RMSE(giữ) = {weighted_test['gain']:.5f}, CI 95% [{weighted_test['ci_low']:.5f}; {weighted_test['ci_high']:.5f}]")
w = gold_keep.loc[in_dev]
print("RMSE của lag-1 trên chương trình có / không có dòng hệ số:",
      round(rmse(w[w.weighted_subject == 1][TARGET], w[w.weighted_subject == 1].prog_prior), 4),
      round(rmse(w[w.weighted_subject == 0][TARGET], w[w.weighted_subject == 0].prog_prior), 4))
""")

# ------------------------------------------------------------------ 7. tóm tắt
md(r"""
## 7. Tóm tắt (sinh tự động) và xuất kết quả
Kết quả được ghi vào `reports/feature_analysis.json` để đặc tả trích dẫn.
""")
code(r"""
summary = {
    "development_years": DEV, "params": PARAMS, "bootstrap_reps": REPS,
    "labelled_program_years": int(len(labelled)), "gold_rows": int(len(gold)),
    "scope_reason": rows.scope_reason.fillna("in_scope").value_counts().to_dict(),
    "model_scope_by_year": {int(y): v for y, v in modeler_audit["model_scope_by_year"].items()},
    "forecast_year_rows": int((rows.scope_reason == "forecast_year").sum()),
    "duplicate_rounds": dup, "population_2025_over_2024": share.to_dict(),
    "trends_batches": {"queries": int(len(queries)), "batches": int(len(per_batch)),
                       "peak_below_100": float((peak < 100).mean()), "all_zero": float((peak == 0).mean()),
                       "series_at_100_per_batch": {int(k): int(v) for k, v in per_batch.at_100.value_counts().items()},
                       "non_leader_peak_median": float(others.median()), "non_leader_peak_le_5": float((others <= 5).mean())},
    "pacf": pacf.round(4).to_dict("records"), "persistence": persist.to_dict("records"),
    "correlated_pairs": [{"a": a, "b": b, "spearman": float(v)} for (a, b), v in pairs[pairs.abs() > THRESHOLD].items()],
    "groups": groups,
    "weighted_subject_test": weighted_test,
    "seed_check": seed_check.to_dict("records"),
    "features": table.reset_index().replace({np.nan: None}).to_dict("records"),
}
out = config.path("reports") / "feature_analysis.json"
out.write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
print(f"- {len(table)} đặc trưng được mô tả; {len(groups)} nhóm tương quan: {groups}.")
print(f"- Lag-1 phân vị: PACF bậc 1..3 = {', '.join(f'{v:.3f}' for v in pacf.PACF)}.")
print(f"- Dòng hệ số: RMSE(loại) − RMSE(giữ) = {weighted_test['gain']:.5f} [{weighted_test['ci_low']:.5f}; {weighted_test['ci_high']:.5f}].")
print("Đã ghi", out)
""")

nb = nbf.v4.new_notebook(cells=cells)
nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
client = NotebookClient(nb, timeout=7200, kernel_name="python3", resources={"metadata": {"path": str(HERE.parent)}})
client.execute()
nbf.write(nb, OUT)
print("Đã ghi", OUT)
