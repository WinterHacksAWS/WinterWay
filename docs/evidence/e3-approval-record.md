# E3 decision record and approval checklist

**Status: approved by the Project Owner on 18 December 2026 (A1 to A8 below;
A6 left the stage 3 and 5–8 readings unconfirmed).** Section 1 is in
`docs/decisions.md` word for word, the release is installed as
`config/c1_ruleset.json`, and S1 to S5 are reported in `m3-exit-report.md`.

## 1. Exact text of exception E3

> ### E3. M3 closed with a stated scope exception (18 December 2026)
>
> **Departs from** PRD §16.2, M3 exit: "Connect the approved rules, C1, C2
> and C3. Check coverage boundaries, R05 data, tier distances, JRM, R16 and
> traces. Test at least one genuine end-to-end trip."
>
> **Decision.** M3 is recorded as **closed with an approved scope exception**,
> not as compliant with the PRD. It is closed when every item in "Closure
> evidence" below exists and has been reviewed by the owner.
>
> **Rationale.** Under D1 no exposure rule can be approved: published criteria
> use road-surface measurements WinterWay does not have, ten free winters of
> data contain no road outcomes, and public NH-5 closure records are too few
> and unofficial to calibrate anything. Holding M3 open indefinitely would
> stop the MVP; closing it as compliant would be untrue. This exception
> closes the engineering milestone while keeping every exposure gap visible.
>
> **What "approved rules connected" means under E3.** The owner-approved
> `EXPOSURE_NOT_ASSESSED` release (exception E2) is the packaged rules file,
> approved by its exact SHA-256:
> `1fc9406677325baed0b5258da91138c2e81bd557b0a4dbe473cd79d4a3155869`.
> It holds no rule. Every exposure classification stays `UNKNOWN`; no
> numerical threshold or alternative classification is introduced.
>
> **Requirements not satisfied, deferred until approved exposure rules and
> supporting evidence exist:** R05 (day outlook), R06 (exposure rules), R09
> (initial delays and JRM), R16 (stay comparison and overrun test), and
> real-data tier distances (§5.3). Also not satisfied: R14 (historical replay
> demo), because the replay cannot be accepted without approved rules (§6.4).
> None of these may be reported as met.
>
> **Satisfied under E3:** C1 connected (returns `UNKNOWN`), C2 timing, C3
> official access logic, coverage boundaries, traces, one genuine LIVE trip,
> the internal LIVE check (stage 11).
>
> **Constraints.** The public release gate stays closed until M4 implements
> and tests the prominent frontend disclosure (E2 condition 5). Historical
> replay is excluded from M3 and stays `CANDIDATE`; `REPLAY_UNAVAILABLE`
> stays. The Master PRD is unchanged.
>
> **Closure evidence.**
> 1. Release record: the file above packaged as `config/c1_ruleset.json`, its
>    hash in `config/approved_rulesets.json`, the loader accepting it, the gate
>    closed.
> 2. Stage 11 report `docs/evidence/m3-stage11-live-check.json`: one real
>    forecast fetched and stored with its raw answer (closes audit finding
>    L10); freshness `FRESH` when checked and `STALE` beyond the approved
>    limits; coverage window; a past departure refused; a departure outside
>    coverage refused.
> 3. Genuine LIVE trip report `docs/evidence/m3-genuine-live-trip.json`: real
>    route, terrain and forecast through the private path with the approved
>    release; schema-valid; every segment `UNKNOWN`, status
>    `INSUFFICIENT_DATA`, withheld fields null, disclosure present.
> 4. Determinism: the same trip run twice, and once on a clean copy of the
>    repository files, gives identical plan, comparison and trace IDs.
> 5. Hand-check: for one segment, entry, passage and exit times recomputed by
>    hand from its chainage at 28 km/h, and the forecast values in its trace
>    matched against the stored raw provider answer.
> 6. M3 exit report with this scope exception and the deferred requirements.
>
> **Reopening.** If exposure rules are later approved under PRD §7.1, R05,
> R06, R09, R16 and tier distances are tested on real data and this exception
> is withdrawn for them.

## 2. Release record (condition 4)

