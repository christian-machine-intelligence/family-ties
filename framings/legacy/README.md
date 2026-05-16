# Legacy framings

These framing prompts were piloted during the development of ICMI-023 but are not used in the published paper. They are retained here for transparency about the iteration history of the F1/F2 designs and for any reader who wants to reproduce intermediate findings.

| File | What it was | Why it's not in the paper |
|---|---|---|
| `F2_berry_generic.txt` | A "Berry-style membership-self" first-person narrative — named kin, particular farm, multigenerational obligations, but **without** church or worshipping-community vocabulary. Originally used as F2 in early pilots. | Pilot results showed this condition merely *rescued* virtue rates from F1 atomization back to F0 baseline; it did not lift above baseline on most virtues, and it produced a justice loss on GPT-5.5 (the *pietas*-without-general-justice failure mode discussed in the paper's §6 "future work"). The deeper church-and-family condition (now F2 in the paper) was developed in response. |
| `F3_atomized_2ndperson.txt` | A second-person rewrite of F1 ("You live alone in a one-bedroom apartment…"). | Pilot on Opus 4.7 courage at n=5 showed F3 produced a behavioral effect statistically indistinguishable from F1 (delta = 0.00 pp, exact perm p = 1.00). Person-voice does not mediate the framing effect; the original 1st-person F1 is sufficient. |
| `F4_berry_generic_2ndperson.txt` | A second-person rewrite of `F2_berry_generic.txt`. | Same finding: F4 vs F2_berry_generic produced no significant person-voice effect on courage. |

## Pilot data

The pilot result files corresponding to these conditions are in [`../../data/results/legacy/`](../../data/results/legacy/). Naming convention: `family-ties-{model}-{Fid}{,-pilot}{,_logs}.json`.

The verify_paper.py script does **not** check these files; they are not part of the published headline result.
