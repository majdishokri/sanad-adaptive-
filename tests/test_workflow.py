import numpy as np
from sanad_adaptive.workflow import locate_ula, propose_correction, CorrectionPolicy

def test_unverified_geometry_abstains():
    assert locate_ula([np.eye(4,dtype=complex)])["status"] == "NOT_APPLICABLE_UNVERIFIED_ULA"

def test_relative_locate_gain():
    d=np.array([1.,1.,1.1,1.])
    c=d[:,None]*np.eye(4,dtype=complex)*d[None,:]
    result=locate_ula([c]*4,ula_verified=True)
    assert result["status"]=="RELATIVE_DIAGNOSTIC_ONLY"
    assert result["antenna"]==2

def test_mapping_gate_before_backend():
    r=propose_correction(None,array_id="a",H=None,Y=None,W0=None,constraints=None,
                         pilots=None,reference_id="ref",current_timestamp_s=1.)
    assert r["status"]=="ABSTAIN_UNVERIFIED_MAPPING" and r["weights"] is None

def test_policy_rejects_invalid_limits():
    import pytest
    with pytest.raises(ValueError): CorrectionPolicy(min_amplitude=0.)
