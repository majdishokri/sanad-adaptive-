"""Offline deterministic SANAD workflow: Adaptive, optional ULA LOCATE, CGPE, MFR.

CGPE/MFR backend must be installed separately (or bundled in the owner's private
integrated checkout). No learned head, model weights, live radio, or actuation.
"""
from dataclasses import dataclass
from typing import Optional
import numpy as np
from .core import validate_covariances
from .locate import locate

@dataclass(frozen=True)
class CorrectionPolicy:
    """Engineering study limits, NOT field-qualified thresholds."""
    max_gain_db: float = 1.0
    max_phase_deg: float = 10.0
    min_amplitude: float = 0.5
    max_relative_std: float = 0.10
    min_improvement: float = 1e-8
    max_pilot_age_s: float = 5.0
    def __post_init__(self):
        if not all(np.isfinite(v) and v > 0 for v in vars(self).values()):
            raise ValueError("All policy limits must be finite and positive")
        if self.min_amplitude >= 1 or self.max_relative_std >= 1:
            raise ValueError("Invalid amplitude/uncertainty limits")

def locate_ula(reports, *, ula_verified=False):
    """Specialist relative diagnostic; never a TX-chain calibration certificate."""
    if ula_verified is not True:
        return {"status": "NOT_APPLICABLE_UNVERIFIED_ULA"}
    try:
        frames = validate_covariances(np.stack([x for x in reports if x is not None]))
        if frames.shape[1] < 3:
            return {"status": "ABSTAIN_UNDERIDENTIFIED"}
        with np.errstate(divide="raise", invalid="raise", over="raise"):
            result = locate(frames)
        if not np.isfinite(result["gain_db"]).all() or not np.isfinite(result["distance"]).all():
            raise ValueError("nonfinite structural fit")
        return {"status": "RELATIVE_DIAGNOSTIC_ONLY", **result}
    except (ValueError, FloatingPointError, np.linalg.LinAlgError) as e:
        return {"status": "ABSTAIN_LOCATE", "reason": str(e)}

def _stop(reason, **extra):
    return {"status": reason, "weights": None, "radio_commands_sent": False, **extra}

