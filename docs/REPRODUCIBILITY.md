# Reproduce the research

The preserved source is upstream [commit ca2b6ef](https://github.com/majdishokri/SANAD-Network-RC3/tree/ca2b6efea338e295a96625152f97c4665734f9ea), experimental Adaptive v0.2. The 22 imported files were checked against the exact upstream Git blob identifiers; all matched. Historical notes and notebooks are under docs/upstream/ and retain their original contents. They predate the completed Colab experiment; current evidence is under evidence/espargos-2026-11-14/. The original detector and experiment algorithms remain unchanged; v0.3 adds LOCATE and an offline correction interface. The original shared-head files are archived under docs/upstream/legacy.

## Install and run synthetic tests

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
python -m pytest -q
python scripts/verify_evidence.py
```

The active mathematical runtime requires only NumPy. The dev extra installs pytest; no scikit-learn or trained head is required. TensorFlow is an optional TFRecord reader for the historical ESPARGOS replay, not a training requirement. Tests are synthetic software checks; passing does not establish measured or field accuracy.

## Obtain measured CSI

Dataset: [DaRUS DOI](https://doi.org/10.18419/darus-4352), [dataset page](https://espargos.net/datasets/data/espargos-0001/). Original TFRecords are not bundled.

| File | Expected records | Archived source SHA-256 |
|---|---:|---|
| espargos-0001-static_middle.tfrecords | 2067 | cf2145a6fbca9fb1ba1c785138d07c8d803ba26205f4e18cea7e99e9928d8d73 |
| espargos-0001-static_middle_with_person_walking_nearby.tfrecords | 2661 | 65b54e01d1a74b60b911c1f2686f61676204d8449741913b7504b1ee84b3206e |

Place original filenames under data/. Verify hashes before executing. They are recorded in the archived reports, not newly verified against raw inputs in this migration. Confirm dataset terms before downloading or redistributing.

```sh
python -m pip install -e '.[measured]'
python -m pip freeze > environment.txt
sha256sum data/*.tfrecords

python experiments/espargos_rc3_field_bridge.py --data-dir data --no-download --out replay/pilot

python experiments/run_espargos_adaptive.py \
  --static data/espargos-0001-static_middle.tfrecords \
  --walking data/espargos-0001-static_middle_with_person_walking_nearby.tfrecords \
  --window 16 --output replay/v01

python experiments/run_espargos_v02.py \
  --static data/espargos-0001-static_middle.tfrecords \
  --walking data/espargos-0001-static_middle_with_person_walking_nearby.tfrecords \
  --window 16 --output replay/v02
```

The adaptive runners also support --download. Never use --max-records for reproducing the reported results. Record the software environment, source hashes, counts, elapsed runtime and output hashes. Exact historical package versions are not recovered. Compare profile-level counts, trial keys, alarm/review counts and threshold arrays; explain discrepancies without tuning on evaluation data.

## Protocol

The raw pilot partitions at records 620 and 1240, computes per-record features and takes window medians. Adaptive partitions the 129 complete static windows at 38 and 77; 52 held-out windows and 166 walking windows are evaluated for four arrays. Adaptive digital injection begins at held-out window 17 (zero-based); the pilot begins at held-out record 275 and excludes the onset-straddling window. Five profiles x four arrays x eight elements = 160 challenges per method. An incremental detection is any post-onset target alert absent in the corresponding unperturbed control. Correlated trials must not be treated as independent field fault events. The original v0.2 injection directly transforms normalized spectral matrices; gain-changing injections need a prospective raw-CSI replay that recomputes normalization.

Original reports, CSVs, plots and output checksum manifests are bundled. The original pilot ZIP is not duplicated; its three component files are preserved and verified by the evidence script. No full measured-data rerun was performed during repository preparation.

## LOCATE historical simulation evidence

See [original logs, scripts, source hashes and reproduction status](../evidence/sionna-locate/). Original raw covariance files and caches are not included; the archived scripts are not standalone runners. No rerun is claimed.
