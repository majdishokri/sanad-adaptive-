# Scientific boundaries and open research risks

This is a read-only experimental software prototype. Neither Adaptive nor the RC3 simulation benchmark establishes physical hardware-fault diagnostic accuracy in the field.

- The CSI records are measured, but the faults are mathematical perturbations on the same underlying recordings. Static/walking data do not certify healthy hardware. Repeated trials and windows are dependent.
- v0.2 reduced walking alarms while withholding most decisions; abstentions must not be counted as true negatives. Static alarms rose from 0/208 to 58/208. New neighbor element-window alarms rose from 0 to 312 across the five v0.2 profiles.
- Relative phase and channel change can be observationally equivalent. No absolute/common gain or phase inference without independent references. No cross-array phase synchronization is assumed.
- Historical v0.2 gain injection uses D S D^H on already normalized per-tone spectral coherence. This is not equivalent to gain injection into raw CSI followed by normalized coherence estimation. A corrected raw-CSI challenge is future work; archived results must not be silently recomputed or replaced.
- The learned shared head is archived and excluded. No RC3 or DETECT v11 inference is part of the active product. The integrated offline narrowband correction interface requires an independent CGPE backend, verified chain mapping, power limits and an explicit outage declaration. The full four-stage system has synthetic integration tests, not a combined measured validation. No 6G/Aerial production integration, hardware actuation or real-time field benchmark is established.
- The original upstream manifest was written before measured-data Colab execution. Preserve it as historical provenance rather than reading it as current test status.
- The full ESPARGOS data replay, physical validation, new environment coverage, prospective acceptance criteria, external program eligibility and licensing remain open.
