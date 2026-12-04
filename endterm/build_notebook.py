"""Writes endterm.ipynb from the cells below. Run: python build_notebook.py"""
import nbformat as nbf

cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s.strip()))
code = lambda s: cells.append(nbf.v4.new_code_cell(s.strip()))

md("""
# End-term: scalable least squares on NUFORC reporting delays

CSE558 Data Science, Monsoon 2026, IIIT-Delhi. Group dazzlingDataminers.

**Problem.** How many days after a sighting will a report be filed? We predict
`log(1 + reporting delay in days)` from what the report says about the sighting (when, where, what shape, how long),
with least squares. Then we ask how few rows we need to fit the same model.

Methods used (all from the course):

| Piece | Lecture |
|---|---|
| Least squares = MLE under Gaussian noise; ridge = MAP with a Gaussian prior | L9, L10 |
| Principal-component regression (top-k right singular vectors) | L20 |
| Length-squared row sampling, reweighted by 1/(m p_i) | L21 |
| Gaussian sketch-and-solve, N(0, 1/m) entries | L18, L19, L22 |
| Sparse sketch, one nonzero per column: a Count-Min-style hashed table with random signs | L13, L15-L16, L22 |
| Sensitivity coreset | end-term guideline |

The data file must be at `../data/nuforc_reports.json` (see the main README).
""")

md("## 0. Setup")
code("""
import sys, time, json
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
import scipy.sparse as sp
import matplotlib
import matplotlib.pyplot as plt

from prepare import load_clean, ROOT

SEED = 42
FIG = Path("figures"); FIG.mkdir(exist_ok=True)
OUT = Path("outputs"); OUT.mkdir(exist_ok=True)

SIZES = [500, 1000, 2000, 5000, 10000, 20000]   # rows kept
REPS = 5                                         # repetitions per size, median reported
METHODS = ["uniform", "length-squared", "gaussian sketch", "sparse sketch", "coreset"]

print("python", sys.version.split()[0])
for m in (np, pd, scipy, matplotlib):
    print(m.__name__, m.__version__)
""")

md("""
## 1. Data and the one split

We reuse the midterm cleaning (`prepare.py`, same code as `../notebook.ipynb`) and the midterm 80/20 split
(seed 42, saved in `../outputs/explore_ids.csv`). It was drawn before anything else and is never redrawn:
exploration set = **training set**, confirmation set = **test set**.

The split is random rather than by year. A report's delay is not a time series we forecast: every report is a
separate filing, and the sighting year is one of the features. Splitting by year would put all 1970s sightings
(filed decades late) in training and none in test.

Rows kept: people's reports (no MADAR sensor alerts, no empty text) with a valid sighting date and a reporting
delay of at least -1 day (-1 is the time-zone case from the midterm, set to 0).
""")
code("""
clean = load_clean()
train_ids = set(pd.read_csv(ROOT / "outputs" / "explore_ids.csv")["report_link"])

use = clean[~clean["is_junk"] & clean["date_ok"] & ~clean["lag_error"] & clean["lag_reported_days"].notna()].copy()
use["target"] = np.log1p(use["lag_reported_days"].astype(float).clip(lower=0))
is_train = use["report_link"].isin(train_ids).to_numpy()
print(f"cleaned reports: {len(clean):,}   usable: {len(use):,}   train: {is_train.sum():,}   test: {(~is_train).sum():,}")
""")

