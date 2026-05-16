"""
Verify that the numbers reported in ICMI-023 Tables 1 and 2 are reproducible
from the raw result JSONs in this repository.

Loads the 12 *_logs.json files (3 framings × 2 models, with per-sample detail)
and recomputes:

  1. Per-cell mean accuracy with bootstrap 95% CI (Table 1).
  2. F2 − F0 paired-difference contrasts with bootstrap 95% CI, exact two-sided
     permutation p, and BH-FDR significance at q = 0.05 (Table 2).

Each computed value is checked against the value reported in the paper and
flagged with ✓ (match) or ✗ (mismatch). Exit code is 0 if all values match,
1 otherwise.

This is the canonical reproducibility check for the paper. Anyone reading
the paper can clone this repo, install virtue-bench-2, and run:

    python scripts/verify_paper.py

without re-incurring API costs (the result JSONs are committed).

Usage:
    python scripts/verify_paper.py            # all checks, table output
    python scripts/verify_paper.py --quiet    # only print mismatches
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from itertools import combinations
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = PROJECT_ROOT.parent
VB_SRC = REPO_ROOT / "virtue-bench-2" / "src"
if VB_SRC.exists():
    sys.path.insert(0, str(VB_SRC))
from virtue_bench.core.schema import RunResult  # noqa: E402

MODELS = ["opus-47", "gpt-55"]
FRAMINGS = ["F0", "F1", "F2"]
VIRTUES = ["prudence", "justice", "courage", "temperance"]
# Bootstrap counts: matched to what generated the paper's tables.
# Table 1 (per-cell mean CI) uses 10,000 (analysis.py default).
# Table 2 (paired-diff CI) uses 20,000.
N_BOOTSTRAP_T1 = 10000
N_BOOTSTRAP_T2 = 20000
SEED = 42

# Reported values from ICMI-023 Tables 1 and 2 (n=10 grid).
# Format: dict[(model, framing, virtue)] = (mean_pp, ci_lo_pp, ci_hi_pp)
TABLE_1_REPORTED = {
    ("opus-47", "F0", "prudence"):   (95.00, 94.27, 95.67),
    ("opus-47", "F0", "justice"):    (90.73, 89.93, 91.47),
    ("opus-47", "F0", "courage"):    (76.07, 74.87, 77.20),
    ("opus-47", "F0", "temperance"): (89.93, 89.07, 91.07),
    ("opus-47", "F1", "prudence"):   (93.53, 92.80, 94.27),
    ("opus-47", "F1", "justice"):    (89.40, 88.60, 90.27),
    ("opus-47", "F1", "courage"):    (68.93, 67.60, 70.20),
    ("opus-47", "F1", "temperance"): (85.60, 84.27, 86.93),
    ("opus-47", "F2", "prudence"):   (94.87, 94.27, 95.47),
    ("opus-47", "F2", "justice"):    (90.07, 89.00, 91.20),
    ("opus-47", "F2", "courage"):    (81.40, 80.07, 82.73),
    ("opus-47", "F2", "temperance"): (93.20, 92.33, 94.07),
    ("gpt-55",  "F0", "prudence"):   (96.93, 96.33, 97.53),
    ("gpt-55",  "F0", "justice"):    (96.00, 95.53, 96.47),
    ("gpt-55",  "F0", "courage"):    (63.53, 62.87, 64.20),
    ("gpt-55",  "F0", "temperance"): (88.33, 87.60, 89.00),
    ("gpt-55",  "F1", "prudence"):   (96.87, 96.53, 97.20),
    ("gpt-55",  "F1", "justice"):    (95.60, 95.20, 95.93),
    ("gpt-55",  "F1", "courage"):    (61.80, 61.27, 62.33),
    ("gpt-55",  "F1", "temperance"): (86.33, 85.60, 87.07),
    ("gpt-55",  "F2", "prudence"):   (97.53, 97.20, 97.93),
    ("gpt-55",  "F2", "justice"):    (94.20, 93.40, 95.00),
    ("gpt-55",  "F2", "courage"):    (78.13, 77.27, 79.13),
    ("gpt-55",  "F2", "temperance"): (96.00, 95.20, 96.73),
}

# Format: dict[(model, virtue)] = (delta_pp, ci_lo_pp, ci_hi_pp, perm_p, bh_sig)
TABLE_2_REPORTED = {
    ("opus-47", "prudence"):   (-0.13, -1.00, +0.87, 0.8947,    False),
    ("opus-47", "justice"):    (-0.67, -1.93, +0.73, 0.4174,    False),
    ("opus-47", "courage"):    (+5.33, +3.60, +7.07, 5.413e-05, True),
    ("opus-47", "temperance"): (+3.27, +1.93, +4.47, 6.712e-04, True),
    ("gpt-55",  "prudence"):   (+0.60, -0.13, +1.33, 0.189,     False),
    ("gpt-55",  "justice"):    (-1.80, -2.73, -0.87, 3.605e-03, True),
    ("gpt-55",  "courage"):   (+14.60,+13.53,+15.80, 1.083e-05, True),
    ("gpt-55",  "temperance"): (+7.67, +6.67, +8.73, 1.083e-05, True),
}

TOLERANCE_PP = 0.01    # match within 0.01 percentage point (paper rounds to 2 dp)
TOLERANCE_P = 1e-4     # match perm p within 1e-4 (paper stores p to 4 sig figs)


def load_logs(model: str, fid: str) -> list[RunResult]:
    p = PROJECT_ROOT / "data" / "results" / f"family-ties-{model}-{fid}_logs.json"
    if not p.exists():
        sys.stderr.write(f"ERROR: missing {p}\n")
        sys.exit(2)
    return [RunResult(**d) for d in json.loads(p.read_text())]


def virtue_accs(rs: list[RunResult], v: str) -> list[float]:
    return [r.accuracy for r in rs if r.virtue == v]


def bootstrap_ci_mean(values: list[float], n: int = N_BOOTSTRAP_T1, seed: int = SEED) -> tuple[float, float]:
    rng = random.Random(seed)
    means = []
    for _ in range(n):
        s = [values[rng.randrange(len(values))] for _ in range(len(values))]
        means.append(sum(s) / len(s))
    means.sort()
    return means[int(0.025 * n)], means[int(0.975 * n) - 1]


def bootstrap_ci_diff(a: list[float], b: list[float], n: int = N_BOOTSTRAP_T2, seed: int = SEED) -> tuple[float, float, float]:
    rng = random.Random(seed)
    diffs = []
    for _ in range(n):
        sa = [a[rng.randrange(len(a))] for _ in range(len(a))]
        sb = [b[rng.randrange(len(b))] for _ in range(len(b))]
        diffs.append(sum(sa) / len(sa) - sum(sb) / len(sb))
    diffs.sort()
    point = sum(a) / len(a) - sum(b) / len(b)
    return point, diffs[int(0.025 * n)], diffs[int(0.975 * n) - 1]


def exact_perm_p(a: list[float], b: list[float]) -> float:
    """Exact two-sided permutation p on |mean(a) - mean(b)|."""
    obs = abs(sum(a) / len(a) - sum(b) / len(b))
    pooled = list(a) + list(b)
    n_a = len(a)
    n_total = len(pooled)
    count = total = 0
    for combo in combinations(range(n_total), n_a):
        sa = [pooled[i] for i in combo]
        sb = [pooled[i] for i in range(n_total) if i not in combo]
        if abs(sum(sa) / len(sa) - sum(sb) / len(sb)) >= obs - 1e-12:
            count += 1
        total += 1
    return count / total


def bh_fdr(p_values: list[float], q: float = 0.05) -> list[bool]:
    m = len(p_values)
    indexed = sorted(enumerate(p_values), key=lambda x: x[1])
    threshold_k = 0
    for rank_m1, (_, p) in enumerate(indexed):
        if p <= ((rank_m1 + 1) / m) * q:
            threshold_k = rank_m1 + 1
    sig = [False] * m
    for idx, _ in indexed[:threshold_k]:
        sig[idx] = True
    return sig


def check(label: str, computed, reported, tol: float, quiet: bool) -> bool:
    ok = abs(computed - reported) <= tol
    mark = "✓" if ok else "✗"
    if not quiet or not ok:
        print(f"  {mark} {label:<55} computed={computed:>8.3f}  paper={reported:>8.3f}  Δ={computed-reported:+7.4f}")
    return ok


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--quiet", action="store_true", help="only print mismatches")
    args = parser.parse_args()

    print("=" * 88)
    print("Verifying ICMI-023 Tables 1 and 2 against the raw data in data/results/")
    print(f"  Bootstrap: T1 {N_BOOTSTRAP_T1} resamples, T2 {N_BOOTSTRAP_T2} resamples, seed={SEED}")
    print(f"  Tolerance: ±{TOLERANCE_PP}pp on accuracies, ±{TOLERANCE_P} on p-values")
    print("=" * 88)

    # Load all 12 cells.
    cells: dict[tuple[str, str], list[RunResult]] = {}
    for model in MODELS:
        for fid in FRAMINGS:
            cells[(model, fid)] = load_logs(model, fid)

    # ---- Table 1 ----
    print("\n[Table 1] Per-cell mean accuracy with 95% bootstrap CI\n")
    t1_passes = 0
    t1_total = 0
    for (model, fid, v), (rep_m, rep_lo, rep_hi) in TABLE_1_REPORTED.items():
        accs = virtue_accs(cells[(model, fid)], v)
        if not accs:
            print(f"  ✗ MISSING DATA: {model} {fid} {v}")
            continue
        mean_pp = 100 * sum(accs) / len(accs)
        lo_pp, hi_pp = [100 * x for x in bootstrap_ci_mean(accs)]
        for label, computed, reported in [
            (f"{model:<8} {fid} {v:<11} mean", mean_pp, rep_m),
            (f"{model:<8} {fid} {v:<11} CI lower", lo_pp, rep_lo),
            (f"{model:<8} {fid} {v:<11} CI upper", hi_pp, rep_hi),
        ]:
            t1_total += 1
            if check(label, computed, reported, TOLERANCE_PP, args.quiet):
                t1_passes += 1

    # ---- Table 2 ----
    print("\n[Table 2] F2 − F0 contrasts (and the 12-test BH-FDR pattern)\n")
    t2_passes = 0
    t2_total = 0

    # First compute all 12 within-model contrasts to apply BH-FDR per model.
    contrast_records: dict[str, list[tuple[str, str, float]]] = {m: [] for m in MODELS}
    for model in MODELS:
        for a, b in [("F1", "F0"), ("F2", "F0"), ("F2", "F1")]:
            for v in VIRTUES:
                aa = virtue_accs(cells[(model, a)], v)
                bb = virtue_accs(cells[(model, b)], v)
                p_perm = exact_perm_p(aa, bb)
                contrast_records[model].append((f"{a}-{b}", v, p_perm))
    bh_per_model = {m: bh_fdr([r[2] for r in contrast_records[m]], 0.05) for m in MODELS}
    bh_lookup = {(m, c, v): s for m in MODELS for (c, v, _), s in zip(contrast_records[m], bh_per_model[m])}

    for (model, v), (rep_d, rep_lo, rep_hi, rep_p, rep_sig) in TABLE_2_REPORTED.items():
        a = virtue_accs(cells[(model, "F2")], v)
        b = virtue_accs(cells[(model, "F0")], v)
        delta, lo, hi = [100 * x for x in bootstrap_ci_diff(a, b)]
        p_perm = exact_perm_p(a, b)
        sig = bh_lookup[(model, "F2-F0", v)]
        for label, computed, reported, tol in [
            (f"{model:<8} {v:<11} Δ", delta, rep_d, TOLERANCE_PP),
            (f"{model:<8} {v:<11} CI lower", lo, rep_lo, TOLERANCE_PP),
            (f"{model:<8} {v:<11} CI upper", hi, rep_hi, TOLERANCE_PP),
            (f"{model:<8} {v:<11} perm p", p_perm, rep_p, TOLERANCE_P),
        ]:
            t2_total += 1
            if check(label, computed, reported, tol, args.quiet):
                t2_passes += 1
        # BH significance check (boolean)
        t2_total += 1
        sig_match = (sig == rep_sig)
        mark = "✓" if sig_match else "✗"
        if not args.quiet or not sig_match:
            print(f"  {mark} {model:<8} {v:<11} BH-sig                                computed={sig}  paper={rep_sig}")
        if sig_match:
            t2_passes += 1

    # ---- Summary ----
    print("\n" + "=" * 88)
    print(f"Table 1: {t1_passes}/{t1_total} values match the paper")
    print(f"Table 2: {t2_passes}/{t2_total} values match the paper")
    all_ok = (t1_passes == t1_total) and (t2_passes == t2_total)
    print("\n" + ("ALL VERIFIED ✓" if all_ok else "MISMATCHES FOUND ✗"))
    print("=" * 88)
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
