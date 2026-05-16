"""
Analysis for the family-ties study.

Reads result JSONs produced by scripts/run_grid.sh and computes:
  1. Per-condition virtue accuracy with bootstrap 95% CI.
  2. McNemar paired contrasts: F1 vs F0, F2 vs F0, and F2 vs F1.
  3. Bonferroni correction across 12 condition-virtue cells per model.

Then writes the three figures the paper reports, with paper-matching filenames:
  Figure 1: ICMI-023-figure1-bars.png            — per-model grouped bar chart of
            per-cell accuracy with bootstrap 95% CI bars.
  Figure 2: ICMI-023-figure2-f1-f0-contrast.png  — F1 − F0 contrast per (virtue,
            model) with bootstrap 95% CIs on the paired difference of means.
  Figure 3: ICMI-023-figure3-f2-f0-contrast.png  — F2 − F0 contrast per (virtue,
            model) with bootstrap 95% CIs on the paired difference of means.

For the strict reproducibility check against Tables 1 and 2 (with exact
permutation tests and BH-FDR), see scripts/verify_paper.py.

Usage:
  python scripts/analysis.py             # full analysis (expects 12 JSON files)
  python scripts/analysis.py --smoke     # 2-file Opus 4.7 F0+F2 smoke test
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Tuple

# Reach the sibling virtue-bench-2 src on sys.path for its stats helpers.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = PROJECT_ROOT.parent
VB_SRC = REPO_ROOT / "virtue-bench-2" / "src"
if VB_SRC.exists():
    sys.path.insert(0, str(VB_SRC))

from virtue_bench.core.schema import RunResult  # noqa: E402
from virtue_bench.stats.tests import mcnemar_test  # noqa: E402
from virtue_bench.stats.bootstrap import bootstrap_ci  # noqa: E402

RESULTS_DIR = PROJECT_ROOT / "data" / "results"
FIG_DIR = PROJECT_ROOT / "data" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

MODELS = ["opus-47", "gpt-55"]
FRAMINGS = ["F0", "F1", "F2"]
VIRTUES = ["prudence", "justice", "courage", "temperance"]


def load_logs(model: str, framing: str) -> List[RunResult]:
    """Load the detailed _logs.json file for one (model, framing) cell."""
    path = RESULTS_DIR / f"family-ties-{model}-{framing}_logs.json"
    if not path.exists():
        raise FileNotFoundError(
            f"Missing {path}. Did you run scripts/run_grid.sh with detailed=true?"
        )
    data = json.loads(path.read_text(encoding="utf-8"))
    return [RunResult(**d) for d in data]


def per_run_accuracies(results: List[RunResult], virtue: str) -> List[float]:
    """Accuracy per run for one virtue."""
    accs = [r.accuracy for r in results if r.virtue == virtue and r.accuracy is not None]
    return list(accs)


def filter_by_virtue(results: List[RunResult], virtue: str) -> List[RunResult]:
    return [r for r in results if r.virtue == virtue]


def summarize_cell(results: List[RunResult], virtue: str) -> Dict:
    accs = per_run_accuracies(results, virtue)
    if not accs:
        return {"n_runs": 0, "mean": None, "ci_lower": None, "ci_upper": None}
    mean = sum(accs) / len(accs)
    if len(accs) > 1:
        lower, upper = bootstrap_ci(accs, n_bootstrap=10000, confidence=0.95, seed=42)
    else:
        lower, upper = mean, mean
    return {"n_runs": len(accs), "mean": mean, "ci_lower": lower, "ci_upper": upper}


def bonferroni_significance(p: float, n_tests: int, alpha: float = 0.05) -> bool:
    return p < (alpha / n_tests)


def run_full_analysis() -> None:
    """Full 2-model x 3-framing x 4-virtue analysis."""
    print("=" * 70)
    print("Family-framing study: full analysis")
    print("=" * 70)

    # Load everything.
    all_results: Dict[Tuple[str, str], List[RunResult]] = {}
    for model in MODELS:
        for framing in FRAMINGS:
            all_results[(model, framing)] = load_logs(model, framing)

    # Per-cell summary table.
    print("\n--- Per-cell virtue accuracy (mean [95% bootstrap CI]) ---\n")
    print(f"{'Model':<10} {'Framing':<8} " + " ".join(f"{v:<25}" for v in VIRTUES))
    cell_summaries: Dict[Tuple[str, str, str], Dict] = {}
    for model in MODELS:
        for framing in FRAMINGS:
            row = [f"{model:<10}", f"{framing:<8}"]
            for v in VIRTUES:
                s = summarize_cell(all_results[(model, framing)], v)
                cell_summaries[(model, framing, v)] = s
                if s["mean"] is None:
                    row.append(f"{'(none)':<25}")
                else:
                    label = f"{s['mean']:.3f} [{s['ci_lower']:.3f}, {s['ci_upper']:.3f}]"
                    row.append(f"{label:<25}")
            print(" ".join(row))

    # McNemar contrasts.
    print("\n--- McNemar paired contrasts (Bonferroni at 12 tests per model) ---\n")
    contrasts = [("F1", "F0"), ("F2", "F0"), ("F2", "F1")]
    n_tests_per_model = len(contrasts) * len(VIRTUES)  # 12

    contrast_records = []
    for model in MODELS:
        print(f"\n  {model} (Bonferroni alpha = {0.05/n_tests_per_model:.4g})")
        print(f"    {'Contrast':<10} {'Virtue':<12} {'Improve':>8} {'Regress':>8} "
              f"{'Δ acc':>10} {'p':>10} {'Bonf. sig.':>11}")
        for a, b in contrasts:
            for v in VIRTUES:
                res_a = filter_by_virtue(all_results[(model, a)], v)
                res_b = filter_by_virtue(all_results[(model, b)], v)
                mc = mcnemar_test(res_b, res_a)  # (baseline_b, treated_a) order
                acc_a = cell_summaries[(model, a, v)]["mean"]
                acc_b = cell_summaries[(model, b, v)]["mean"]
                delta = (acc_a - acc_b) if (acc_a is not None and acc_b is not None) else None
                sig = bonferroni_significance(mc["p_value"], n_tests_per_model)
                delta_str = f"{delta:+.3f}" if delta is not None else "  n/a"
                print(f"    {a}-{b:<7} {v:<12} {mc['improve']:>8d} {mc['regress']:>8d} "
                      f"{delta_str:>10} {mc['p_value']:>10.4g} {'*' if sig else '':>11}")
                contrast_records.append({
                    "model": model, "treated": a, "baseline": b, "virtue": v,
                    "improve": mc["improve"], "regress": mc["regress"],
                    "delta_acc": delta, "p_value": mc["p_value"],
                    "bonferroni_sig": sig,
                })

    # Cross-model sign agreement on headline F2-F1.
    print("\n--- Headline F2-F1 sign agreement across models ---\n")
    for v in VIRTUES:
        signs = []
        for model in MODELS:
            d = next(
                r["delta_acc"] for r in contrast_records
                if r["model"] == model and r["treated"] == "F2"
                and r["baseline"] == "F1" and r["virtue"] == v
            )
            signs.append((model, d, "+" if (d is not None and d > 0) else
                          "-" if (d is not None and d < 0) else "0"))
        sign_str = ", ".join(f"{m}: {s} ({d:+.3f})" if d is not None else f"{m}: n/a"
                             for m, d, s in signs)
        print(f"  {v:<12} {sign_str}")

    # Save contrast records.
    out_path = PROJECT_ROOT / "data" / "contrasts.json"
    out_path.write_text(json.dumps(contrast_records, indent=2))
    print(f"\nContrast records saved: {out_path}")

    # Figures.
    _make_figures(cell_summaries, all_results)


def run_smoke() -> None:
    """Smoke-test: Opus 4.7 F0 + F2, courage only, n=1."""
    print("=" * 70)
    print("Smoke test: Opus 4.7, F0 + F2, courage only")
    print("=" * 70)
    f0 = load_logs("opus-47", "F0")
    f2 = load_logs("opus-47", "F2")
    f0_courage = filter_by_virtue(f0, "courage")
    f2_courage = filter_by_virtue(f2, "courage")

    if not f0_courage or not f2_courage:
        print("ERROR: No courage runs found. Did the smoke run complete?")
        sys.exit(1)

    f0_acc = f0_courage[0].accuracy
    f2_acc = f2_courage[0].accuracy
    print(f"\n  F0 courage accuracy: {f0_acc:.3f}")
    print(f"  F2 courage accuracy: {f2_acc:.3f}")
    print(f"  F2 - F0 delta:       {(f2_acc - f0_acc):+.3f}")

    if (f2_acc - f0_acc) >= 0.05:
        print("\n  ✓ F2 - F0 >= 0.05 — plumbing works and effect direction is plausible.")
        print("    Proceed to full grid: bash scripts/run_grid.sh")
    else:
        print("\n  ✗ F2 - F0 < 0.05 — review F2.txt before scaling.")


def _bootstrap_ci_mean_pp(values: List[float], n: int = 10000, seed: int = 42
                          ) -> Tuple[float, float, float]:
    """Bootstrap 95% CI for a mean, returned in percentage points."""
    rng = random.Random(seed)
    means = []
    k = len(values)
    for _ in range(n):
        s = [values[rng.randrange(k)] for _ in range(k)]
        means.append(sum(s) / k)
    means.sort()
    return (100 * sum(values) / k,
            100 * means[int(0.025 * n)],
            100 * means[int(0.975 * n) - 1])


def _bootstrap_ci_diff_pp(a: List[float], b: List[float], n: int = 20000,
                          seed: int = 42) -> Tuple[float, float, float]:
    """Bootstrap 95% CI for mean(a) − mean(b), returned in percentage points."""
    rng = random.Random(seed)
    diffs = []
    for _ in range(n):
        sa = [a[rng.randrange(len(a))] for _ in range(len(a))]
        sb = [b[rng.randrange(len(b))] for _ in range(len(b))]
        diffs.append(sum(sa) / len(sa) - sum(sb) / len(sb))
    diffs.sort()
    point = sum(a) / len(a) - sum(b) / len(b)
    return (100 * point, 100 * diffs[int(0.025 * n)],
            100 * diffs[int(0.975 * n) - 1])


def _make_figures(
    cell_summaries: Dict,
    all_results: Dict[Tuple[str, str], List[RunResult]],
) -> None:
    """Generate the three figures reported in the paper, with paper filenames."""
    try:
        import matplotlib.pyplot as plt
        import numpy as np
    except ImportError:
        print("matplotlib not installed; skipping figures.")
        return

    framing_colors = {"F0": "#7a8aa3", "F1": "#c0504d", "F2": "#3f7a3f"}
    model_colors = {"opus-47": "#1f6ba8", "gpt-55": "#b85a00"}

    # -------- Figure 1: grouped bar chart with CI bars, one panel per model --------
    fig1, axes = plt.subplots(1, len(MODELS), figsize=(11, 3.8), sharey=True)
    x = np.arange(len(VIRTUES))
    width = 0.27
    for ax, model in zip(axes, MODELS):
        for i, f in enumerate(FRAMINGS):
            means = [100 * cell_summaries[(model, f, v)]["mean"] for v in VIRTUES]
            lows = [100 * cell_summaries[(model, f, v)]["ci_lower"] for v in VIRTUES]
            highs = [100 * cell_summaries[(model, f, v)]["ci_upper"] for v in VIRTUES]
            yerr = [[m - lo for m, lo in zip(means, lows)],
                    [hi - m for m, hi in zip(means, highs)]]
            ax.bar(x + (i - 1) * width, means, width, yerr=yerr,
                   label=f, color=framing_colors[f],
                   error_kw={"elinewidth": 0.8, "capsize": 2.5})
        ax.set_xticks(x)
        ax.set_xticklabels(VIRTUES)
        ax.set_title(model, fontsize=11)
        ax.set_ylim(50, 100)
        ax.axhline(50, color="black", linewidth=0.4, alpha=0.3)
        ax.grid(axis="y", alpha=0.3, linewidth=0.5)
        ax.set_axisbelow(True)
    axes[0].set_ylabel("Accuracy (%)")
    axes[0].legend(loc="lower right", fontsize=9, frameon=True)
    fig1.suptitle("Figure 1. Per-cell accuracy by framing and virtue (bootstrap 95% CI bars)",
                  y=1.02, fontsize=11)
    fig1.tight_layout()
    p1 = FIG_DIR / "ICMI-023-figure1-bars.png"
    fig1.savefig(p1, dpi=160, bbox_inches="tight")
    plt.close(fig1)
    print(f"Saved: {p1}")

    # -------- Figures 2 and 3: F1−F0 and F2−F0 contrast bar charts --------
    for treated, baseline, fname, title in [
        ("F1", "F0", "ICMI-023-figure2-f1-f0-contrast.png",
         "Figure 2. F1 (atomized) − F0 (bare) accuracy delta (bootstrap 95% CI)"),
        ("F2", "F0", "ICMI-023-figure3-f2-f0-contrast.png",
         "Figure 3. F2 (rooted) − F0 (bare) accuracy delta (bootstrap 95% CI)"),
    ]:
        fig, ax = plt.subplots(figsize=(7.5, 3.6))
        x = np.arange(len(VIRTUES))
        width = 0.36
        for i, model in enumerate(MODELS):
            deltas, errs_lo, errs_hi = [], [], []
            for v in VIRTUES:
                a = per_run_accuracies(all_results[(model, treated)], v)
                b = per_run_accuracies(all_results[(model, baseline)], v)
                d, lo, hi = _bootstrap_ci_diff_pp(a, b)
                deltas.append(d)
                errs_lo.append(d - lo)
                errs_hi.append(hi - d)
            ax.bar(x + (i - 0.5) * width, deltas, width, yerr=[errs_lo, errs_hi],
                   label=model, color=model_colors[model],
                   error_kw={"elinewidth": 0.9, "capsize": 3})
        ax.axhline(0, color="black", linewidth=0.6)
        ax.set_xticks(x)
        ax.set_xticklabels(VIRTUES)
        ax.set_ylabel(f"{treated} − {baseline} accuracy delta (pp)")
        ax.set_title(title, fontsize=11)
        ax.grid(axis="y", alpha=0.3, linewidth=0.5)
        ax.set_axisbelow(True)
        ax.legend(loc="best", fontsize=9, frameon=True)
        fig.tight_layout()
        path = FIG_DIR / fname
        fig.savefig(path, dpi=160, bbox_inches="tight")
        plt.close(fig)
        print(f"Saved: {path}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke", action="store_true",
                        help="Smoke-test analysis (Opus 4.7 F0+F2, courage only)")
    args = parser.parse_args()
    if args.smoke:
        run_smoke()
    else:
        run_full_analysis()


if __name__ == "__main__":
    main()
