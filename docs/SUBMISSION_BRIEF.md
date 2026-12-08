# SANAD Adaptive — Research collaboration proposal

## Project summary
SANAD Adaptive is a physics-informed RF array integrity research platform for resilient 6G systems. Its aim is early detection and localization of relative gain/phase drift using observed CSI with explicit ambiguity handling, variable antenna counts and no pretrained classifier or trained weights. Frozen SANAD Network RC3 supplies the research lineage and a separate simulation-qualified benchmark; the Adaptive implementation is not an RC3 model port.

## Evidence and technical differentiation
- LOCATE: 578/588 (98.3%) correct localization conditional on an injected single-element fault, last 96 simulated reports, 49 unseen LOCATE seeds; seed-bootstrap 95% interval 97.1–99.3%, median absolute errors 0.082 dB / 1.25°. [Original Sionna evidence](../evidence/sionna-locate/). The preregistered criterion passed; not field detection recall.
- Frozen RC3: 144 held-out Sionna simulation seeds, 274/288 fault detections, 0/1,008 healthy-only false positives; 13/720 neighbor false positives. The point-estimate acceptance criterion passed, but the lower confidence bound does not establish population recall above 95%.
- Adaptive: 4,728 measured CSI snapshots from ESPARGOS-0001, four 8-element arrays, 117 subcarriers. On 160 digital injection challenges, covariance v0.1 achieved 117 incremental target detections and spectral-fusion v0.2 achieved 147. Phase-only 5-degree challenge: 1/32 versus 27/32.
- Current tradeoffs: 58/208 static array-window alarms and 530/664 walking review windows in v0.2. No independent verified physical fault labels, no field qualification, no direct comparison with RC3. The unified workflow is offline and the recovery implementation remains private pending disclosure approval.
- Full mathematical description and archived evidence accompany the code.

## Proposed NVIDIA / academic / industry collaboration
**Research question:** Can RF integrity evidence support reliable AI-RAN operation across variable arrays, mobile users, changing propagation and calibration drift, without confusing channel dynamics with hardware degradation?

**Requested resources (subject to program access):** Sionna channel/system simulation, NVIDIA Aerial Omniverse Digital Twin, GPU evaluation resources and expert guidance on CSI representation and integration interfaces. No current Aerial integration, GPU benchmark or partnership is claimed.

**Work packages and deliverables**
1. Freeze detector revisions and benchmark protocol; implement a documented Sionna-to-CSI adapter and test variable N/M, mixed geometry and channel changes. Deliver versioned adapter, configuration and baseline results.
2. Recompute both covariance and spectral features from raw digitally perturbed CSI; compare matched false-alarm budgets, coverage, incremental detection, localization and latency. Deliver repeatable matched comparisons with session-clustered uncertainty.
3. Obtain independently calibrated multi-device recordings or controlled hardware faults with reference instrumentation. Evaluate held-out sessions and devices; quantify false alarms/hour, event recall/precision and abstentions. DICHASUS is a candidate dataset only after verifying its schema and terms.
4. Validate the integrated four-stage mathematical architecture (Adaptive, LOCATE, CGPE, MFR) with independent reference and abstention gates; no trained shared head. Profile CPU/GPU computation and evaluate digital-twin integration. Deliver an experimental report, not a deployment guarantee.

## Application-ready abstract
SANAD Adaptive is a physics-informed research prototype for relative antenna gain/phase anomaly monitoring in heterogeneous multi-antenna networks. It combines covariance-based graph phase estimation with optional spectral coherence and channel ambiguity gates. On archived ESPARGOS-0001 measurements (4,728 snapshots), the covariance and spectral-fusion versions detected 117/160 and 147/160 incremental digitally injected challenges, respectively; the spectral branch also increased static alarm burden and abstained frequently under human motion. The standalone LOCATE module achieved 578/588 (98.3%) correct conditional fault localization on 49 unseen Sionna seeds using the last 96 simulated reports (seed-bootstrap 95% interval 97.1–99.3%). Its predecessor, frozen SANAD RC3, was separately evaluated in NVIDIA Sionna. We propose a prospective, geometry- and session-stratified benchmark leveraging Sionna and Aerial digital twins, with physically consistent raw-CSI injection and calibrated hardware validation, to establish sensitivity, specificity, coverage and computational cost for resilient 6G and AI-RAN research.

## Submission checklist
- Repository, algorithms, archived reports, trial-level records, manuscript and reproduction commands: included.
- Verify fresh CI and measured replay; provide commit identifier and actual outcomes.
- Obtain author/institution details, permission to distribute code and data derivatives, and explicit licensing decision.
- Confirm eligibility and current application requirements with the program. [NVIDIA 6G Developer Program](https://developer.nvidia.com/6g-program/).
- No submission has been sent; this brief is a research application draft, not a claim of acceptance.
