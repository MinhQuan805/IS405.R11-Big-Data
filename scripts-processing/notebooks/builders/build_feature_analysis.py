"""Sinh scripts-processing/notebooks/feature-analysis.ipynb từ mã nguồn (chạy từ thư mục gốc dự án, rồi jupyter nbconvert --execute)."""
import nbformat as nbf

cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s.strip()))
code = lambda s: cells.append(nbf.v4.new_code_cell(s.strip()))

md(r"""
# Phân tích dữ liệu và kiểm nghiệm đặc trưng (Modeler)

Notebook kiểm nghiệm bằng dữ liệu các giả định và **từng đặc trưng ứng viên** của Modeler trước khi cài đặt bằng Spark.
Kết quả được ghi vào mục "Kết quả kiểm nghiệm thực tế" của `docs/problem-specification.md`.

- **Đầu vào:** các bảng Silver do Cleaner sinh ra (`python -m admission_core clean`).
- **Cài đặt tham chiếu:** `prototype.py` (pandas + duckdb) dựng phổ điểm, nhãn `cutoff_rank` và 38 đặc trưng ứng viên.
  Modeler bằng Spark phải cho kết quả trùng với bản tham chiếu.
- **Thông tin có tại thời điểm dự báo:** điểm chuẩn đến năm trước, phổ điểm năm nay (chưa có thì dùng phổ điểm mới nhất)
  và Google Trends tháng 1–6. Không có đề án tuyển sinh năm nay: tổ hợp, ngành, tỉnh của chương trình lấy từ dòng điểm
  chuẩn năm trước.
- **Phạm vi mô hình:** chương trình-năm có điểm chuẩn năm trước và ít nhất `scope.min_history_years` năm có nhãn trước đó.
- **Giao thức:** mọi phép đo dùng để quyết định chỉ chạy trên các **năm phát triển** (dự báo năm $y$ bằng mô hình học từ
  các năm $< y$). Năm holdout không được dùng trong notebook này.
""")

