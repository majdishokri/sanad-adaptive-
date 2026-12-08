"""RE-MEASUREMENT of locate.py on seeds it has never seen. PRE-REGISTERED: committed before it was run.

Why: the published "72 of 72" comes from locate_test.py on 6 Sionna seeds (the old benchmark). Those seeds were
also the ones every design choice was made on. Here locate.py is UNCHANGED and the protocol is the same:
  data       49 Sionna seeds: 300-324, 400-411, 500-511 (generated for the detector tests; locate() was never
             run on them)
  faults     v10_sionna_test.reports(), verbatim: covariance-level injection R -> D R D^H, two arrays of seven,
             one antenna, 0.3-0.8 dB and 3-8 deg, 80-period ramp, 5% missing reports, 3% glitches
             6 fault draws per seed, random seed 3000 + 100 * (seed index) + draw
  measure    A/B  faulty arrays: right antenna named with the whole history, last 96, 48, 24, 12 reports
             C    healthy arrays: the distance of the antenna locate names (whole history)
  intervals  Wilson, and a bootstrap over SEEDS (the independent unit; six draws share one channel run)

VERDICT (the only one)
  L1  last 96 reports: right antenna in >= 95% of faulty arrays, and seed-bootstrap lower bound >= 90%
Everything else is description. No code is changed after the results are seen.
  python3 locate_new_seeds.py build [seconds]   (resumable)     python3 locate_new_seeds.py report > locate_new_seeds.log
"""
import numpy as np, pickle, os, sys, time
from multiprocessing import Pool
sys.path.insert(0, '.')
from locate import locate
from v10_sionna_test import reports

SEEDS = list(range(300, 325)) + list(range(400, 412)) + list(range(500, 512))
LAST = (None, 96, 48, 24, 12)
OUT = 'locate_new'


def one(n):
    s = SEEDS[n]; fn = f'{OUT}/s{s}.pkl'
    if os.path.exists(fn): return
    healthy = np.load(f'newseeds/s{s}.npz')[f's{s}']; rows = []
    for dr in range(6):
        R, faults = reports(healthy, 3000 + 100 * n + dr, True)
        for i in R:
            d = locate(R[i]); dist = float(d["distance"].max()) if d else np.nan
            if i not in faults:
                rows.append(dict(seed=s, faulty=False, dist=dist)); continue
            f = faults[i]; r = dict(seed=s, faulty=True, dist=dist, ant=f["ant"], gain=f["gain"], phase=f["phase"], start=f["start"])
            for last in LAST:
                d = locate(R[i] if last is None else R[i][-last:])
                r[last] = None if d is None else (int(d["antenna"]) == f["ant"], abs(d["gain_db"][f["ant"]] - f["gain"]),
                                                  abs(d["phase_deg"][f["ant"]] - f["phase"]))
            rows.append(r)
    pickle.dump(rows, open(fn + '.tmp', 'wb')); os.replace(fn + '.tmp', fn)


