# scripts/legacy/

Archived one-off orchestration scripts. Not used to reproduce the paper — see `../run_grid.sh` for the canonical reproducer.

- **`launch_n10_kant.sh`** — the actual script used to run the canonical n=10 grid on the Kant orchestration host (Mac Mini M4). Sources API keys from a sibling project's `.env`, uses `virtue-bench-2`'s installed venv, and copies result JSONs into `data/results/`. Kept here for provenance; `run_grid.sh` reproduces the same grid from any host with the two API keys in env.
- **`launch_f5_kant.sh`** — earlier n=5 grid launcher, used during the pilot phase before bumping to n=10. Outputs landed in `data/results/legacy/n5-grid/`.