md("""
### Features

Reporting delay columns (`lag_reported_days`, `lag_posted_days`) and the posting date are left out: they *are* the
answer. Missing hour or duration is filled with the **training** median and gets its own 0/1 column, so the model can
tell a filled value from a real one.
""")
code("""
num = pd.DataFrame({
    "year": use["year"].astype(float),
    "day": use["day"].astype(float),
    "hour": use["hour"].astype(float),
    "log10_duration_s": np.log10(use["duration_seconds"].astype(float)),
})
for c in ["hour", "log10_duration_s"]:
    num[c + "_missing"] = num[c].isna().astype(float)
    num[c] = num[c].fillna(num.loc[is_train, c].median())

flags = use[["date_precise", "time_ok", "duration_ok", "shape_missing", "nuforc_hoax", "is_weekend"]].astype(float)
onehot = pd.concat([pd.get_dummies(use[c].astype(str), prefix=c, dtype=float)
                    for c in ["shape_group", "country_group", "month", "weekday", "us_state"]], axis=1)
X_df = pd.concat([num, flags, onehot], axis=1)
X_df = X_df.loc[:, X_df[is_train].std() > 0]          # drop columns constant on the training set

blocks = pd.Series({"numeric + missing flags": num.shape[1], "0/1 flags": flags.shape[1],
                    "one-hot (shape, country, month, weekday, state)": onehot.shape[1],
                    "kept (non-constant on train)": X_df.shape[1]})
print(blocks.to_string())
print(f"\\nsize after encoding: {len(X_df):,} x {X_df.shape[1]} = {len(X_df) * X_df.shape[1]:,} cells (>= 3,000,000)")
""")

md("Standardise with **training** means and SDs only, then add an intercept column. Rows of `D = [A b]` are what we sample.")
code("""
Xv = X_df.to_numpy()
mu, sd = Xv[is_train].mean(0), Xv[is_train].std(0)
Z = (Xv - mu) / sd
A_all = np.c_[np.ones(len(Z)), Z]
y_all = use["target"].to_numpy()

A, b = A_all[is_train], y_all[is_train]
A_te, b_te = A_all[~is_train], y_all[~is_train]
n, d = A.shape
print(f"train A: {n:,} x {d}   test: {len(A_te):,} x {d}")

size = pd.DataFrame({"rows": [len(clean), len(use), n, len(A_te)], "columns": [clean.shape[1], X_df.shape[1], d, d]},
                    index=["cleaned (midterm)", "usable, encoded", "train", "test"])
size["cells"] = size["rows"] * size["columns"]
size.to_csv(OUT / "size.csv")
size
""")

md("## 2. Model: least squares, against ridge (MAP), PCR and a constant")
md("""
Least squares minimises `F(P, x) = sum_i (a_i^T x - b_i)^2`. It is the MLE when the noise is Gaussian (L9), it has a
closed form, its parameters can be compared directly (Plot 5), and every sketching result in L21-L22 is about it.

Other models, tuned on a 20% validation slice **of the training set** (seed 42), never on test:
- **Ridge** = MAP with a N(0, 1/lambda) prior on each weight (L10: the prior acts like pseudo-data).
- **PCR**: least squares on the top-k right singular vectors of the training matrix (L20).
- **Mean only**: predicts the training mean.
""")
code("""
def solve(A_, b_, w=None):
    \"\"\"(Weighted) least squares with the same solver everywhere.\"\"\"
    if w is not None:
        r = np.sqrt(w)
        A_, b_ = A_ * r[:, None], b_ * r
    return np.linalg.lstsq(A_, b_, rcond=None)[0]

def rmse(x, A_=None, b_=None):
    A_ = A_te if A_ is None else A_; b_ = b_te if b_ is None else b_
    return float(np.sqrt(np.mean((A_ @ x - b_) ** 2)))

def r2(x, A_=None, b_=None):
    A_ = A_te if A_ is None else A_; b_ = b_te if b_ is None else b_
    return float(1 - np.sum((A_ @ x - b_) ** 2) / np.sum((b_ - b_.mean()) ** 2))

def F(x, A_=A, b_=b):
    return float(np.sum((A_ @ x - b_) ** 2))

# full model, timed (median of 5 fits)
times = []
for _ in range(5):
    t0 = time.perf_counter(); x_star = solve(A, b); times.append(time.perf_counter() - t0)
T_full = float(np.median(times))
opt = F(x_star)
print(f"T_full = {T_full:.3f} s   opt = F(P, x*) = {opt:,.1f}   test RMSE = {rmse(x_star):.4f}   test R2 = {r2(x_star):.4f}")
""")
code("""
rng_val = np.random.default_rng(SEED)
val = rng_val.random(n) < 0.2
A_fit, b_fit, A_val, b_val = A[~val], b[~val], A[val], b[val]

def ridge(A_, b_, lam):
    P = np.eye(A_.shape[1]); P[0, 0] = 0            # no penalty on the intercept
    return np.linalg.solve(A_.T @ A_ + lam * P, A_.T @ b_)

def pcr(A_, b_, k):
    U, s, Vt = np.linalg.svd(A_[:, 1:], full_matrices=False)
    Vk = Vt[:k].T
    c = solve(np.c_[np.ones(len(A_)), A_[:, 1:] @ Vk], b_)
    return np.r_[c[0], Vk @ c[1:]]

lams = [0.1, 1, 10, 100, 1000, 10000]
ks = [5, 10, 20, 40, 60, 80, d - 1]
val_ridge = {lam: rmse(ridge(A_fit, b_fit, lam), A_val, b_val) for lam in lams}
val_pcr = {k: rmse(pcr(A_fit, b_fit, k), A_val, b_val) for k in ks}
lam_best = min(val_ridge, key=val_ridge.get); k_best = min(val_pcr, key=val_pcr.get)
print("validation RMSE, ridge:", {k: round(v, 4) for k, v in val_ridge.items()}, "-> lambda =", lam_best)
print("validation RMSE, PCR:  ", {k: round(v, 4) for k, v in val_pcr.items()}, "-> k =", k_best)

def timed(f):
    t0 = time.perf_counter(); x = f(); return x, time.perf_counter() - t0

models = {
    "least squares (MLE)": lambda: solve(A, b),
    f"ridge / MAP (lambda={lam_best})": lambda: ridge(A, b, lam_best),
    f"PCR (k={k_best})": lambda: pcr(A, b, k_best),
    f"PCR (k=10)": lambda: pcr(A, b, 10),
    "mean only": lambda: np.r_[b.mean(), np.zeros(d - 1)],
}
rows = []
for name, f in models.items():
    x, t = timed(f)
    rows.append({"model": name, "test RMSE": rmse(x), "test R2": r2(x), "fit time (s)": t})
model_table = pd.DataFrame(rows).round(4)
model_table.to_csv(OUT / "model_comparison.csv", index=False)
model_table
""")

