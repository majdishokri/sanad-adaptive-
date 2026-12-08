"""
locate.py by itself, on the frozen benchmark (same arrays and faults as versions 8 and 9).

No detector, no cluster, no learning: each array's covariance reports go into locate() and
the answer is compared with the injected fault.

  A  whole history          every report of the run, as in the earlier 72/72 measurement
  B  on demand              a fresh locator given only the LAST N reports - the situation
                            where something else raised the alarm and locate is called then
  C  healthy arrays         locate always names some antenna; how big is what it reports
                            when nothing is wrong, compared with a real fault?

  python3 locate_test.py     (a few minutes)  -> locate_test.log
"""
import numpy as np, pickle, sys
sys.path.insert(0, '.')
from locate import locate
from v10_sionna_test import build
import validate as H

M = 8
FAULTY = build('s2', 2000, True, pickle.load(open('vectors_faulty_big.pkl', 'rb')))


def row(name, hits, n, ge, pe):
    a, b = H.wilson(hits, n)
    return (f"{name:>26}{f'{hits}/{n}':>9}{hits / n:>8.1%}{f'({a:.0%}-{b:.0%})':>12}"
            f"{np.median(ge):>12.3f}{np.median(pe):>12.2f}")


print("A and B. FAULTY ARRAYS (72): right antenna named, and the error of the size it reports")
print(f"{'reports given':>26}{'named':>9}{'':>8}{'95% CI':>12}{'gain err dB':>12}{'phase err':>12}")
for label, last in (("whole history (A)", None), ("last 96 = 1 day (B)", 96),
                    ("last 48 = 12 h", 48), ("last 24 = 6 h", 24), ("last 12 = 3 h", 12)):
    hits = n = 0; ge, pe = [], []
    for R, faults in FAULTY:
        for i, f in faults.items():
            obs = R[i] if last is None else R[i][-last:]
            d = locate(obs)
            if d is None: continue
            n += 1; hits += d["antenna"] == f["ant"]
            ge.append(abs(d["gain_db"][f["ant"]] - f["gain"]))
            pe.append(abs(d["phase_deg"][f["ant"]] - f["phase"]))
    print(row(label, hits, n, ge, pe))

print("\nC. HEALTHY ARRAYS (180): the 'distance out' of the antenna locate names")
print("   distance = |gain| / 0.5 dB + |phase| / 5 deg, whole history")
dh, df = [], []
for R, faults in FAULTY:
    for i in R:
        d = locate(R[i])
        (df if i in faults else dh).append(float(d["distance"].max()))
dh, df = np.array(dh), np.array(df)
print(f"{'':>12}{'median':>10}{'5%':>10}{'95%':>10}{'max':>10}")
print(f"{'healthy':>12}{np.median(dh):>10.2f}{np.percentile(dh, 5):>10.2f}{np.percentile(dh, 95):>10.2f}{dh.max():>10.2f}")
print(f"{'faulty':>12}{np.median(df):>10.2f}{np.percentile(df, 5):>10.2f}{np.percentile(df, 95):>10.2f}{df.max():>10.2f}")
roc, pr = H.roc_pr_auc([(x, False) for x in dh] + [(x, True) for x in df])
print(f"   separation of faulty from healthy by this distance alone: ROC-AUC {roc:.3f}, PR-AUC {pr:.3f}")
for q in (95, 99, 100):
    t = np.percentile(dh, q) if q < 100 else dh.max()
    print(f"   cut at the healthy {q}th percentile ({t:.2f}): {np.mean(df > t):.1%} of faulty arrays above, "
          f"{np.mean(dh > t):.1%} of healthy")
print("   NOTE: Sionna's arrays are ideal - every healthy antenna is identical. Real arrays carry")
print("   fixed manufacturing offsets of this same order, so a size cut that works here is NOT")
print("   evidence that it works on hardware. That is why detect.py learns each array's own normal.")
