# SANAD Adaptive
**Deterministic RF integrity and offline beam recovery for resilient 6G and AI-RAN**

Research prototype | Covariance and spectral evidence | Variable array geometry | Read-only diagnostics

SANAD Adaptive estimates relative per-element gain and phase deviations in multi-antenna RF systems. It is the shape-adaptive research continuation of [SANAD Network RC3](https://github.com/majdishokri/SANAD-Network-RC3), not a port of its trained classifier. It is intended for collaboration on RF integrity, Massive MIMO, digital twins and AI-RAN research.

## Research lineage

- **RC3 (frozen reference):** 274/288 injected faults detected (95.14%) and 0/1,008 observed healthy-only false positives in a pre-registered Sionna simulation study. [Frozen qualification report](https://github.com/majdishokri/SANAD-Network-RC3/blob/182e77b485cceb770ee6570ba332205c73823c91/qualification/QUALIFICATION_REPORT.md).
- **Adaptive v0.1:** dimension-adaptive covariance estimator, robust graph phase fit, calibrated thresholds, channel-shift review and temporal persistence.
- **Adaptive v0.2:** adds per-subcarrier spectral phase evidence and conservative fusion. It does not load RC3 weights. The former experimental learned head has been archived and is not part of the product.
- **Unified product:** Adaptive → LOCATE → CGPE → MFR. No trained model, no trained weights, no DETECT v11. See [architecture](docs/ARCHITECTURE.md).

## LOCATE — Sionna localization evidence

- **LOCATE (Sionna, preregistered confirmation):** 578/588 (98.3%) correct localization in the last 96 simulated reports, 49 unseen LOCATE seeds, seed-bootstrap 95% CI 97.1–99.3%; median absolute errors 0.082 dB and 1.25°. [Recovered original logs and protocol](evidence/sionna-locate/). This is localization conditional on an injected fault, not detection recall or hardware validation.

## Archived ESPARGOS-0001 experimental evidence

Two measured CSI recordings (2,067 static and 2,661 walking-nearby records; four 8-element arrays; 117 OFDM tones; 2.462 GHz). Five digital gain/phase perturbations across 32 elements give 160 correlated challenges per detector. Counts below are incremental target detections on measured recordings with mathematically injected faults, not physical hardware-fault recall.

| Digital injection | Pilot | v0.1 | v0.2 fused |
|---|---:|---:|---:|
| 0.3 dB / 3° | 5/32 | 27/32 | 29/32 |
| 0.5 dB / 5° | 6/32 | 29/32 | 31/32 |
| 0.8 dB / 8° | 19/32 | 31/32 | 31/32 |
| 0.5 dB / 0° | 0/32 | 29/32 | 29/32 |
| 0 dB / 5° | 6/32 | 1/32 | 27/32 |
| Total | 36/160 (22.50%) | 117/160 (73.13%) | 147/160 (91.88%) |

| Descriptive array-window outcome | Pilot | v0.1 | v0.2 |
|---|---:|---:|---:|
| Static alarms | 2/204 | 0/208 | 58/208 |
| Walking alarms | 92/664 | 56/664 | 9/664 |
| Walking review / abstention | Not implemented | 69/664 | 530/664 |

The spectral path improves phase-injection sensitivity but raises static alarms (27.88%) and abstains on 79.82% of walking array-windows. It is **not field-qualified**, and the results are not directly comparable to RC3's independent simulation metrics. No new experiments are claimed here.

## Proposed 6G collaboration

A prospective research program would use NVIDIA Sionna and, subject to access, NVIDIA Aerial Omniverse Digital Twin to test geometry diversity, propagation shifts, mobility, calibration drift and independent reference observability. A shared benchmark should independently evaluate the four-stage mathematical pipeline under identical conditions; RC3 remains a historical reference only. No NVIDIA endorsement, partnership or program acceptance is claimed.

Dataset: [ESPARGOS-0001](https://doi.org/10.18419/darus-4352). Source recordings are not redistributed. Research software only: no hardware actuation or automatic corrective commands. Licensing and external redistribution terms require owner review.

## Product architecture

**Adaptive (Detect) → LOCATE (relative diagnosis) → CGPE (independent calibration) → MFR (offline correction).**

The public checkout contains the detection and localization engines plus an offline integration interface. The original CGPE/MFR backend remains private and must be installed separately by an authorized owner. The complete integrated checkout is maintained privately. The public runtime uses NumPy, not a trained model. [Architecture and safety contract](docs/ARCHITECTURE.md).

## Quick start

```bash
git clone https://github.com/majdishokri/sanad-adaptive-.git
cd sanad-adaptive-
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
python examples/demo.py
python scripts/verify_evidence.py
python -m pytest -q
```

The demo uses synthetic covariance data solely to illustrate mixed array sizes, calibration and read-only alert output. The measured ESPARGOS replay requires the original public TFRecords and the measured dependency extra; see [reproduction instructions](docs/REPRODUCIBILITY.md).

## Research evidence at a glance

![Archived v0.1/v0.2 comparison](evidence/espargos-2026-11-14/v02/adaptive_v02_comparison.png)

Original figure from the historical v0.2 run; interpret the injection metrics and abstentions using the [validation limitations](docs/VALIDATION_LIMITS.md). In particular, gain-changing digital perturbations of normalized spectral coherence require a fresh physically consistent raw-CSI replay.

## Repository guide

| Resource | Purpose |
|---|---|
| [6G research submission brief](docs/SUBMISSION_BRIEF.md) | Proposed research collaboration and application abstract |
| [Scientific paper (LaTeX)](paper/SANAD_ESPARGOS_Scientific_Paper.tex) | Mathematical algorithms, calibration, full protocol and results |
| [Reproducibility](docs/REPRODUCIBILITY.md) | Setup, dataset hashes and replay commands |
| [LOCATE evidence](evidence/sionna-locate/) | Original Sionna logs, preregistered protocol, provenance and summary |
| [Archived evidence](evidence/espargos-2026-11-14/) | Three original JSON reports, 480 trial rows, plots and manifests |
| [Validation limits](docs/VALIDATION_LIMITS.md) | Evidence boundaries and work required before deployment |
| [Research CI](https://github.com/majdishokri/sanad-adaptive-/actions) | Automated synthetic tests and evidence verification |
| [Original upstream snapshot](https://github.com/majdishokri/SANAD-Network-RC3/tree/ca2b6efea338e295a96625152f97c4665734f9ea) | Source provenance, preserved separately from RC3 freeze |

To compile the manuscript locally: `cd paper && pdflatex SANAD_ESPARGOS_Scientific_Paper.tex && pdflatex SANAD_ESPARGOS_Scientific_Paper.tex` (TeX Live with standard article, AMS and booktabs packages). No external raw-data replay is required for the archived evidence checks. The integrated private checkout has separate software integration tests; historical detection and recovery experiments must not be pooled into a combined field-performance claim.

No open-source license has been selected. Public visibility does not grant permission to reuse or redistribute code; contact the repository owner before reuse. Confirm authorship and licensing before external submission.