md("""
## 3. Summaries of the rows

We reduce **rows only**; all columns are kept. Each method returns a small weighted problem `(SA, Sb)` solved with
the same `solve`. For every size m and repetition r, the seed is `1000 * r + m` for every method, so a run can be
re-created on its own.

- **uniform** (baseline): m rows without replacement, weight n/m.
- **length-squared** (L21): row i with `p_i = ||[a_i, b_i]||^2 / ||[A b]||_F^2`, m draws with replacement, weight
  `1/(m p_i)`. This is the AMM estimator for `D^T D` with `B = A^T`, and `D^T D` holds both `A^T A` and `A^T b`, which
  is all the normal equations need.
- **gaussian sketch** (L18, L22): `S` is m x n with N(0, 1/m) entries; solve `min ||S A x - S b||`. Built in
  column blocks so memory stays small.
- **sparse sketch** (L22; hashing as in Count-Min, L15-L16): row i of D is added, with a random sign, into bucket
  h(i) of an m-row table. One pass over the data, cost nnz(D). Unlike Count-Min the signs make it unbiased:
  `E[S^T S] = I`.
- **coreset**: sensitivity sampling (Section 5).
""")
code("""
D = np.c_[A, b]
row_sq = np.einsum("ij,ij->i", D, D)

def build_uniform(m, rng):
    idx = rng.choice(n, m, replace=False)
    return A[idx], b[idx], np.full(m, n / m)

def build_length_squared(m, rng):
    p = row_sq / row_sq.sum()
    idx = rng.choice(n, m, replace=True, p=p)
    return A[idx], b[idx], 1.0 / (m * p[idx])

def build_gaussian(m, rng, block=8192):
    SD = np.zeros((m, d + 1))
    for s in range(0, n, block):
        e = min(n, s + block)
        SD += rng.standard_normal((m, e - s)) @ D[s:e]
    SD /= np.sqrt(m)
    return SD[:, :-1], SD[:, -1], None

def build_sparse(m, rng):
    h = rng.integers(0, m, n)
    sgn = rng.choice([-1.0, 1.0], n)
    S = sp.csr_matrix((sgn, (h, np.arange(n))), shape=(m, n))
    SD = S @ D
    return SD[:, :-1], SD[:, -1], None
""")

