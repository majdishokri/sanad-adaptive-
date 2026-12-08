"""Deterministic synthetic demonstration; not measured RF evidence."""
import json
import numpy as np
from sanad_adaptive import AdaptiveCore

def covariance(m, seed):
    rng = np.random.default_rng(seed)
    common = rng.normal(size=(1, 30)) + 1j * rng.normal(size=(1, 30))
    private = rng.normal(size=(m, 30)) + 1j * rng.normal(size=(m, 30))
    h = (1.2 * common + .5 * private) / np.sqrt(2)
    return h @ h.conj().T / h.shape[1] + np.eye(m) * .10

def perturb(c, n, seed):
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n):
        g = rng.normal(0, .012, len(c))
        p = rng.normal(0, .12, len(c))
        d = 10 ** (g / 20) * np.exp(1j * np.deg2rad(p))
        out.append(d[:, None] * c * d[None, :].conj())
    return np.array(out)

def main():
    base = {"array_4": covariance(4, 1), "array_8": covariance(8, 2)}
    core = AdaptiveCore()
    core.register_many(
        {name: perturb(c, 28, 100+i) for i, (name, c) in enumerate(base.items())},
        {name: perturb(c, 20, 200+i) for i, (name, c) in enumerate(base.items())},
    )
    healthy = core.evaluate(base)
    d = np.ones(8, dtype=complex)
    d[1] = 10 ** (.8 / 20) * np.exp(1j * np.deg2rad(8))
    challenge = dict(base)
    challenge["array_8"] = d[:, None] * base["array_8"] * d[None, :].conj()
    for _ in range(6):
        decision = core.evaluate(challenge)
    print(json.dumps({"evidence_level": "synthetic demonstration only",
                      "baseline_alerts": {k: v["alerts"] for k, v in healthy["decisions"].items()},
                      "challenge_alerts": {k: v["alerts"] for k, v in decision["decisions"].items()},
                      "challenge_status": {k: v["status"] for k, v in decision["decisions"].items()},
                      "injected_target": ["array_8", 1]}, indent=2))

if __name__ == "__main__":
    main()
