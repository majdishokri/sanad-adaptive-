"""Verify archived artifact integrity and reconcile trial-level detection counts.
This does not rerun RF experiments or validate hardware labels.
"""
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "evidence" / "espargos-2026-11-14"
EXPECTED = {
    "pilot": ("RESULTS_MANIFEST_SHA256.json", "espargos_pilot_results.json", "espargos_injection_trials.csv", "incremental_target_alarm_any", "fault_injection", "incremental_detection_fraction", "antenna_index", "injected_gain_db", "injected_phase_deg", 36),
    "v01": ("RESULTS_SHA256.json", "adaptive_espargos_report.json", "adaptive_espargos_trials.csv", "incremental_detected_any", "injections", "incremental_detection_fraction", "antenna_index", "gain_db", "phase_deg", 117),
    "v02": ("RESULTS_SHA256.json", "adaptive_v02_report.json", "adaptive_v02_trials.csv", "v02_fused_incremental_detected_any", "injections", "v02_fused_incremental_detected_fraction", "element", "gain_db", "phase_deg", 147),
}
PROFILES = {(0.3, 3.0), (0.5, 5.0), (0.8, 8.0), (0.5, 0.0), (0.0, 5.0)}
ARRAYS = {"North", "South", "West", "East"}

def require(condition, message):
    if not condition:
        raise ValueError(message)

def main():
    checks = 0
    for name, (manifest, report, trial, flag, section, fraction, elem, gain, phase, total) in EXPECTED.items():
        folder = ROOT / name
        files = json.loads((folder / manifest).read_text())
        files = files["files"] if name == "pilot" else files
        for filename, spec in files.items():
            if name == "pilot" and filename == "ESPARGOS_Real_CSI_Results.zip":
                continue  # original container intentionally omitted
            data = (folder / filename).read_bytes()
            require(len(data) == spec["size_bytes"], f"{name}: size mismatch: {filename}")
            require(hashlib.sha256(data).hexdigest() == spec["sha256"], f"{name}: hash mismatch: {filename}")
            checks += 1
        result = json.loads((folder / report).read_text())[section]
        with (folder / trial).open(newline="") as f:
            rows = list(csv.DictReader(f))
        keys = [(r["array"], int(r[elem]), float(r[gain]), float(r[phase])) for r in rows]
        expected_keys = {(a, j, g, p) for a in ARRAYS for j in range(8) for g, p in PROFILES}
        require(len(rows) == 160 and set(keys) == expected_keys, f"{name}: trial identity mismatch")
        require(result["total_trials"] == len(rows), f"{name}: trial total mismatch")
        count = Counter()
        for row, key in zip(rows, keys):
            require(row[flag] in {"True", "False"}, f"{name}: invalid flag")
            count[key[2:]] += row[flag] == "True"
        require(sum(count.values()) == total, f"{name}: detection total mismatch")
        require({(float(p["gain_db"]), float(p["phase_deg"])) for p in result["profiles"]} == PROFILES, f"{name}: profile mismatch")
        for p in result["profiles"]:
            key = (float(p["gain_db"]), float(p["phase_deg"]))
            require(p["trials"] == 32 and abs(p[fraction] - count[key] / 32) < 1e-12, f"{name}: fraction mismatch {key}")
        print(f"{name}: {total}/160 incremental detections; trial keys and report agree")
    print(f"Verified {checks} original evidence component checksums and 480 archived trial records.")

if __name__ == "__main__":
    main()