md("""
Why length-squared can help here: after standardising, a row from a rare category (a small state, a rare shape)
has a large value in that one-hot column, so row lengths are uneven. Uniform sampling misses those rows; length-squared
sampling keeps them and down-weights them.
""")
code("""
ratio = row_sq / np.median(row_sq)
row_norms = pd.Series({"median ||row||^2": float(np.median(row_sq)), "max / median": float(ratio.max()),
                       "rows above 10 x median": int((ratio > 10).sum()),
                       "share of ||D||_F^2 in top 1% rows": float(np.sort(row_sq)[::-1][: n // 100].sum() / row_sq.sum()),
                       "uniform p_i": 1 / n, "max length-squared p_i": float(row_sq.max() / row_sq.sum())})
row_norms.to_csv(OUT / "row_norms.csv", header=["value"])
row_norms
""")

md("""
## 4. Coreset (guideline steps 1-3)

1. **Rough models.** In each repetition, fit least squares on 5 uniform samples of 1,000 rows (5 seeds) to get
   x~_1..x~_5, and report `alpha_t = F(P, x~_t) / opt`.
2. **Sensitivity.** `s_i = max_t [ f_i(x~_t) / F(P, x~_t) + 1/n ]` with `f_i(x) = (a_i^T x - b_i)^2`. No clusters, so
   `|G_i,t| = n`.
3. **Sample** m rows with `p_i = s_i / S`, weight `1 / (m p_i)`, fit weighted least squares to get y*.
""")
code("""
ROUGH_SIZE = 1000

def sensitivities(rng):
    s = np.zeros(n); alphas = []
    for t in range(5):
        idx = rng.choice(n, ROUGH_SIZE, replace=False)
        xt = solve(A[idx], b[idx])
        f = (A @ xt - b) ** 2
        Ft = f.sum()
        alphas.append(Ft / opt)
        s = np.maximum(s, f / Ft + 1.0 / n)
    return s, alphas

def build_coreset(m, rng, s):
    p = s / s.sum()
    idx = rng.choice(n, m, replace=True, p=p)
    return A[idx], b[idx], 1.0 / (m * p[idx])
""")

md("## 5. Run everything: 6 sizes x 5 repetitions x 5 methods")
code("""
BUILD = {"uniform": build_uniform, "length-squared": build_length_squared,
         "gaussian sketch": build_gaussian, "sparse sketch": build_sparse}
records, sens_runs = [], []

for m in SIZES:
    for r in range(REPS):
        for meth in METHODS:
            rng = np.random.default_rng(1000 * r + m)
            t0 = time.perf_counter()
            if meth == "coreset":
                s, alphas = sensitivities(rng)
                SA, Sb, w = build_coreset(m, rng, s)
            else:
                SA, Sb, w = BUILD[meth](m, rng)
            t_build = time.perf_counter() - t0
            t0 = time.perf_counter(); y = solve(SA, Sb, w); t_train = time.perf_counter() - t0
            rec = {"m": m, "rep": r, "method": meth, "t_build": t_build, "t_train": t_train,
                   "test_rmse": rmse(y), "test_r2": r2(y),
                   "gap_train": F(y) / opt - 1,
                   "gap_test": abs(F(y, A_te, b_te) / len(b_te) / (opt / n) - 1),
                   "param_diff": float(np.linalg.norm(y - x_star) / np.linalg.norm(x_star))}
            if meth == "coreset":
                rec["alpha_max"] = max(alphas); rec["S_total"] = float(s.sum())
                if r == 0 and m == SIZES[0]:
                    sens_runs.append(s.copy())
            records.append(rec)
    print(f"m = {m:>6,} done")

runs = pd.DataFrame(records)
runs["t_total"] = runs["t_build"] + runs["t_train"]
runs.to_csv(OUT / "runs.csv", index=False)
med = runs.groupby(["method", "m"]).median(numeric_only=True).drop(columns="rep")
lo = runs.groupby(["method", "m"]).min(numeric_only=True)
hi = runs.groupby(["method", "m"]).max(numeric_only=True)
med.round(5).to_csv(OUT / "medians.csv")
med[["test_rmse", "test_r2", "t_build", "t_train", "gap_train", "gap_test", "param_diff"]].round(4)
""")