code(r"""
import json, sys, time, warnings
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
sys.path.insert(0, str(ROOT / "scripts-processing" / "notebooks"))
import prototype as P

pd.set_option("display.width", 200); pd.set_option("display.max_columns", 40); pd.set_option("display.max_colwidth", 80)
ref = P.load_reference()   # phạm vi theo cấu hình, gồm modeler.exclude_weighted_subject
config, cdf, lookup, rows, programs, yoy, gold = (ref[k] for k in ("config", "cdf", "lookup", "rows", "programs", "yoy", "gold"))
DEV = list(config["evaluation"]["development_years"])
PARAMS = dict(config["model"]["params"])
REPS, SEED = int(config["evaluation"]["bootstrap_reps"]), int(config["evaluation"]["seed"])
audit = json.loads((config.path("reports") / "clean_audit.json").read_text(encoding="utf-8"))
labelled = gold[gold.cutoff_rank.notna()].reset_index(drop=True)
train_view = labelled[labelled.score_year <= max(DEV)]          # chỉ năm phát triển và trước đó
print("Gold tham chiếu:", gold.shape, "| dòng có nhãn:", len(labelled), "| dùng cho mô tả (<= năm phát triển cuối):", len(train_view))
print("Năm phát triển:", DEV)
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
## 1. Dữ liệu phổ điểm (`silver/exam_scores`)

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
# Kiểm chứng độc lập phép tra phân vị: numpy trên điểm thô so với bảng phổ điểm.
s = np.sort(duckdb.sql(f"select round(Toan+VatLy+HoaHoc, 2) s from read_parquet('{exam}') where score_year=2023 "
                       "and Toan is not null and VatLy is not null and HoaHoc is not null").df().s.to_numpy())
check = pd.DataFrame([{"điểm": c, "numpy": 1 - np.searchsorted(s, c, side="left") / len(s),
                       "bảng phổ điểm": float(lookup.rank(2023, "A00", c))} for c in [12.0, 18.5, 21.25, 24.75, 27.3]])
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
        g = cdf[(cdf.score_year == year) & (cdf.block == block)]
        ax.plot(g.score_value, g.rank_ge, label=str(year))
    ax.set(title=f"rank_ge theo điểm, {block}", xlabel="tổng điểm", ylabel="tỷ lệ đạt ít nhất mức điểm"); ax.legend()
plt.tight_layout(); plt.show()
at24 = {b: {int(y): round(float(lookup.rank(y, b, 24.0)), 4) for y in lookup.years} for b in ["A00", "D01"]}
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
## 2. Dữ liệu điểm chuẩn (`silver/cutoff_scores`) và nhãn `cutoff_rank`

### 2.1 Phạm vi và nhãn
""")
code(r"""
display(rows.scope_reason.fillna("trong phạm vi").value_counts().rename("số dòng").to_frame())
print("Chương trình-năm có nhãn:", len(programs), "| không xác định được ngành:", int(programs.major_name.isna().sum()))
print("Số dòng điểm chuẩn trên một chương trình-năm:", programs.cutoff_rows.value_counts().sort_index().head(8).to_dict())
scope_table = P.model_scope(config, programs)
model_scope = (scope_table.assign(history_scope=scope_table.history_scope.fillna("in_scope"))
               .groupby(["score_year", "history_scope"]).size().unstack(fill_value=0))
print("Phạm vi mô hình theo năm (năm dự báo là danh sách chương trình năm cuối có nhãn):")
display(model_scope)
fy = rows[rows.scope_reason == "forecast_year"]
print(f"Dòng THPT đại học của năm dự báo {config.scope['forecast_year']} có trong dữ liệu thô:", len(fy),
      "| chương trình:", fy[["school_id", "score_code"]].drop_duplicates().shape[0])
w = rows[rows.score_admission_name.eq(P.THPT) & rows.school_type.eq("Đại học") & rows.weighted_subject.astype(bool)]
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
persist = pd.DataFrame([{"năm": int(y), "n": len(g), "RMSE lag-1 phân vị": P.rmse(g.cutoff_rank, g.prog_lag1),
                         "RMSE điểm chuẩn năm trước tra phổ năm nay": P.rmse(g.cutoff_rank, g.score_prior)}
                        for y, g in lab.groupby("score_year")]).round(4)
display(persist)
records = []
panel = train_view[["cutoff_rank", "prog_lag1", "prog_lag2", "prog_lag3"]]
for k in (1, 2, 3):
    lags = [f"prog_lag{i}" for i in range(1, k + 1)]
    d = panel.dropna(subset=lags)
    y, x = d.cutoff_rank.to_numpy(), d[lags[-1]].to_numpy()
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
## 3. Dữ liệu trường và danh mục ngành (`silver/majors`, phân giải ngành trong `silver/cutoff_scores`)

### 3.1 Đặc điểm
""")
code(r"""
valid = rows[rows.scope_reason.isna()]
print("Cách phân giải ngành của dòng trong phạm vi:", valid.major_mapping_method.value_counts().to_dict())
majors = P.read_silver(config, "majors")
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
## 4. Dữ liệu Google Trends (`silver/trend_*`)

### 4.1 Đặc điểm
""")
code(r"""
queries = P.read_silver(config, "trend_queries")
timeline = P.read_silver(config, "trend_timeline")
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
kw = P.read_silver(config, "trend_keywords")
print("Từ khóa ngành/nhóm ngành ghép nhầm chủ đề là một trường:",
      kw[kw.keyword_type.isin(["major", "major_group"]) & kw.topic_is_school].groupby("keyword_type").size().to_dict())
regions = P.read_silver(config, "trend_regions"); related = P.read_silver(config, "trend_related_queries")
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

# ------------------------------------------------------------------ 5. kiểm nghiệm từng đặc trưng
md(r"""
## 5. Kiểm nghiệm từng đặc trưng

Bốn phép đo cho **mọi** đặc trưng trong bể 38 ứng viên, trên năm phát triển:

1. **Mô tả:** tỷ lệ khuyết; tương quan Spearman với nhãn và với phần nhãn chưa được quán tính giải thích
   (`cutoff_rank − prog_prior`).
2. **Thêm một (add-one):** mô hình chỉ có đặc trưng đó, so với **mô hình rỗng** (lag-1 cộng mức thay đổi trung bình của các
   năm học); mức giảm RMSE ngoài mẫu. Đo **tín hiệu riêng** của đặc trưng so với quán tính.
3. **Bỏ một (drop-one):** mô hình với toàn bộ bể, bỏ đặc trưng đó; mức tăng RMSE. Đo **đóng góp không thay thế được**.
4. **Bỏ một theo nhóm:** gom các đặc trưng có |Spearman| > 0,9 thành nhóm và bỏ cả nhóm một lần, vì khi bỏ từng đặc trưng thì
   đặc trưng trùng với nó bù lại và mức tăng RMSE bị che.

**Vai trò của kết luận** (đặc tả D20): các nhãn ở đây chỉ mô tả từng đặc trưng. Chúng **không** lọc ứng viên: bước chọn tiến
dần ở `model-training.ipynb` thử cả 38 đặc trưng, bắt đầu từ mô hình rỗng.

**Mục tiêu học** (đặc tả D19): mọi mô hình học phần thay đổi so với lag-1, `cutoff_rank − prog_prior`, và dự báo
`prog_prior` + phần thay đổi. Mô hình rỗng chính là lag-1, nên mỗi mức giảm RMSE đo đúng phần cải thiện so với lag-1.

Khoảng tin cậy 95% bằng bootstrap theo cụm trường (500 lần). Siêu tham số là giá trị mặc định trong cấu hình; tinh chỉnh
thuộc `model-training.ipynb`.

**Mỗi "mô hình" là trung bình dự báo của 5 LightGBM chỉ khác `random_state`** (`model.seeds`). Lý do: mô hình có lấy mẫu
con dòng và cột (`subsample`, `colsample_bytree` = 0,8); một lần huấn luyện đơn lẻ dao động theo seed, và với các đặc trưng
có tác dụng cỡ 0,001 RMSE, dao động này làm kết luận đổi khi dữ liệu chỉ đổi rất ít. Khoảng tin cậy bootstrap theo trường
không đo được dao động đó. Ô ngay dưới đo trực tiếp độ dao động giữa các seed.
""")
code(r"""
# Độ dao động do seed: RMSE của từng mô hình đơn lẻ so với RMSE của trung bình 5 seed, cho {prog_prior} và toàn bể.
frame = train_view.reset_index(drop=True)
in_dev = frame.score_year.isin(DEV)
seed_check = []
for label, feats in (("{prog_prior}", ["prog_prior"]), ("toàn bể", P.ALL_FEATURES)):
    ensemble = P.rmse(frame.cutoff_rank[in_dev], P.expanding_oof(frame, feats, PARAMS, DEV)[in_dev])
    per_seed = []
    for seed in tuple(P.SEEDS):
        saved, P.SEEDS = P.SEEDS, (seed,)
        try:
            per_seed.append(P.rmse(frame.cutoff_rank[in_dev], P.expanding_oof(frame, feats, PARAMS, DEV)[in_dev]))
        finally:
            P.SEEDS = saved
    seed_check.append({"mô hình": label, "RMSE trung bình 5 seed": ensemble, "RMSE từng seed: min": min(per_seed),
                       "RMSE từng seed: max": max(per_seed), "độ lệch chuẩn giữa các seed": float(np.std(per_seed, ddof=1))})
seed_check = pd.DataFrame(seed_check)
display(seed_check.round(5))
""")
code(r"""
data = train_view.reset_index(drop=True)
dev = data.score_year.isin(DEV)
y, clusters = data.loc[dev, "cutoff_rank"], data.loc[dev, "school_id"]
cache = {}
def oof(features):
    key = tuple(sorted(features))
    if key not in cache:
        cache[key] = P.expanding_oof(data, features, PARAMS, DEV).loc[dev]
    return cache[key]
started = time.perf_counter()
# Mô hình rỗng của mục tiêu "thay đổi so với lag-1": lag-1 + mức thay đổi trung bình của các năm học.
const = oof([])
results = []
full = oof(P.ALL_FEATURES)
for name in P.ALL_FEATURES:
    add = P.cluster_bootstrap_gain(y, const, oof([name]), clusters, REPS, SEED)
    drop = P.cluster_bootstrap_gain(y, oof([f for f in P.ALL_FEATURES if f != name]), full, clusters, REPS, SEED)
    results.append({"feature": name, "add_gain": add["gain"], "add_ci_low": add["ci_low"], "add_ci_high": add["ci_high"],
                    "drop_gain": drop["gain"], "drop_ci_low": drop["ci_low"], "drop_ci_high": drop["ci_high"]})
tests = pd.DataFrame(results).set_index("feature")
print(f"Số mô hình đã huấn luyện: {len(cache) * len(DEV) * len(P.SEEDS)} ({len(P.SEEDS)} seed mỗi lần) | thời gian: {time.perf_counter() - started:.0f} s")
print(f"RMSE ngoài mẫu (năm phát triển): lag-1 {P.rmse(y, data.loc[dev, 'prog_prior']):.5f} | mô hình rỗng {P.rmse(y, const):.5f} | "
      f"toàn bộ bể {P.rmse(y, full):.5f}")
""")
code(r"""
desc = []
residual = train_view.cutoff_rank - train_view.prog_prior
for name in P.ALL_FEATURES:
    x = train_view[name]
    ok = x.notna()
    desc.append({"feature": name,
                 "nguồn": next(s for s, f in P.FEATURE_SOURCES.items() if name in f),
                 "mới": name in P.NEW_FEATURES,
                 "tỷ lệ khuyết": float(1 - ok.mean()),
                 "Spearman với nhãn": stats.spearmanr(x[ok], train_view.cutoff_rank[ok]).statistic if x[ok].nunique() > 1 else np.nan,
                 "Spearman với phần dư": stats.spearmanr(x[ok], residual[ok]).statistic if x[ok].nunique() > 1 else np.nan})
desc = pd.DataFrame(desc).set_index("feature")

def verdict(r):
    if r.drop_ci_low > 0:
        return "đóng góp riêng"
    if r.drop_ci_high < 0 or r.add_ci_high < 0:
        return "gây hại"
    if r.add_ci_low > 0:
        return "có tín hiệu, trùng lặp"
    return "không đo được tác dụng"

table = desc.join(tests)
table["kết luận"] = table.apply(verdict, axis=1)
display(table.round(5).sort_values(["nguồn", "drop_gain"], ascending=[True, False]))
print(table["kết luận"].value_counts().to_dict())
""")
code(r"""
corr = train_view[P.ALL_FEATURES].corr(method="spearman")
pairs = corr.where(np.triu(np.ones(corr.shape, dtype=bool), 1)).stack()
print("Các cặp đặc trưng có |Spearman| > 0,9:")
print(pairs[pairs.abs() > 0.9].round(3).sort_values(ascending=False).to_string())

# Bỏ một theo nhóm: nhóm = thành phần liên thông của đồ thị nối hai đặc trưng có |Spearman| > 0,9.
group_of = {f: f for f in P.ALL_FEATURES}
def root(f):
    while group_of[f] != f:
        f = group_of[f]
    return f
for a, b in pairs[pairs.abs() > 0.9].index:
    group_of[root(a)] = root(b)
groups = {}
for f in P.ALL_FEATURES:
    groups.setdefault(root(f), []).append(f)
group_tests = []
for members in (g for g in groups.values() if len(g) > 1):
    drop = P.cluster_bootstrap_gain(y, oof([f for f in P.ALL_FEATURES if f not in members]), full, clusters, REPS, SEED)
    single = table.loc[members, "drop_gain"]
    group_tests.append({"nhóm": members, "drop_gain nhóm": drop["gain"], "ci_low": drop["ci_low"], "ci_high": drop["ci_high"],
                        "drop_gain từng đặc trưng (lớn nhất)": float(single.max())})
group_tests = pd.DataFrame(group_tests)
display(group_tests.round(5))
""")

# ------------------------------------------------------------------ 6. quyết định dữ liệu
md(r"""
## 6. Quyết định dữ liệu: dòng điểm chuẩn có môn nhân hệ số

Cleaner không quy đổi điểm của các dòng có môn hệ số hoặc thang 40 (cờ `weighted_subject`), vì không xác định được điểm đã
được trường quy về thang 30 hay chưa. Hai phương án được so sánh trên **cùng một tập đánh giá**: các chương trình-năm
phát triển không có dòng hệ số.
- **Giữ:** dòng hệ số có điểm trong [0, 30] được dùng làm nhãn và làm nguồn đặc trưng trễ.
- **Loại:** dòng hệ số bị loại khỏi phạm vi (`scope_reason = weighted_subject`).

Phương án được dùng cho toàn bộ notebook là `modeler.exclude_weighted_subject` trong cấu hình; phép so sánh dưới đây dựng
cả hai phương án độc lập với lựa chọn đó.
""")
code(r"""
# Hai phương án được dựng riêng, không phụ thuộc lựa chọn hiện tại của cấu hình (modeler.exclude_weighted_subject).
# Cờ weighted_subject của chương trình-năm lấy từ bảng nhãn (không phải đặc trưng).
keys = P.KEYS
def dev_gold(include_weighted):
    r = P.load_reference(config, include_weighted=include_weighted)
    g = r["gold"].merge(r["programs"][keys + ["weighted_subject"]], on=keys, how="left")
    return g[g.cutoff_rank.notna() & (g.score_year <= max(DEV))].reset_index(drop=True)
gold_keep, gold_ex = dev_gold(True), dev_gold(False)
in_dev = gold_keep.score_year.isin(DEV)
common = gold_keep.loc[in_dev & (gold_keep.weighted_subject == 0), keys].merge(
    gold_ex.loc[gold_ex.score_year.isin(DEV), keys], on=keys)
keep_pred = P.expanding_oof(gold_keep, P.ALL_FEATURES, PARAMS, DEV)
ex_pred = P.expanding_oof(gold_ex, P.ALL_FEATURES, PARAMS, DEV)
a = gold_keep.assign(p=keep_pred).merge(common, on=keys)
b = gold_ex.assign(p=ex_pred).merge(common, on=keys)
m = a.merge(b, on=keys, suffixes=("_keep", "_ex"))
weighted_test = P.cluster_bootstrap_gain(m.cutoff_rank_keep, m.p_ex, m.p_keep, m.school_id, REPS, SEED)
print("Chương trình-năm có dòng hệ số (năm phát triển):", int((gold_keep.loc[in_dev, "weighted_subject"] == 1).sum()),
      "| tập đánh giá chung:", len(m), "| nhãn trùng nhau trên tập chung:", bool(np.allclose(m.cutoff_rank_keep, m.cutoff_rank_ex)))
print(f"RMSE(loại) − RMSE(giữ) = {weighted_test['gain']:.5f}, CI 95% [{weighted_test['ci_low']:.5f}; {weighted_test['ci_high']:.5f}]")
w = gold_keep.loc[in_dev]
print("RMSE của lag-1 trên chương trình có / không có dòng hệ số:",
      round(P.rmse(w[w.weighted_subject == 1].cutoff_rank, w[w.weighted_subject == 1].prog_prior), 4),
      round(P.rmse(w[w.weighted_subject == 0].cutoff_rank, w[w.weighted_subject == 0].prog_prior), 4))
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
    "model_scope_by_year": {int(y): {k: int(v) for k, v in r.items()} for y, r in model_scope.iterrows()},
    "forecast_year_rows": int((rows.scope_reason == "forecast_year").sum()),
    "duplicate_rounds": dup, "population_2025_over_2024": share.to_dict(),
    "trends_batches": {"queries": int(len(queries)), "batches": int(len(per_batch)),
                       "peak_below_100": float((peak < 100).mean()), "all_zero": float((peak == 0).mean()),
                       "series_at_100_per_batch": {int(k): int(v) for k, v in per_batch.at_100.value_counts().items()},
                       "non_leader_peak_median": float(others.median()), "non_leader_peak_le_5": float((others <= 5).mean())},
    "pacf": pacf.round(4).to_dict("records"), "persistence": persist.to_dict("records"),
    "rmse_dev": {"lag1": P.rmse(y, data.loc[dev, "prog_prior"]), "null_model": P.rmse(y, const),
                 "full_pool": P.rmse(y, full)},
    "group_drop": group_tests.to_dict("records"),
    "weighted_subject_test": weighted_test,
    "seed_check": seed_check.to_dict("records"),
    "features": table.reset_index().replace({np.nan: None}).to_dict("records"),
}
out = config.path("reports") / "feature_analysis.json"
out.write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
for v, g in table.groupby("kết luận"):
    print(f"- {v} ({len(g)}): {', '.join(g.index)}")
print(f"- Lag-1 phân vị: PACF bậc 1..3 = {', '.join(f'{v:.3f}' for v in pacf.PACF)}.")
print(f"- Dòng hệ số: RMSE(loại) − RMSE(giữ) = {weighted_test['gain']:.5f} [{weighted_test['ci_low']:.5f}; {weighted_test['ci_high']:.5f}].")
print("Đã ghi", out)
""")

nb = nbf.v4.new_notebook()
nb["cells"] = cells
nb["metadata"] = {"kernelspec": {"display_name": "admission-venv", "language": "python", "name": "admission-venv"},
                  "language_info": {"name": "python"}}
nbf.write(nb, "scripts-processing/notebooks/feature-analysis.ipynb")
print("ok", len(cells))
