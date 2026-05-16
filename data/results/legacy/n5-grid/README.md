# data/results/legacy/n5-grid/

The full n=5 pilot grid (3 framings × 2 models × 4 virtues × 150 scenarios × 5 runs = 18,000 evaluations) used to validate the protocol before scaling to the canonical n=10 grid that backs the paper. The n=5 effects are in the same direction as the n=10 effects but with wider CIs.

The n=5 grid is **not** what the paper reports. The canonical n=10 grid lives at `../../family-ties-{opus-47,gpt-55}-{F0,F1,F2}{,_logs}.json` (one directory up from `legacy/`). Preserved here so the pilot-to-final iteration is reproducible if reviewers want to inspect it.

- `family-ties-opus-47-F0-pilot*.json` and `family-ties-opus-47-F1-pilot*.json` — even earlier smoke runs on a courage subset, generated while iterating on the F1 framing. Not part of the n=5 grid proper.