def propose_correction(decision, *, array_id, H, Y, W0, constraints, pilots,
                       reference_id, current_timestamp_s, mapping_verified=False,
                       confirmed_outage=False, policy=None):
    """One narrowband offline proposal. H, pilots, weights and decision must use
    the same independently verified chain ordering. Operator-confirmed outage
    is a separate route when covariance validation cannot score a dead chain.
    Never use LOCATE relative estimates as an absolute CGPE measurement.
    """
    if mapping_verified is not True:
        return _stop("ABSTAIN_UNVERIFIED_MAPPING")
    policy = policy or CorrectionPolicy()
    try:
        from sanad_mfr import (estimate_complex_gain, RecoveryProblem, solve,
                               PowerConstraints, ReferencePilots)
        from sanad_mfr import CalibrationAbstention
        from sanad_mfr.core import InvalidRecoveryProblem, ProjectionFailure
    except ImportError:
        return _stop("ABSTAIN_RECOVERY_BACKEND_NOT_INSTALLED")
    try:
        if not isinstance(constraints, PowerConstraints) or not isinstance(pilots, ReferencePilots):
            return _stop("ABSTAIN_INVALID_BACKEND_INPUT")
        h, y, w = (np.asarray(z, dtype=complex) for z in (H, Y, W0))
        n = constraints.n_elements
        if h.ndim != 2 or w.ndim != 2 or h.shape[1] != n or w.shape[0] != n or y.shape != (h.shape[0], w.shape[1]) or not all(np.isfinite(z).all() for z in (h,y,w)):
            return _stop("ABSTAIN_SCHEMA")
        disabled = np.asarray(constraints.disabled_mask, dtype=bool)
        if disabled.any() and confirmed_outage is not True:
            return _stop("ABSTAIN_OUTAGE_NOT_CONFIRMED")
        if confirmed_outage is True and not disabled.any():
            return _stop("ABSTAIN_MISSING_CONFIRMED_DISABLED_MASK")
        if decision is None:
            if confirmed_outage is not True:
                return _stop("ABSTAIN_NO_DETECTION")
            targets = disabled.copy()
        else:
            if decision.get("array_id") != array_id or decision.get("elements") != n:
                return _stop("ABSTAIN_DECISION_IDENTITY")
            if decision.get("channel_shift") or decision.get("quality") == "relative_calibration_underidentified":
                return _stop("ABSTAIN_CHANNEL_OR_IDENTIFIABILITY")
            targets = np.asarray(decision.get("alerts"), dtype=bool)
            if targets.shape != (n,):
                return _stop("ABSTAIN_DECISION_SCHEMA")
            if not targets.any() and confirmed_outage is not True:
                return _stop("NO_PERSISTENT_ALERT")
        if not isinstance(reference_id,str) or not reference_id or not np.isfinite(current_timestamp_s):
            return _stop("ABSTAIN_REFERENCE")
        estimate = estimate_complex_gain(pilots, robust=True)
        age = current_timestamp_s - estimate.timestamp_s
        if estimate.reference_id != reference_id or not 0 <= age <= policy.max_pilot_age_s:
            return _stop("ABSTAIN_STALE_OR_MISMATCHED_REFERENCE")
        g, sigma = estimate.gain, estimate.absolute_complex_std
        if g.shape != (n,) or not np.isfinite(g).all() or not np.isfinite(sigma).all():
            return _stop("ABSTAIN_CALIBRATION_SCHEMA")
        alive = ~disabled
        if not alive.any():
            return _stop("ABSTAIN_NO_SURVIVING_CHAINS")
        if np.any(np.abs(g[alive]) - 3*sigma[alive] < policy.min_amplitude) or np.any(sigma[alive] / np.abs(g[alive]) > policy.max_relative_std):
            return _stop("ABSTAIN_UNCERTAIN_OR_SEVERE_LIVE_CHAIN")
        error = lambda x: float(np.linalg.norm(h @ (g[:,None]*x) - y)**2)
        baseline_error = error(w)
        if disabled.any():
            problem = RecoveryProblem(H=h, g=g, Y=y, W0=w, constraints=constraints,
                                      gain_uncertainty_std=sigma, uncertainty_penalty=1.)
            result = solve(problem, "fista", tol=1e-6, max_iter=1600)
            if result.status != "converged" or not result.feasible or not np.isfinite(result.fixed_point_residual) or result.fixed_point_residual > 1e-4:
                return _stop("ABSTAIN_SOLVER")
            proposal = result.weights
            mode = "REDISTRIBUTION"
        else:
            if np.any(np.abs(estimate.gain_db[targets]) > policy.max_gain_db) or np.any(np.abs(estimate.phase_degrees[targets]) > policy.max_phase_deg):
                return _stop("ABSTAIN_OUTSIDE_SMALL_DRIFT_POLICY")
            proposal = w.copy()
            proposal[targets] /= g[targets,None]
            mode = "COMPENSATION"
        proposed_error = error(proposal)
        if constraints.max_violation(proposal) >= 1e-6 or not np.isfinite(proposed_error):
            return _stop("ABSTAIN_POWER_OR_UPDATE_LIMIT")
        if baseline_error - proposed_error <= policy.min_improvement:
            return _stop("ABSTAIN_NO_MODELLED_IMPROVEMENT")
        return {"status": "OFFLINE_PROPOSAL", "mode": mode, "weights": proposal,
                "calibration": estimate.summary(), "model_error_before": baseline_error,
                "model_error_after": proposed_error, "radio_commands_sent": False,
                "hardware_performance_verified": False}
    except (CalibrationAbstention, InvalidRecoveryProblem, ProjectionFailure,
            ValueError, TypeError, FloatingPointError, np.linalg.LinAlgError) as e:
        return _stop("ABSTAIN_INVALID_OR_UNSAFE_INPUT", reason=str(e))
