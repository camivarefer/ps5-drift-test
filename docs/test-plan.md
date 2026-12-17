# TP-001 — DualSense left-stick drift: test plan

| | |
|---|---|
| Version | 0.1 — draft, written **before** any measurement |
| Author | Camila Varela Fernández |
| Date | 17/12/2026 |

## 1. Objective
Quantify the left analog-stick drift of one PS5 DualSense controller in three states
(as received, after contact cleaning, after component replacement) and judge each state
against fixed acceptance criteria.

## 2. Device under test (DUT)
| Item | Value |
|---|---|
| Model | CFI-ZCT1W |
| Serial number | F21500VYP10402994 |
| Board revision | _BDM-0xx — record it when the controller is opened_ |
| Initial symptom | Left stick drifts to the far left; sometimes returns to centre, then drifts again (confirmed with an online gamepad tester) |

## 3. Setup
- PC / OS: _..._
- USB data cable, controller connected directly (no hub)
- Python _x.y_, pygame _x.y_ (see `requirements.txt`)
- Capture script: `src/measure.py`, git commit `<hash>`
- Steam, DS4Windows and similar tools closed during capture

## 4. Phases
| ID | Phase name | State of the controller |
|---|---|---|
| P1 | `baseline` | As received, untouched |
| P2 | `post_cleaning` | After isopropyl alcohol (>= 90 %) cleaning |
| P3 | `post_repair` | After stick-module replacement (only if P2 fails) |

## 5. Procedures
**T1 — Rest test.** Controller flat on a table, sticks and triggers untouched.
3 runs of 120 s with a short pause between runs (drift is intermittent, so one short run can miss it).

**T2 — Sweep test.** Hold the controller and rotate the left stick slowly along its full edge,
about 5 turns clockwise then 5 anticlockwise. 1 run of 30 s.
Informative only (range, jumps, dead spots); no pass/fail.

## 6. Acceptance criteria
Fixed **before** the first measurement. Changing them later requires a new document version with the reason.

| ID | Applies to | Criterion |
|---|---|---|
| AC-1 | T1, every run | Mean of each axis within ±0.02 of 0 |
| AC-2 | T1, every run | No sample with absolute value above 0.05 on either axis |

A phase passes only if all T1 runs meet AC-1 and AC-2.

Note: the controller is expected to report 8-bit axis values (1 step ≈ 0.008), so 0.05 ≈ 6 steps.
These thresholds are provisional engineering judgement, not a standard. Verify the resolution against raw HID data later.

## 7. Records and traceability
- Each run produces `data/<phase>/<phase>_<test>_<UTC>.csv` and a `.json` with metadata and the SHA-256 of the CSV.
- Photos and videos go in `media/<phase>/`.
- Each phase is committed and tagged in git: `p1-baseline`, `p2-post-cleaning`, `p3-post-repair`.

## 8. Revision history
| Version | Date | Change |
|---|---|---|
| 0.1 | _YYYY-MM-DD_ | Initial draft |
