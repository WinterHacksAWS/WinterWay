# Commit hash map: before and after removing AI co-author trailers

Before the first push, the owner removed the `Co-Authored-By: Claude Sonnet 5.5`
and `Co-Authored-By: Claude Opus 5.5` trailer lines from the 17 earlier
commits (`git filter-branch --msg-filter`, backup kept locally). Only those
lines changed: every tree, author, committer and date is identical. Commit
hashes did change, so evidence documents written before the change cite the
old hashes. Use this table to find a cited commit.

The rewrite ran over the whole branch, so the five commits made just before it
(research, D1, E2, E3 and this documentation) also have new hashes: their
content, messages, authors and dates are unchanged, only their parents
changed. No document cites their earlier hashes, and this file cannot list its
own commit's final hash; the complete 22-commit map was written locally by the
verification step and is kept with the backup.

| Old | New | Subject |
|---|---|---|
| `fbd6270` | `16db33d` | Add shared contract and two-segment journey engine (M0, M1) |
| `eaea40f` | `138bd4f` | feat(m2): validate real road, weather and terrain data |
| `c5cefd5` | `aec5722` | fix: remediate pre-M3 audit findings |
| `4bf315a` | `7928e4c` | fix: age official notices at request time, extend expiry rule |
| `cd4223e` | `83d067f` | fix: age open notices on entry to each segment |
| `8155dd1` | `18b3c61` | test: assert the full result when a notice goes stale between segments |
| `f9fe6d5` | `965fbab` | docs: M3 readiness assessment and solar-state reference tests |
| `f420efc` | `7804e48` | feat(m3): apply the D11 contract and fix evidence order |
| `c2de0e7` | `72bea73` | fix(m3): stage 1, protect stored inputs and identities |
| `d7d3390` | `ab67637` | feat(m3): stage 3, forecast times and freshness |
| `e5aa553` | `18b5239` | feat(m3): stage 4, stored terrain around the road |
| `505f682` | `26b6a0e` | feat(m3): stage 5, sun position and terrain shade |
| `a7a8032` | `c46c6a6` | feat(m3): stage 6, C1 rule evaluator without real thresholds |
| `02bf238` | `85360ea` | feat(m3): stage 7, complete official access |
| `4b57e75` | `dbd4737` | feat(m3): stage 8, contexts from stored data and the day outlook |
| `2795b10` | `4ca19e8` | fix(m3): final audit, name disabled rules and isolate shared evidence |
| `d62857d` | `4cd989a` | docs: M3 handoff and the D1 rule worksheet |
