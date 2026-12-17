# QDrone validation review

This is a proposed review process for the drone team. The Python tools run offline and never send commands. A completed review requires a real recording, an independent reference where accuracy is claimed, and a named reviewer. The team can adopt or revise the thresholds before collecting a session.

## Decision record

**Separate sensor quality, estimator accuracy and tracking.** Smoothing consecutive barometer samples can leave a large height bias. A thrust command cannot establish flight. Timestamps expose holes in the recording but cannot identify whether the logger or controller missed a cycle. Each conclusion below requires its own evidence.

| Question | Evidence owner | Review criterion |
|---|---|---|
| Did the two logs capture the same timeline? | Integration | Pair target clocks exactly. Explain gaps and retain the rejected-pair count. |
| Does the filter follow a measured rise? | Estimation | Three ruler markers in one epoch. Inspect both rise and return errors. |
| Did the vehicle follow the reference? | Test lead | Time-synchronized independent poses, commands and estimator in one frame. |
| Did the fallback engage during missing data? | Controls | Inspect the recorded validity and actual fallback state together. Flag a pre-existing fallback separately. |
| What may be shared? | Team lead and lab supervisor | Record review and publication scope. Keep logs and unreleased numbers private. |

These are roles for a future review. No assignment or sign-off is implied. Use the lab's approved procedures for any hardware work. A CSV result does not authorize a flight.

## Run from the repository root

```sh
python3 analysis/validation.py clock saved_data/Stabilizer_QDrone_048378
python3 analysis/validation.py aba height_sessions/SESSION
python3 analysis/tracking.py synchronized.csv
python3 -m unittest discover -s analysis
```

### Paired QUARC recordings

The clock audit uses all samples, including idle intervals. It reports mean logged rate, median period, p99 absolute deviation from that period, longest interval and intervals above 1.5 times the median. A session with a clock reset or unequal timestamps is excluded. The audit lists missing counterpart files among skipped sessions. Count samples with thrust above 4 N only as a command diagnostic.

### Independent height markers

Use the [ruler protocol](../capture_tool/KIEM_CHUNG_DO_CAO.md). Keep one A–B–A cycle per folder. Keep the original marker snapshot fields. The scorer checks that all three pressure references agree. It matches target time and both saved height values against the observer sample in the same epoch and rejects validation-only fixtures. Each marker needs a stationary five-second interval before it, at least five valid points and no gap over 1.25 s including the boundaries. Record the same reference at A twice. The scorer subtracts the ruler height from each window mean. Rise error subtracts the first error from the second, return error subtracts the first from the last. RMSE is over three marker means. This test cannot measure flight tracking or settling.

### Independent tracking reference

Provide a synchronized CSV with metres, seconds, one frame and positive z upward. The first three positions come from an independent reference. Do not use the on-board estimate for those columns.

```csv
t_s,x_m,y_m,z_m,target_x_m,target_y_m,target_z_m,estimate_z_m,sensor_valid,failsafe_active
```

Use binary flags. Keep the original timebase, document reference alignment and include synchronization uncertainty. The scorer weights samples equally. It reports 3D tracking, altitude tracking and height estimation RMSE. A fixed XY target adds horizontal RMS and end-to-start drift. For exactly one altitude step it measures directional overshoot and the first sample after which height stays within 5 cm through the end, requiring at least one second of coverage. Gaps suppress the settling claim. A delay requires an observed inactive flag immediately before the dropout and continuous coverage until the first active sample. A null delay can indicate missing activation, a pre-existing flag, missing prehistory or a sampling gap. Inspect `coverage_gap`, `already_active` and `first_valid_s` before interpreting an interval. A missing recovery leaves `first_valid_s` null. These checks have synthetic test coverage. Independent hardware tracking remains unverified.

## Review form

Copy into a private session record and fill in the evidence before review.

| Field | Entry |
|---|---|
| Session, data digest, model and commit | |
| Test owner, independent reviewer, date | |
| Reference instrument, units, frame and clock uncertainty | |
| Hypothesis and predeclared acceptance limits | |
| Baseline, change, exclusions and failed runs | |
| Largest discrepancy and next discriminating test | |
| Decision, follow-up owner and due date | |
| Lab release approval and exactly which aggregates may be shared | |