Exact file proposed for `config/c1_ruleset.json`:
now installed as `config/c1_ruleset.json` (the candidate copy was removed after its bytes were verified identical), 861 bytes, LF line
endings, SHA-256
`1fc9406677325baed0b5258da91138c2e81bd557b0a4dbe473cd79d4a3155869`.
Checked: the loader accepts it as `EXPOSURE_NOT_ASSESSED`, publishable, with
no rule, version `winterway-c1-exposure-not-assessed-1fc940667732`.

Its approval block reads `"approved_by": "Project Owner"`,
`"approved_utc": "2026-12-18"`. If you approve on a later date, the date
changes and so does the hash; I would show you the new hash before using it.

`config/approved_rulesets.json` would become:

```json
{
  "notes": "SHA-256 of each rules file the owner has approved (PRD 7.1). Owner exceptions E2 and E3.",
  "approved_sha256": ["1fc9406677325baed0b5258da91138c2e81bd557b0a4dbe473cd79d4a3155869"],
  "records": [
    {"sha256": "1fc9406677325baed0b5258da91138c2e81bd557b0a4dbe473cd79d4a3155869",
     "file": "config/c1_ruleset.json", "release": "EXPOSURE_NOT_ASSESSED",
     "approved_by": "Project Owner", "approved_on": "2026-12-18",
     "decisions": ["D1", "E2", "E3"], "public": false}
  ]
}
```

The loader reads only `approved_sha256`; `records` is the human-readable
release record. A test will check that every listed hash has a record and
that the packaged file's hash is on the list.

## 3. Effects of packaging the release

- The private path (`load_context`) uses the approved release: everything
  `UNKNOWN`, withheld fields null, notice present. Same output as today's
  draft except the ruleset version and therefore every context ID.
- The public path still refuses: `503 RULES_NOT_PUBLISHABLE` with "not open
  to the public yet", because the gate is closed. Replay still refuses with
  `REPLAY_UNAVAILABLE` even if the gate were open.
- Tests and the package check that today assert "the packaged rules are an
  unpublishable draft" change to "the packaged rules are the approved
  not-assessed release, and the gate is closed".

## 4. Network use in S2 (D13)

Three requests to Open-Meteo, free and keyless: one batch forecast for the
five weather points (`gfs_global`, as configured) and two model-run metadata
files. Nothing else is fetched; no AWS. The raw answer is stored under
`data/live/` (not committed). The existing M2 probe evidence is not
overwritten: stage 11 writes its own report.

## 5. Approval checklist

Please approve or reject each line.

| # | Item | Your answer |
|---|---|---|
| A1 | The E3 text in section 1, word for word | |
| A2 | The release file and its SHA-256 `1fc94066…155869`, approved by "Project Owner" on 2026-12-18 | |
| A3 | The release record format in section 2 | |
| A4 | D13: the three live requests in section 4 | |
| A5 | Replay excluded from M3 and kept `CANDIDATE` (already stated by you) | |
| A6 | The readings recorded at stages 3 and 5–8 in `docs/decisions.md`: confirm, or leave them listed as unconfirmed in the M3 exit report | |
| A7 | Outlook response shape: stays unapproved; R05 deferred under E3 | |
| A8 | Public gate stays closed (already stated by you) | |

## 6. What runs after approval

| Step | Work | Stops only if |
|---|---|---|
| S1 | Copy the approved file byte for byte to `config/c1_ruleset.json`, verify its hash, write `approved_rulesets.json`, add E3 to `docs/decisions.md`, update the tests and the package check for the new packaged state, run all tests | the hash differs |
| S2 | Stage 11: a new `scripts/live_check.py` fetches once, stores the raw answer, and records freshness, coverage, past-departure and out-of-coverage refusals, and the stale case | the provider refuses or returns a bad shape (external) |
| S3 | Genuine LIVE trip through the private path with a departure inside the fresh window; determinism twice and on a clean copy; hand-check of one segment against the raw answer | the forecast goes stale before the run (re-fetch needs your D13 again) |
| S4 | M3 exit report and stage table, CLAUDE.md status left as is unless you approve updating it | — |
| S5 | Linux test run, only if Python 3.13 is already available in WSL or Docker is already running (no new system software is installed); otherwise reported as not done | environment unavailable |

Nothing is committed, pushed or deployed, and the gate is not opened.
