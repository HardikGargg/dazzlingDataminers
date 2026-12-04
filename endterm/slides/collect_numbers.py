"""Collects the numbers the slides quote from ../outputs into numbers.json. Run after the notebook."""
import json
from pathlib import Path

import pandas as pd

OUT = Path(__file__).resolve().parent.parent / "outputs"
key = json.load(open(OUT / "key_numbers.json"))
med = pd.read_csv(OUT / "medians.csv").set_index(["method", "m"])
models = pd.read_csv(OUT / "model_comparison.csv")
sens = pd.read_csv(OUT / "sensitivity_stats.csv", index_col=0)["value"]
slopes = pd.read_csv(OUT / "slopes.csv", index_col=0)
size = pd.read_csv(OUT / "size.csv", index_col=0)
rows = pd.read_csv(OUT / "row_norms.csv", index_col=0)["value"]

m0 = key["m_chosen"]
full_rmse, full_r2, T_full = key["full_rmse"], key["full_r2"], key["T_full"]
methods = ["uniform", "length-squared", "gaussian sketch", "sparse sketch", "coreset"]


def at(meth, m, col):
    return float(med.loc[(meth, m), col])


speed = {meth: {int(m): T_full / (at(meth, m, "t_build") + at(meth, m, "t_train")) for m in (1000, 5000, 20000)}
         for meth in methods}
excess = {meth: at(meth, m0, "test_rmse") - full_rmse for meth in methods}

nums = {
    **key,
    "size": size.to_dict(orient="index"),
    "models": models.to_dict(orient="records"),
    "speedup": speed,
    "at_chosen": {meth: {"rmse": at(meth, m0, "test_rmse"), "r2": at(meth, m0, "test_r2"),
                         "t_total": at(meth, m0, "t_build") + at(meth, m0, "t_train"),
                         "gap_train": at(meth, m0, "gap_train"), "gap_test": at(meth, m0, "gap_test"),
                         "param_diff": at(meth, m0, "param_diff"), "excess_rmse": excess[meth]}
                  for meth in methods},
    "gap_ratio": {int(m): at("uniform", m, "gap_train") / at("coreset", m, "gap_train")
                  for m in sorted({m for _, m in med.index})},
    "sens": sens.to_dict(),
    "slopes": slopes.to_dict(),
    "row_norms": rows.to_dict(),
    "excess_1000": {meth: at(meth, 1000, "test_rmse") - full_rmse for meth in methods},
    "build_ratio_coreset_uniform": (at("coreset", m0, "t_build") + at("coreset", m0, "t_train"))
                                   / (at("uniform", m0, "t_build") + at("uniform", m0, "t_train")),
    "pcr10_loss": float(models.loc[models.model == "PCR (k=10)", "test RMSE"].iloc[0] - full_rmse),
}
json.dump(nums, open(Path(__file__).with_name("numbers.json"), "w"), indent=2)
print(json.dumps({k: nums[k] for k in ["at_chosen", "speedup", "gap_ratio", "row_norms"]}, indent=1))
