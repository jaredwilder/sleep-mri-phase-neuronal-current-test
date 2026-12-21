# MRI phase follows the EEG in sleep, and 9.5 times more strongly in wake: the slow-wave field reading of conjecture 233 fails its sleep test

An independent, preregistered test of the conjecture
[*Magnetic fields from neuronal currents may directly shift MRI phase during human sleep slow waves*](https://conjectures.claude.com/genome-gazing/233)
(Genome Gazing, conjecture 233).

Jared Wilder, 19 December 2026. Every number here was computed by a deterministic tool on public data, OpenNeuro
ds005127 (NIH "sleep1", CC BY 4.0). The five registered tests were signed (Ed25519) by the OracleHope server on question
[ask_b05da21ce474](https://oraclehope.com/question/ask_b05da21ce474). The signed records are in this repository; the evidence on that
page is open to approved researchers, and access is available on request.

## The result

The conjecture predicts that during non-REM sleep the magnetic field of slow-wave currents shifts the phase of ordinary
fMRI images within a fraction of a second. We registered five tests of that prediction before reading any data and ran
them on all 218 analysable overnight runs (15 people with enough sleep; 497 GB of complex images).

**An EEG-locked MRI phase signal is real in this data, and it behaves like movement.** Four of the five registered
predictions held. The fifth, the one that ties the signal to sleep, failed in all 15 people: the signal is 9.5 times
stronger awake than in deep sleep, it reaches empty space outside the head when awake, and it moves in lockstep with
image magnitude. Those are the signatures of movement.

- **Phase follows the EEG at the moment of acquisition.** In N2/N3 sleep, brain-voxel phase co-varies with the
  0.5 to 2 Hz frontal EEG more than with the same EEG shifted by 30 to 90 s: +52.6 units (95% interval 35.0 to
  71.8), higher in 15 of 15 people.
- **It is stronger in phase than in magnitude** (+27.3, 17.3 to 38.5; 14 of 15), **inside the head than outside it**
  (+49.5, 33.3 to 67.6; 15 of 15), and **at zero delay than 4 s later** (+24.0, 11.6 to 39.9; 13 of 15).
- **It is 9.5 times stronger in wake than in sleep.** In scored wake of the same overnight runs the excess is 500.3
  units against 52.6 in N2/N3 sleep: a paired difference of -447.7 (-553.1 to -347.1), lower in sleep in all 15
  people. Slow waves are a property of deep sleep, so a slow-wave field predicts the opposite.

| Test (registered 18:39 UTC, before any data was read) | People | Difference | 95% interval | Bar | Signed verdict |
|---|---|---|---|---|---|
| H1 phase: true EEG timing vs EEG shifted 30 to 90 s | 15 | **+52.6** | 35.0 to 71.8 | above 0.5 | SUPPORTED |
| H2 phase excess vs magnitude excess | 15 | +27.3 | 17.3 to 38.5 | above 0.5 | SUPPORTED |
| H3 inside the head vs outside the head | 15 | +49.5 | 33.3 to 67.6 | above 0.5 | SUPPORTED |
| H4 N2/N3 sleep vs scored wake | 15 | **-447.7** | -553.1 to -347.1 | above 0.5 | **REFUTED** |
| H5 zero delay vs EEG 4 s earlier | 15 | +24.0 | 11.6 to 39.9 | above 0.5 | SUPPORTED |

Units: voxel-mean squared correlation x 10^4 (the share of a voxel's high-passed signal variance that the EEG explains,
in parts per ten thousand). Every verdict is signed (Ed25519) by the OracleHope server; the paired bootstrap is the
server's own (10,000 draws).

The robustness tests were frozen in [AUDIT-PLAN.md](AUDIT-PLAN.md) before the full table existed:

| Test | Result | Line set in advance | Outcome |
|---|---|---|---|
| R1 slice timing: does each slice's best EEG offset agree across 108 runs? | median agreement 0.1224 vs 0.0809 by chance, p = 0.011 | above the null's 99th percentile (0.1222) | passed (margin 0.0002) |
| R2 night 1 alone / night 2 alone | H1 +76.6 (41.4 to 118.4) / +34.9 (18.1 to 53.0); H4 -426.5 / -491.0 | same sign, lower bound above 0.5 | passed for H1, H2, H3, H5; H4 fails on both nights |
| R3 leave one person out | H1 46.8 to 55.8; H5 18.2 to 25.9, lowest lower bound 8.8 | every estimate stays on its side of 0.5 | passed for all five |
| R4 phase excess vs magnitude excess across 108 runs | r = 0.975 | descriptive | phase and magnitude rise and fall together |

## What it means

The conjecture's measurement reproduces: an EEG-locked phase signal is present in this public sleep dataset. It
passes the timing, location and phase-over-magnitude controls, and it repeats on each night separately. Its
explanation does not: all four measurements that separate a neuronal field from movement point to movement.

- **Wake carries 9.5 times more of it.** In wake the 0.5 to 2 Hz band of in-scanner EEG is dominated by eye and head
  movement. A signal that grows 9.5-fold when slow waves are absent is driven by something other than slow waves.
- **In wake it appears outside the head**: an excess of 46.1 units in voxels with no tissue, against 3.1 in sleep.
  A neuronal field cannot reach empty space around the head; movement and EEG-system pickup can.
- **Phase and magnitude move together.** Across runs, the phase excess tracks the magnitude excess with r = 0.975.
  A pure neuronal field would move phase and leave magnitude still; a physical change such as motion moves both.
- **Head motion predicts it** (exploratory, chosen after H4 was read): across 103 runs, the sleep phase excess rises
  with the published framewise displacement (Spearman 0.22, permutation p = 0.029).

The one question this dataset leaves open is whether a small instant component sits inside the sleep signal beside
the movement: the slice-timing agreement (R1) and the zero-delay advantage (H5) both passed. Three measurements would
settle it, and ds005127 holds none of them:

1. **Multi-echo phase.** A field shift grows with echo time; motion and flow effects scale differently. ds005127 has
   one echo (36 ms).
2. **Motion-matched comparison.** Sleep and wake epochs matched on framewise displacement, or prospective motion
   correction, would remove the movement channel directly.
3. **A second site.** NIH sleep2 (OpenNeuro ds006163) is announced for 2028.

## Open points in the data

- **Slice order.** The slice acquisition order is not in the released metadata, so each slice took the best of 12 EEG
  offsets, with the same rule for every control. Across runs the chosen offsets agree at median 0.1224 against 0.0809
  by chance (p = 0.011).
- **Lag control.** EEG 4 s before acquisition still carries 66% of the zero-delay coupling in sleep (median 81.9 against
  123.9). Most of the signal is slower than an instant field.
- **Dropped data.** 7 runs failed the registered trigger-count rule (three had no volume triggers at all), and 8 runs
  had no published cleaned EEG or sleep score. One person (sub-00002, 63 sleep volumes) fell below the 300-volume floor.
- **One dataset.** Every number comes from ds005127, the same dataset the conjecture used; our statistic, controls and
  bars are our own. A second public dataset with sleep EEG and complex fMRI was searched for (102 searches on the
  server's record); the closest, OpenNeuro ds003768, kept magnitude images only.
- **Unit word.** The server's contract names one independent case a "patient"; every case here is a healthy volunteer.

## Method

**Data.** ds005127 holds overnight 3T EEG-fMRI from 16 healthy adults (Siemens Skyra, 2D EPI, TR 3 s, TE 36 ms,
96 x 72 x 50 voxels). The study team re-reconstructed the raw k-space with Gadgetron and kept the image phase
(`func-complex`), and released gradient- and pulse-artifact-corrected EEG (`derivatives/eeg_gac_cbc`, 250 Hz, R128
volume triggers) and 30-second AASM sleep scores (`derivatives/sleep_scoring_mr`). We used the 226 complex sleep
runs: 497 GB, streamed from OpenNeuro's public S3 bucket run by run. No image was stored; each run was reduced to a
few hundred numbers and dropped.

**Order of work.** The question contract (sha256 `9eb4d54a…`, 18:38 UTC) and all five hypotheses (18:39 UTC) were
registered before any value of a sleep run was read; the stream started at 18:39:41 UTC. The method was fixed in
code before that; the two later code changes (a running-sum window and parallel byte-range downloads) give the same
numbers, and both were checked on synthetic data and a whole file before use. The robustness plan
([AUDIT-PLAN.md](AUDIT-PLAN.md)) was written before the full table existed.

**Signal.** For every voxel, each volume is divided by the complex mean of its 20 neighbouring volumes (±30 s). Phase is
the angle of that ratio, a high-passed phase free of slow B0 drift. Magnitude is the modulus of the ratio minus 1.
Brain voxels are those whose mean magnitude over the run's first 20 volumes exceeds 0.3 times its 98th percentile;
outside-head voxels fall below 0.05 times it.

**EEG.** Fz (else the mean of F3 and F4), band-passed 0.5 to 2 Hz with an FFT filter, sampled at each volume trigger
plus an offset. The slice order is not in the data's metadata, so each slice takes the best of 12 offsets 0.25 s apart
across the 3 s TR. Every control uses the same rule, so the choice inflates all conditions equally.

**Statistic.** Per voxel, the Pearson correlation r between the EEG regressor and the signal over the stage's volumes.
Per slice, the mean r squared over the voxel set; S is the voxel-weighted mean over slices, times 10^4. The controls:
the EEG circularly shifted by ±30, 60 and 90 s; the EEG 4 s earlier; magnitude in place of phase; outside-head voxels
in place of brain; scored wake in place of N2/N3 sleep.

**Unit and bar.** One case is one person, all nights pooled; a person needs 300 valid volumes in the stage (15
minutes). Every hypothesis uses the paired mean difference across persons with a bar of 0.5 units, and is supported
only if the whole 95% interval lies above 0.5. Runs whose EEG trigger count differs from their volume count by more
than 2 were dropped by the registered rule; runs with no published cleaned EEG or sleep score could not be analysed.

## Replay

```bash
# everything from the frozen per-run results (no image download)
python code/aggregate_persons.py frozen/runs frozen/c233_person_stats.csv
python code/replay_estimates.py frozen/c233_person_stats.csv        # the five registered estimates
python code/robustness.py frozen/runs audit/                        # R1-R4 of AUDIT-PLAN.md

python code/stage_summary.py frozen/c233_person_stats.csv audit/STAGE-SUMMARY.json   # sleep vs wake, inside vs outside
python code/explore_motion.py frozen/runs audit/EXPLORE-MOTION.json   # exploratory motion check (reads OpenNeuro motion files)

# from the raw public data (497 GB streamed from OpenNeuro; numpy only; 100 to 150 MB/s across two servers here)
python code/phase_eeg_coupling.py --selftest
python code/run_all.py frozen/runs 5
```

Each regenerated paired table reproduces the `data_sha256` the server signed for that hypothesis.

The signed verdicts are in `frozen/signed/`; each holds the server's Ed25519 signature over the verdict, the interval,
the adapter's table hash and the registration hash.

## Files

| Path | What it holds |
|---|---|
| `frozen/REGISTRATION.json` | contract hash, the five hypotheses with registration hashes and times, code hashes |
| `frozen/contracts/ask_b05da21ce474.json` | the question contract as the server holds it |
| `frozen/signed/` | the six signed server records (contract install, H1 to H5 verdicts) |
| `frozen/runs/` | 218 per-run results (every statistic, valid-volume counts, best slice offsets, drop reasons) |
| `frozen/RUNS.json` | the 226 complex sleep runs with their S3 sizes |
| `frozen/c233_person_stats.csv` | the per-person table the server ran on (sha256 c115dff7...) |
| `audit/` | robustness outputs (R1 to R4), per-night tables, sleep-vs-wake summary (STAGE-SUMMARY.json), the exploratory motion check |
| `code/phase_eeg_coupling.py` | the frozen method, streaming one run from OpenNeuro, with a planted-signal selftest |
| `code/run_all.py`, `code/aggregate_persons.py` | all runs, then one row per person |
| `code/c233_phase_coupling_adapter.py`, `code/c233_paired_adapter.py` | the server adapters (pairs frozen per hypothesis) and their tests |
| `code/replay_estimates.py`, `code/robustness.py`, `code/stage_summary.py`, `code/explore_motion.py` | replay of the estimates, R1 to R4, sleep-vs-wake summary, the motion check |
| `AUDIT-PLAN.md` | the robustness plan, written before the full table existed |