def wilson(k, n, z=1.96):
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def seed_boot(rows, fn, B=4000):
    by = {}
    for r in rows: by.setdefault(r["seed"], []).append(r)
    keys = sorted(by); rng = np.random.default_rng(0); v = []
    for _ in range(B):
        pick = rng.choice(len(keys), len(keys)); v.append(fn([r for j in pick for r in by[keys[j]]]))
    return np.percentile(v, [2.5, 97.5])


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    if sys.argv[1] == "build":
        budget = float(sys.argv[2]) if len(sys.argv) > 2 else 500; t0 = time.time()
        todo = [n for n in range(len(SEEDS)) if not os.path.exists(f'{OUT}/s{SEEDS[n]}.pkl')]
        with Pool(2) as p:
            for _ in p.imap_unordered(one, todo):
                if time.time() - t0 > budget: p.terminate(); break
        print(f"done {sum(os.path.exists(f'{OUT}/s{s}.pkl') for s in SEEDS)}/{len(SEEDS)}"); sys.exit()
    rows = [r for s in SEEDS for r in pickle.load(open(f'{OUT}/s{s}.pkl', 'rb'))]
    F = [r for r in rows if r["faulty"]]; Hh = [r for r in rows if not r["faulty"]]
    print(f"locate.py unchanged; {len(SEEDS)} unseen seeds x 6 fault draws; {len(F)} faulty arrays, {len(Hh)} healthy arrays")
    print(f"\nA and B. FAULTY ARRAYS: right antenna named, and the error of the size it reports")
    print(f"{'reports given':>22}{'named':>10}{'':>8}{'Wilson 95%':>13}{'seed bootstrap':>16}{'gain err dB':>13}{'phase err':>11}   old benchmark")
    old = {None: "72/72", 96: "72/72", 48: "69/72", 24: "57/72", 12: "35/72"}; verdict = None
    for last, label in zip(LAST, ("whole history", "last 96 = 1 day", "last 48 = 12 h", "last 24 = 6 h", "last 12 = 3 h")):
        ok = [r for r in F if r[last] is not None]; k = sum(r[last][0] for r in ok); n = len(ok)
        a, b = wilson(k, n); lo, hi = seed_boot(ok, lambda rs: np.mean([r[last][0] for r in rs]))
        print(f"{label:>22}{f'{k}/{n}':>10}{k / n:>8.1%}{f'({a:.1%}-{b:.1%})':>13}{f'({lo:.1%}-{hi:.1%})':>16}"
              f"{np.median([r[last][1] for r in ok]):>13.3f}{np.median([r[last][2] for r in ok]):>11.2f}   {old[last]}")
        if last == 96: verdict = (k / n, lo)
    print("\n   by seed group (last 96 reports)")
    for lab, rng_ in (("300-324", range(300, 325)), ("400-411", range(400, 412)), ("500-511", range(500, 512))):
        ok = [r for r in F if r["seed"] in rng_ and r[96] is not None]; k = sum(r[96][0] for r in ok)
        print(f"{lab:>22}{f'{k}/{len(ok)}':>10}{k / len(ok):>8.1%}")
    print("   by fault size (last 96 reports; size = |gain|/0.5 dB + |phase|/5 deg)")
    sz = np.array([abs(r["gain"]) / 0.5 + abs(r["phase"]) / 5 for r in F]); hit = np.array([bool(r[96] and r[96][0]) for r in F])
    for a, b in ((1.2, 1.7), (1.7, 2.2), (2.2, 2.7), (2.7, 3.3)):
        m = (sz >= a) & (sz < b); print(f"{f'{a:.1f}-{b:.1f}':>22}{f'{hit[m].sum()}/{m.sum()}':>10}{hit[m].mean() if m.sum() else float('nan'):>8.1%}")
    late = np.array([r["start"] > 300 - 96 for r in F])
    print(f"   fault still ramping inside the last 96 reports (start > 204): {hit[late].sum()}/{late.sum()};  "
          f"otherwise: {hit[~late].sum()}/{(~late).sum()}")
    dh = np.array([r["dist"] for r in Hh]); df = np.array([r["dist"] for r in F])
    print(f"\nC. HEALTHY ARRAYS ({len(dh)}): the distance of the antenna locate names (whole history)")
    print(f"{'':>12}{'median':>10}{'5%':>10}{'95%':>10}{'max':>10}")
    for nm, x in (("healthy", dh), ("faulty", df)):
        print(f"{nm:>12}{np.median(x):>10.2f}{np.percentile(x, 5):>10.2f}{np.percentile(x, 95):>10.2f}{x.max():>10.2f}")
    for q in (95, 99):
        t = np.percentile(dh, q); print(f"   cut at the healthy {q}th percentile ({t:.2f}): {np.mean(df > t):.1%} of faulty arrays above")
    print("   old benchmark, same cuts: 98.6% and 93.1%")
    p, lo = verdict
    print(f"\nVERDICT L1 (last 96 reports >= 95% and seed-bootstrap lower bound >= 90%): {p:.1%}, lower bound {lo:.1%}  ->  "
          f"{'PASS' if p >= 0.95 and lo >= 0.90 else 'FAIL'}")
