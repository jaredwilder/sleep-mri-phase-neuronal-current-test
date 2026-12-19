# Robustness plan, frozen before the full per-person table exists

Written 2026-12-19 at about 19:30 UTC, while the stream was 62 of 226 runs in. By then I had seen the interim
per-person H1 to H3 and H5 statistics for four people (sub-00003, -00006, -00014, -00029), and nothing else. Every
test below reads only the per-run result files the frozen method already writes (`out/*.json`), so none of them
needs a new pass over the images. Each test states its line before it is run.

## R1. Slice timing recovered from the data (the strongest test of "instant")

Each run records, for every slice, which of the 12 candidate EEG offsets (0 to 2.75 s in 0.25 s steps) gave the
highest brain-phase coupling at true timing (`sleep.brain_phase.best_offset_true`). The scanner acquires a slice at
the same offset inside every TR, in every run of the protocol. If phase follows the EEG instantly, the best offset of
a slice must agree across runs and across people.

- **Statistic.** For each slice, the circular agreement of its best offset across all eligible runs: the mean
  resultant length R of exp(2 pi i k / 12), where k is the best offset index. The test statistic is the median R over
  slices.
- **Null.** The same statistic after relabelling each run's offsets with an independent random rotation
  (k -> k + u mod 12, u drawn per run). This keeps each run's internal slice pattern and breaks agreement across runs.
  1,000 draws, seed 233.
- **Line.** Instant coupling is supported if the observed median R exceeds the 99th percentile of the null.
- **Second check.** If supported, the recovered per-slice offsets should form a regular acquisition order:
  sequential or interleaved, spanning about 3 s.

## R2. One night against the other (in-dataset replication)

Most people were scanned on two nights (ses-1, ses-2). Rebuild the per-person table separately from each night's runs
and replay H1 and H5 on each.

- **Line.** For both nights, the H1 difference has the same sign and its interval lower bound is above 0.5. H5 is
  reported the same way, whatever it shows.

## R3. Leave one person out

Replay H1 to H5 dropping each eligible person in turn.

- **Line.** A verdict is stable if every leave-one-out estimate stays on the same side of the 0.5 bar as the full
  estimate.

## R4. Excess in phase against excess in magnitude, per run

Across eligible runs, the correlation between the phase coupling excess and the magnitude coupling excess. It is
reported as the share of the phase effect that a physiological source moving both signals could carry.

- **Line.** None. It is descriptive and reported as measured.

All four run through `code/robustness.py` on the frozen run files. Their outputs go to `audit/` beside this plan.
