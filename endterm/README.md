# End-term: scalable least squares on NUFORC reporting delays

CSE558 Data Science, Monsoon 2026, IIIT-Delhi. End-term project (scalable training).

**Problem.** Predict how long after a sighting a report is filed, `y = log(1 + delay in days)`, from what the report
says about the sighting (when, where, what shape, how long). We fit least squares on the full training set, then ask
how few rows give the same model and how much time that saves.

The presentation is [`slides/endterm_presentation.pptx`](slides/endterm_presentation.pptx), 9 slides.

## Methods, all from the course lectures

| Piece | Lecture |
|---|---|
| Least squares = MLE under Gaussian noise; ridge = MAP with a Gaussian prior | L9, L10 |
| Principal-component regression on the top-k right singular vectors | L20 |
| Length-squared row sampling, reweighted by 1/(m p_i) | L21 |
| Gaussian sketch-and-solve, N(0, 1/m) entries | L18, L19, L22 |
| Sparse sketch, one nonzero per column (hashing with random signs, as in Count-Min) | L13, L15, L16, L22 |
| Uniform sampling (baseline) and the sensitivity coreset | end-term guidelines |

## Setup

| Item | Value |
|---|---|
| Rows used | 138,601 of the 141,247 cleaned reports: people's reports with a valid date and a reporting delay of at least -1 day |
| Features | 107 after one-hot encoding, so 138,601 x 107 = 14.8M cells |
| Split | the midterm 80/20 split, seed 42, never redrawn: 110,920 training rows (exploration set) and 27,681 test rows (confirmation set) |
| Reduction | rows only; all 108 columns (107 features + intercept) are kept |
| Summary sizes | 500, 1,000, 2,000, 5,000, 10,000 and 20,000 rows |
| Repetitions | 5 per size and method, with new seeds; medians are reported |
| Tuning | ridge λ and PCR k chosen on a 20% validation slice of the training set; the test set is only scored |

## Results (median of 5 runs)

Full least squares: test RMSE 2.1135, test R² 0.478. The full fit takes about 1.0 s with `numpy.linalg.lstsq`.

At m = 5,000 rows (4.5% of the training set):

| Method | Test RMSE | Training gap | Speed-up over the full fit |
|---|---|---|---|
| uniform | 2.1345 | 1.92% | ~38x |
| length-squared | 2.1332 | 1.75% | ~33x |
| sparse sketch | 2.1374 | 2.19% | ~19x |
| Gaussian sketch | 2.1362 | 2.32% | 0.12x (slower than the full fit) |
| **coreset** | **2.1260** | **1.22%** | ~10x |

- **Coreset vs uniform.** The training gap is 1.2 to 1.6 times smaller at every size. At m = 5,000 the coreset's
  extra test RMSE over the full model is 41% smaller than uniform's (0.0125 against 0.0210).
- **Slopes (log-log).** The training gap falls with slope -1.14 and the parameter difference with slope -0.62. For
  least squares `F(y) - opt = ||A(y - x*)||^2`, so the loss gap is the squared parameter error.
- **Gaussian sketch.** Applying the dense sketch costs m·n·d, which is more than solving the problem. This is L22's
  rule that a sketch must cost less to apply than the problem costs to solve.

Times are wall-clock on one laptop and change slightly from run to run. Everything else is fixed by the seeds.

## Run

Setup and data placement are as in the main [README](../README.md). From this folder:

```
python build_notebook.py                     # writes endterm.ipynb from its cell sources
python -m jupyter nbconvert --to notebook --execute --inplace endterm.ipynb
```

The run takes about 6 minutes; most of it is the dense Gaussian sketch. It rewrites `figures/` and `outputs/`.

To rebuild the slides from those outputs (needs Node.js and the `pptxgenjs` npm package):

```
cd slides
python collect_numbers.py                    # gathers the quoted numbers into numbers.json
node build_deck.js                           # writes endterm_presentation.pptx
```

`build_deck.js` also calls a theme helper named by the `APPLY_THEME` environment variable. Without it, the slides
use PowerPoint's default theme colours. Every number on the slides comes from `outputs/`, none is typed in by hand.

## Files

| Path | Contents |
|---|---|
| `prepare.py` | the midterm cleaning (same steps as `../notebook.ipynb`), as one function `load_clean()` |
| `build_notebook.py` | source of `endterm.ipynb` |
| `endterm.ipynb` | features, models, sampling, sketches, coreset, plots |
| `figures/plot1_rmse_vs_m` | Plot 1: test RMSE against summary size, all methods |
| `figures/plot2_time_vs_m` | Plot 2: T_build + T_train against summary size, with T_full |
| `figures/sensitivity_hist` | histogram of s_i / S on log axes |
| `figures/plot3_gap_train`, `plot4_gap_test`, `plot5_param_diff` | coreset Plots 3 to 5 |
| `outputs/runs.csv` | every run: size, repetition, method, times, metrics |
| `outputs/medians.csv` | medians per method and size |
| `outputs/speedup.csv` | T_full / (T_build + T_train) |
| `outputs/model_comparison.csv` | least squares against ridge, PCR and the mean |
| `outputs/sensitivity_stats.csv` | total sensitivity S, its spread, and the worst α |
| `outputs/row_norms.csv` | how uneven the row lengths are |
| `outputs/slopes.csv` | log-log slopes of Plots 3 and 5 |
| `outputs/summary_m5000.csv` | every metric at the chosen size |
| `slides/` | deck source, collected numbers and the `.pptx` |