md("## 6. Plots")
code("""
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
COLORS = {"uniform": "#7f7f7f", "length-squared": "#1f77b4", "gaussian sketch": "#9467bd",
          "sparse sketch": "#2ca02c", "coreset": "#d62728"}
MARK = {"uniform": "o", "length-squared": "s", "gaussian sketch": "^", "sparse sketch": "D", "coreset": "v"}

def save(fig, name):
    fig.savefig(FIG / f"{name}.pdf", bbox_inches="tight", metadata={"CreationDate": None})
    fig.savefig(FIG / f"{name}.png", dpi=200, bbox_inches="tight")
    plt.show()

def curve(ax, meth, col, label=None):
    y, l, h = med.loc[meth][col], lo.loc[meth][col], hi.loc[meth][col]
    ax.errorbar(y.index, y, yerr=[y - l, h - y], marker=MARK[meth], color=COLORS[meth],
                capsize=3, lw=1.6, ms=5, label=label or meth)
""")
code("""
fig, ax = plt.subplots(figsize=(7, 4.3))
for meth in METHODS:
    curve(ax, meth, "test_rmse")
ax.axhline(rmse(x_star), color="black", ls="--", lw=1.2, label=f"full model ({rmse(x_star):.4f})")
ax.set_xscale("log"); ax.set_xlabel("rows kept, m (log scale)"); ax.set_ylabel("test RMSE")
ax.set_ylim(rmse(x_star) - 0.01, float(hi["test_rmse"].max()) + 0.01)
ax.legend(frameon=False, fontsize=9); ax.set_title("Plot 1: test RMSE vs summary size (median, min-max bars, 5 runs)")
save(fig, "plot1_rmse_vs_m")
""")
code("""
fig, ax = plt.subplots(figsize=(7, 4.3))
ax.axhline(T_full, color="black", ls="--", lw=1.2, label=f"T_full ({T_full:.2f} s)")
for meth in ["length-squared", "coreset", "sparse sketch", "gaussian sketch"]:
    ax.plot(med.loc[meth].index, med.loc[meth]["t_total"], marker=MARK[meth], color=COLORS[meth], label=f"{meth}: T_build + T_train")
ax.plot(med.loc["length-squared"].index, med.loc["length-squared"]["t_train"], marker="s", ls=":", color=COLORS["length-squared"],
        label="length-squared: T_train only")
ax.plot(med.loc["uniform"].index, med.loc["uniform"]["t_total"], marker="o", color=COLORS["uniform"], label="uniform: T_build + T_train")
ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlabel("rows kept, m (log scale)"); ax.set_ylabel("seconds (log scale)")
ax.legend(frameon=False, fontsize=8); ax.set_title("Plot 2: time vs summary size (median of 5 runs)")
save(fig, "plot2_time_vs_m")

speed = (T_full / med["t_total"]).unstack(0).round(1)
speed.to_csv(OUT / "speedup.csv")
speed
""")
code("""
s0 = sens_runs[0]; S0 = s0.sum()
q = s0 / S0
sens_stats = pd.Series({"total sensitivity S": S0, "n": n, "S / n": S0 / n,
                        "min s_i/S": q.min(), "median s_i/S": np.median(q), "max s_i/S": q.max(),
                        "max / median": q.max() / np.median(q),
                        "share of S in top 1% of rows": np.sort(q)[::-1][: n // 100].sum(),
                        "worst alpha (median over runs)": runs.loc[runs.method == "coreset", "alpha_max"].median(),
                        "worst alpha (max over runs)": runs.loc[runs.method == "coreset", "alpha_max"].max()})
sens_stats.to_csv(OUT / "sensitivity_stats.csv", header=["value"])
print(sens_stats.to_string())

fig, ax = plt.subplots(figsize=(7, 4))
bins = np.logspace(np.log10(q.min()), np.log10(q.max()), 60)
ax.hist(q, bins=bins, color=COLORS["coreset"], alpha=0.85)
ax.axvline(1 / n, color="black", ls="--", lw=1.2, label="uniform, 1/n")
ax.set_xscale("log"); ax.set_yscale("log"); ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter()); ax.set_xlabel("s_i / S (log scale)"); ax.set_ylabel("rows (log scale)")
ax.legend(frameon=False); ax.set_title(f"Sensitivity scores s_i / S, one repetition (S = {S0:.2f}, n = {n:,})")
save(fig, "sensitivity_hist")
""")
code("""
def loglog_slope(meth, col):
    y = med.loc[meth][col]
    return float(np.polyfit(np.log(y.index), np.log(y.to_numpy()), 1)[0])

base_test_gap = abs(F(x_star, A_te, b_te) / len(b_te) / (opt / n) - 1)
for col, name, title, extra in [
    ("gap_train", "plot3_gap_train", "Plot 3: gap on training set, F(P,y*)/opt - 1", None),
    ("gap_test", "plot4_gap_test", "Plot 4: gap on test set, |F(P_test,y*)/F(P,x*) - 1| (per row)", base_test_gap),
    ("param_diff", "plot5_param_diff", "Plot 5: ||y* - x*|| / ||x*||", None),
]:
    fig, ax = plt.subplots(figsize=(7, 4.2))
    for meth in ["coreset", "uniform"]:
        curve(ax, meth, col, label=f"{meth} (slope {loglog_slope(meth, col):.2f})" if col != "gap_test" else meth)
    if extra is not None:
        ax.axhline(extra, color="black", ls="--", lw=1.2, label=f"full model x* ({extra:.4f})")
    ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlabel("coreset size m (log scale)"); ax.set_ylabel(col.replace("_", " ") + " (log scale)")
    ax.legend(frameon=False, fontsize=9); ax.set_title(title, fontsize=10)
    save(fig, name)

slopes = pd.DataFrame({meth: {"plot 3 gap_train": loglog_slope(meth, "gap_train"),
                              "plot 5 param_diff": loglog_slope(meth, "param_diff")} for meth in ["coreset", "uniform"]}).round(3)
slopes.to_csv(OUT / "slopes.csv")
slopes
""")

