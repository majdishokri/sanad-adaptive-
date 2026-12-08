"""
LOCATE: which antenna is out of calibration, and by how much
=============================================================

Stands alone. It needs no cluster, no learning period, no threshold and no detector.
Give it the covariance reports of ONE antenna array and it returns, per antenna, the gain
error (dB) and phase error (degrees), and names the antenna that is furthest out.

Use it whenever something has already told you an array is suspect - our own detector
(detect.py), an operator alarm, a VSWR or branch-imbalance alarm, a customer complaint.

How it works
------------
A healthy uniform linear array has a Toeplitz covariance, whatever the radio field. A
calibration error D = diag(one complex gain per antenna) turns it into D T D^H. Fitting that
model separates the calibration (D) from the field (T), so the array is measured against
ITSELF and needs no reference array.
  * Gain is read from a running average of the covariance (always identifiable).
  * Phase is read from EACH report and the estimates are averaged, because averaging the
    covariances first washes out the off-diagonal terms that carry phase. It is reported as
    NaN when the field has too little spatial coherence to reveal it.

Measured on the 3GPP benchmark (NVIDIA Sionna, TR 38.901; faults 0.3-0.8 dB and 3-8 deg on
one antenna of an 8-antenna array): see locate_test.log.

  from locate import locate
  result = locate(list_of_covariance_reports)     # one array, oldest first, None = missing
  result["antenna"], result["gain_db"], result["phase_deg"]

Limit, stated plainly: it always names SOME antenna, because one is always the furthest
out. It answers "which one and how much", not "is there a fault". The size it reports is
what tells you whether the answer matters.
"""

import numpy as np

EMA_ALPHA = 0.05         # memory of the running averages (about 20 reports)
COHERENCE_MIN = 0.10     # below this the field reveals no phase; phase is reported as NaN
GAIN_UNIT_DB = 0.5       # an antenna's "distance out" = |gain| / 0.5 dB + |phase| / 5 deg
PHASE_UNIT_DEG = 5.0


# ------------------------------------------------------ structure fit: B ~ D T D^H
def toeplitz_proj(A):
    """Nearest Hermitian Toeplitz matrix (average each diagonal), nudged to stay PD."""
    M = A.shape[0]
    t = np.array([np.mean(np.diagonal(A, k)) for k in range(M)])
    j, k = np.indices((M, M))
    T = np.where(k >= j, t[np.abs(k - j)], np.conj(t[np.abs(k - j)]))
    T = (T + T.conj().T) / 2
    w = np.linalg.eigvalsh(T)
    if w[0] <= 1e-9 * abs(w[-1]):
        T = T + (abs(w[0]) + 1e-6 * np.real(np.trace(T)) / M) * np.eye(M)
    return T


def structure_fit(B, iters=4, inner=50):
    """Fit B ~ D T D^H, T Hermitian Toeplitz (the field), D = diag(d) (the calibration).

    Alternates a Toeplitz projection of D^-1 B D^-H with the weighted least-squares
    fixed-point update  d_j <- sum_k B_jk conj(T_jk) d_k / sum_k |T_jk|^2 |d_k|^2,
    which never divides by an entry of T. Returns (d, T) with the common phase removed.
    """
    M = B.shape[0]
    d = np.ones(M, complex)
    T = toeplitz_proj(B)
    for _ in range(iters):
        Dinv = np.diag(1 / d)
        T = toeplitz_proj(Dinv @ B @ Dinv.conj().T)
        BTc, W = B * T.conj(), np.abs(T) ** 2
        for _ in range(inner):
            d = (BTc @ d) / (W @ (np.abs(d) ** 2))
        d = d / np.exp(1j * np.angle(np.sum(d)))
    return d, T


def calibration_vector(B, iters=4):
    """(gain_dB, phase_deg, coherence) of one covariance, relative to the array median.

    Gain is always identifiable: B_jj = |d_j|^2 t_0 for any Toeplitz T. Phase is seen only
    through the off-diagonals, so it is NaN when the field has too little spatial coherence.
    """
    d, T = structure_fit(B, iters=iters)
    t = T[0]
    coh = float(np.max(np.abs(t[1:])) / np.real(t[0])) if len(t) > 1 else 0.0
    if coh >= COHERENCE_MIN:
        mag = np.abs(d)
        gain = 20 * np.log10(mag / np.median(mag))
        ph = np.angle(d, deg=True)
        return gain, ph - np.median(ph), coh
    dg = np.real(np.diag(B))
    return 10 * np.log10(dg / np.median(dg)), np.full(B.shape[0], np.nan), coh


# ------------------------------------------------------------- one array, over time
class ArrayTracker:
    """Turns one array's stream of covariance reports into its calibration vector."""

    def __init__(self, alpha=EMA_ALPHA):
        self.alpha = alpha
        self.reset()

    def reset(self):
        self._cov = None        # running mean of the trace-normalised covariance -> gain
        self._phase = None      # running mean of the per-report phase estimates  -> phase
        self.n_reports = 0

    def update(self, R):
        """Add one covariance report (M x M). Returns the calibration vector
        [gain_dB (M), phase_deg (M)], with phase 0 where it is not observable
        (see phase_seen)."""
        Rn = R / (np.real(np.trace(R)) / R.shape[0])     # trace normalisation
        a = self.alpha
        self._cov = Rn.copy() if self._cov is None else (1 - a) * self._cov + a * Rn
        _, ph, coh = calibration_vector(Rn)
        if coh >= COHERENCE_MIN:
            self._phase = ph.copy() if self._phase is None else (1 - a) * self._phase + a * ph
        self.n_reports += 1
        return self.vector()

    @property
    def phase_seen(self):
        return self._phase is not None

    def vector(self):
        if self._cov is None:
            return None
        g, p, _ = calibration_vector(self._cov)
        if self._phase is not None:
            p = self._phase
        return np.r_[g, np.nan_to_num(p)]


def name_antenna(vector, phase_seen=True):
    """From a calibration vector: the antenna furthest out, and every antenna's error.

    Returns dict(antenna, gain_db, phase_deg, distance) where distance is the per-antenna
    |gain| / 0.5 dB + |phase| / 5 deg. This is the rule that named the right antenna in
    72 of 72 faulty arrays on the benchmark.
    """
    v = np.asarray(vector, float)
    m = len(v) // 2
    g, p = v[:m], v[m:].copy()
    if not phase_seen:
        p[:] = np.nan
    dist = np.abs(g) / GAIN_UNIT_DB + np.nan_to_num(np.abs(p)) / PHASE_UNIT_DEG
    return dict(antenna=int(np.argmax(dist)), gain_db=g, phase_deg=p, distance=dist)


def locate(reports):
    """One call: the covariance reports of one array (oldest first, None = missing)
    -> dict(antenna, gain_db, phase_deg, distance, n_reports), or None if no report."""
    tr = ArrayTracker()
    for R in reports:
        if R is not None:
            tr.update(R)
    if tr.n_reports == 0:
        return None
    out = name_antenna(tr.vector(), tr.phase_seen)
    out["n_reports"] = tr.n_reports
    return out
