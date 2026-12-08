# LOCATE — NVIDIA Sionna simulation evidence

Recovered from the original calibration-monitor source snapshot on 2026-12-08. The two original logs and two original test scripts are preserved verbatim. Git blob SHA-1 identifiers are in SOURCE_MANIFEST.json. The product's LOCATE source matches the original source blob c2cf9d41789188f69d7f597f9474078c75ba7ef4. The expanded test script also matches its preregistration commit of 2026-10-02. The original repository is private; authorized reviewers can use the manifest to trace provenance.

## Protocol
NVIDIA Sionna, 3GPP TR 38.901 simulation, 8-element arrays, seven arrays per run, 15-minute report cadence. Standalone LOCATE; no detector, training or cluster input. Covariance-level digital injection R → D R D^H, one antenna in each of two arrays, gain 0.3–0.8 dB, phase 3–8 degrees, 80-period ramp, 5% missing reports, 3% glitches. Expanded study: 49 previously unused LOCATE seeds (300–324, 400–411, 500–511), six fault draws per seed, 294 runs, 588 faulty and 1,470 healthy array examples. Old benchmark: six seeds, 72 faulty and 180 healthy examples; development seeds, not independent confirmation.

| Reports offered | Old benchmark | Expanded benchmark | Seed-bootstrap 95% interval | Expanded median absolute gain error (dB) | Expanded median absolute phase error (deg) |
|---|---:|---:|---|---:|---:|
| Whole history | 72/72 (100%) | 579/588 (98.5%) | 97.4–99.3% | 0.082 | 1.26 |
| Last 96 (24 h) | 72/72 (100%) | 578/588 (98.3%) | 97.1–99.3% | 0.082 | 1.25 |
| Last 48 (12 h) | 69/72 (95.8%) | 558/588 (94.9%) | 92.7–96.8% | 0.100 | 1.23 |
| Last 24 (6 h) | 57/72 (79.2%) | 452/588 (76.9%) | 72.8–80.8% | 0.188 | 1.54 |
| Last 12 (3 h) | 35/72 (48.6%) | 321/588 (54.6%) | 50.0–58.8% | 0.311 | 1.93 |

**Preregistered L1:** last 96 reports ≥95% localization and seed-bootstrap lower bound ≥90%. Observed 98.3%, lower bound 97.1%: PASS. The Wilson interval in the original log is 96.9–99.1%; use the seed-cluster bootstrap for the primary inference because six draws reuse each simulated channel.

Primary result for submissions: **578/588 (98.3%) correct localization of injected single-element faults from the last 96 simulated reports**. This is conditional localization, not fault-detection recall, field accuracy, latency certification or proof of correction. LOCATE always names an element; healthy-array distance can overlap faulty-array distance. Expanded study healthy 99th-percentile cut (1.37 units) captures 82.0% of faulty arrays descriptively. The weakest fault-size group has 74/79 correct vs 67/67 in the strongest group. The method assumes suitable ULA/Toeplitz structure and relative phase/gain identifiability.

## Original evidence and reproduction status
- [Development log](locate_test.log) and [script](locate_test.py).
- [Expanded log](locate_new_seeds.log) and [preregistered script](locate_new_seeds.py).
- Original protocol: `python3 locate_new_seeds.py build [seconds]`, followed by `python3 locate_new_seeds.py report > locate_new_seeds.log`, from the original calibration-monitor working directory. The old test uses `vectors_faulty_big.pkl`, `v10_sionna_test.py`, and `validate.py`; expanded test uses `newseeds/s<seed>.npz` and `v10_sionna_test.py`. Original scripts are archival, not runnable standalone from this evidence folder. The source raw covariance/cache inputs were not recovered. No historical numerical run was repeated during this migration. No DETECT v11 runtime is included.