md("## 7. Conclusion numbers")
code("""
full_rmse, full_r2 = rmse(x_star), r2(x_star)
summary = med[["test_rmse", "test_r2", "t_total", "gap_train", "param_diff"]].copy()
summary["rmse_change_%"] = (summary["test_rmse"] / full_rmse - 1) * 100
summary["r2_change"] = summary["test_r2"] - full_r2
summary["speedup"] = T_full / summary["t_total"]
summary["time_saved_s"] = T_full - summary["t_total"]

# smallest m where the method's median test RMSE is within 1% of the full model
pick = {}
for meth in METHODS:
    ok = summary.loc[meth][summary.loc[meth]["rmse_change_%"] <= 1.0]
    pick[meth] = int(ok.index.min()) if len(ok) else None
print("smallest m with test RMSE within 1% of full:", pick)

M_CHOSEN = 5000
at = summary.xs(M_CHOSEN, level="m").round(4)
at.to_csv(OUT / f"summary_m{M_CHOSEN}.csv")
gap_ratio = (summary.xs("uniform", level="method")["gap_train"] / summary.xs("coreset", level="method")["gap_train"]).round(2)
rmse_excess = ((summary["test_rmse"] - full_rmse).unstack(0))
print("uniform gap / coreset gap on training, by m:", gap_ratio.to_dict())
print("\\nexcess test RMSE over the full model, by method:")
print(rmse_excess.round(4).to_string())
json.dump({"T_full": T_full, "opt": opt, "full_rmse": full_rmse, "full_r2": full_r2, "n": n, "d": d,
           "n_test": int(len(b_te)), "lam_best": lam_best, "k_best": k_best, "pick_within_1pct": pick,
           "m_chosen": M_CHOSEN, "base_test_gap": base_test_gap}, open(OUT / "key_numbers.json", "w"), indent=2)
at
""")

nb = nbf.v4.new_notebook(); nb["cells"] = cells
nb["metadata"]["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
nbf.write(nb, "endterm.ipynb")
print("wrote endterm.ipynb with", len(cells), "cells")
