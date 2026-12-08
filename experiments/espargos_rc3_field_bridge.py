#!/usr/bin/env python3
"""ESPARGOS-0001 measured-CSI compatibility pilot for SANAD Network.

Uses *real* ESPARGOS CSI when supplied/downloaded, with controlled mathematical
D R D^H injections only for a synthetic-fault challenge. This is NOT inference
by frozen SANAD RC3, which requires 7 Sionna-derived arrays and 300 reports.
No model weights, calibrated thresholds, or GitHub frozen branches are modified.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, os, time, math
from pathlib import Path
from dataclasses import dataclass
from typing import Optional
import numpy as np

URLS = {
    "static_middle": "https://darus.uni-stuttgart.de/api/access/datafile/:persistentId?persistentId=doi%3A10.18419%2Fdarus-4352%2F10",
    "walking_nearby": "https://darus.uni-stuttgart.de/api/access/datafile/:persistentId?persistentId=doi%3A10.18419%2Fdarus-4352%2F11",
}
DATASET_PAGE = "https://espargos.net/datasets/data/espargos-0001/"
EXPECTED_COUNT = {"static_middle": 2067, "walking_nearby": 2661}
ARRAY_NAMES = ("North", "South", "West", "East")
WINDOW = 16                     # ~0.13 s at measurement sampling, NOT 15-minute reports
CAL_TRAIN_FRAC = 0.30
CAL_THRESHOLD_FRAC = 0.30
QUANTILE = 0.99                # determined from clean calibration blocks ONLY
GAIN_UNIT_DB = 0.5             # merely a physically interpretable score scale
PHASE_UNIT_DEG = 5.0
FAULT_PROFILES = ((0.3, 3.), (0.5, 5.), (0.8, 8.), (0.5, 0.), (0., 5.))


def sha256(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for c in iter(lambda:f.read(1 << 20),b''):h.update(c)
    return h.hexdigest()


def download_file(url, destination):
    """Public Dataverse DOI / API; optional manually uploaded TFRecord supported."""
    import requests
    destination = Path(destination)
    if destination.exists() and destination.stat().st_size > 1000:
        print(f"Using existing {destination.name}: {destination.stat().st_size:,} bytes", flush=True)
        return
    dest = destination.with_suffix(destination.suffix + '.part')
    for attempt in range(4):
        try:
            with requests.get(url,stream=True,timeout=(30,120),headers={'User-Agent':'SANAD-RC3-ESPARGOS-Research/1.0'}) as r:
                r.raise_for_status()
                with dest.open('wb') as f:
                    for chunk in r.iter_content(chunk_size=1<<20):
                        if chunk:f.write(chunk)
                if dest.stat().st_size < 1_000_000:
                    raise ValueError(f"Unusually short dataset file: {dest.stat().st_size} bytes")
                dest.replace(destination)
                print(f"Downloaded {destination.name}: {destination.stat().st_size:,} bytes",flush=True)
                return
        except Exception as e:
            dest.unlink(missing_ok=True)
            if attempt==3:raise RuntimeError(
                f"Cannot download {destination.name} from DaRUS. Upload TFRecord manually "
                f"into data directory and retry; original URL: {url}. Error: {e}") from e
            time.sleep(min(20,3*2**attempt))


def read_real_covariances(path, *, max_records=None):
    """ESPARGOS-published TensorFlow schema: CSI (4,2,4,117) complex64."""
    import tensorflow as tf
    desc={k:tf.io.FixedLenFeature([],tf.string) for k in ('csi','pos','rssi','time')}
    rows=[]; timestamps=[]; rssi_means=[]; positions=[]
    dataset=tf.data.TFRecordDataset([str(path)])
    for idx, rec in enumerate(dataset):
        if max_records is not None and idx>=max_records:break
        obj=tf.io.parse_single_example(rec,desc)
        csi=tf.io.parse_tensor(obj['csi'],out_type=tf.complex64).numpy()
        if csi.shape != (4,2,4,117):raise ValueError(f"Unexpected CSI shape {csi.shape}")
        H=csi.reshape(4,8,117)
        if not np.isfinite(H).all():raise ValueError(f"Nonfinite CSI in record {idx}")
        # Frequency-averaged spatial CSI covariance; subcarriers are NOT independent snapshots.
        R=(H @ H.conj().transpose(0,2,1))/117.0
        rows.append(R.astype(np.complex64))
        positions.append(tf.io.parse_tensor(obj['pos'],out_type=tf.float64).numpy())
        rssi_means.append(np.asarray(tf.io.parse_tensor(obj['rssi'],out_type=tf.float32).numpy()).mean(axis=(1,2)))
        timestamps.append(float(tf.io.parse_tensor(obj['time'],out_type=tf.float64).numpy()))
        if (idx+1)%1000==0:print(f"Read {idx+1} records from {Path(path).name}",flush=True)
    if not rows:raise ValueError(f"Empty data: {path}")
    R=np.stack(rows)
    return dict(cov=R, time=np.asarray(timestamps), pos=np.asarray(positions), rssi=np.asarray(rssi_means))


@dataclass(frozen=True)
class ArrayReference:
    power_db: np.ndarray
    covariance: np.ndarray
    phase_weight: np.ndarray


def make_reference(clean_cov):
    """Train ONLY on initial static record block. No test data or injected truth."""
    clean_cov=np.asarray(clean_cov)
    if clean_cov.ndim!=4 or clean_cov.shape[1:]!=(4,8,8):raise ValueError('Expected (N,4,8,8)')
    out=[]
    for a in range(4):
        cov=clean_cov[:,a]
        diag=np.real(np.diagonal(cov,axis1=-2,axis2=-1)).clip(min=1e-16)
        power_db=np.median(10*np.log10(diag),axis=0)
        base=np.mean(cov,axis=0)
        strength=np.abs(base)
        denom=np.sqrt(np.outer(np.real(np.diag(base)).clip(min=1e-12),np.real(np.diag(base)).clip(min=1e-12)))
        weight=np.minimum(strength/denom.clip(min=1e-12),1.0)
        np.fill_diagonal(weight,0.)
        out.append(ArrayReference(power_db.astype(float),base,weight))
    return out


def measure_array(cov, ref):
    """Only within-array phase comparisons, never across unsynchronized arrays."""
    cov=np.asarray(cov)
    if cov.ndim!=3 or cov.shape[1:]!=(8,8):raise ValueError('Expected (N,8,8)')
    diag=np.real(np.diagonal(cov,axis1=1,axis2=2)).clip(min=1e-16)
    db=10*np.log10(diag)-ref.power_db
    # Remove array-wide gain movement (the 8th antenna's share in the median).
    gain=db-np.median(db,axis=1,keepdims=True)
    # Covariance phases are invariant to a common capture-phase rotation.
    denom=np.maximum(np.abs(cov),1e-16)
    ref_denom=np.maximum(np.abs(ref.covariance),1e-16)
    phase_change=(cov/denom) * (np.conj(ref.covariance)/ref_denom)
    complex_vote=np.sum(phase_change*ref.phase_weight[None,:,:],axis=2)
    phase=np.rad2deg(np.angle(complex_vote))
    phase-=np.median(phase,axis=1,keepdims=True)
    return gain.astype(float),phase.astype(float)


def window_scores(cov,ref,window=WINDOW):
    gain,phase=measure_array(cov,ref)
    n=len(gain)//window
    if n<2:raise ValueError('Too few samples for windowing')
    gain=np.median(gain[:n*window].reshape(n,window,8),axis=1)
    phase=np.median(phase[:n*window].reshape(n,window,8),axis=1)
    score=np.hypot(gain/GAIN_UNIT_DB,phase/PHASE_UNIT_DEG)
    return score,gain,phase


def inject_covariance(cov,antenna,gain_db,phase_deg,onset):
    """Exact CSI injection equivalent: H_i'=10^(g/20)*exp(j theta)*H_i.

    Therefore R' = D R D^H, preserving measured multipath and noise structure.
    No real equipment modification is performed.
    """
    cov=np.asarray(cov)
    out=cov.copy()
    f=(10**(float(gain_db)/20.))*np.exp(1j*np.deg2rad(float(phase_deg)))
    out[onset:,antenna,:]*=f
    out[onset:,:,antenna]*=np.conj(f)
    return out


def summarize_false_alarms(blocks, threshold):
    score=np.concatenate(blocks,axis=0) # array block windows each
    return {
      'array_windows':int(score.shape[0]),
      'antenna_windows':int(score.size),
      'array_window_alarm_count':int(np.sum(np.max(score,axis=1)>threshold)),
      'antenna_window_alarm_count':int(np.sum(score>threshold)),
      'array_window_alarm_fraction':float(np.mean(np.max(score,axis=1)>threshold)),
      'antenna_window_alarm_fraction':float(np.mean(score>threshold)),
    }


def evaluate(clean,walk, static_sha,walking_sha, output, max_records=None):
    sta=clean['cov']; moving=walk['cov']
    n=len(sta); train_end=int(n*CAL_TRAIN_FRAC); threshold_end=int(n*(CAL_TRAIN_FRAC+CAL_THRESHOLD_FRAC))
    if min(train_end,threshold_end-train_end,n-threshold_end)<WINDOW*5:raise ValueError('Not enough data for frozen partitions')
    refs=make_reference(sta[:train_end])
    cal_blocks=[window_scores(sta[train_end:threshold_end,a],refs[a])[0] for a in range(4)]
    cal_array_max=np.concatenate([s.max(axis=1) for s in cal_blocks])
    threshold=float(np.quantile(cal_array_max,QUANTILE))
    # No touching moving or injected measurements when selecting the threshold.
    stacov=sta[threshold_end:]
    test=[window_scores(stacov[:,a],refs[a])[0] for a in range(4)]
    walks=[window_scores(moving[:,a],refs[a])[0] for a in range(4)]
    static_fpr=summarize_false_alarms(test,threshold)
    walking_fpr=summarize_false_alarms(walks,threshold)
    onset=len(stacov)//3
    onset_block=(onset//WINDOW)+1
    if onset_block>=min(len(t) for t in test):raise ValueError('No post-onset validation blocks')
    trials=[]
    for array in range(4):
        for ant in range(8):
            for gd,pd in FAULT_PROFILES:
                changed=inject_covariance(stacov[:,array],ant,gd,pd,onset)
                challenged=window_scores(changed,refs[array])[0]
                valid=challenged[onset_block:]
                baseline=test[array][onset_block:]
                target_flags=valid[:,ant]>threshold
                baseline_flags=baseline[:,ant]>threshold
                incremental=target_flags & ~baseline_flags
                other=np.ones(8,dtype=bool);other[ant]=False
                trials.append({
                    'array':ARRAY_NAMES[array],'array_index':array,'antenna_index':ant,
                    'injected_gain_db':float(gd),'injected_phase_deg':float(pd),
                    'post_onset_windows':int(len(valid)),
                    'target_alarm_any':bool(target_flags.any()),
                    'incremental_target_alarm_any':bool(incremental.any()),
                    'target_alarm_fraction':float(target_flags.mean()),
                    'incremental_target_alarm_fraction':float(incremental.mean()),
                    'neighbor_alarm_count':int((valid[:,other]>threshold).sum()),
                    'new_neighbor_alarm_count':int(((valid[:,other]>threshold)&~(baseline[:,other]>threshold)).sum()),
                    'latency_windows_incremental':int(np.flatnonzero(incremental)[0]) if incremental.any() else None,
                })
    profiles=[]
    for gd,pd in FAULT_PROFILES:
        tr=[x for x in trials if x['injected_gain_db']==gd and x['injected_phase_deg']==pd]
        profiles.append({'gain_db':gd,'phase_deg':pd,'trials':len(tr),
            'incremental_detection_fraction':float(np.mean([x['incremental_target_alarm_any'] for x in tr])),
            'target_detection_fraction':float(np.mean([x['target_alarm_any'] for x in tr])),
            'new_neighbor_alarms_across_trials_and_windows':int(sum(x['new_neighbor_alarm_count'] for x in tr))})
    duration={name:float(np.max(d['time'])-np.min(d['time'])) for name,d in [('static_middle',clean),('walking_nearby',walk)]}
    report={
        'status':'MEASURED_CSI_PILOT_WITH_SYNTHETIC_FAULTS_NOT_FROZEN_RC3_EVALUATION',
        'source':DATASET_PAGE,
        'datasets':{'static_middle':{'samples':int(len(sta)),'sha256':static_sha},
                    'walking_nearby':{'samples':int(len(moving)),'sha256':walking_sha}},
        'array_shape':'(4 arrays, 2x4 antenna elements, 117 OFDM subcarriers)',
        'frequency_ghz':2.462,
        'estimated_duration_seconds':duration,
        'covariance_definition':'R=(H H^H)/117 independently for each real ESPARGOS array',
        'phase_sync':'Within-array only; no cross-array phase comparisons',
        'calibration':{'train_sample_interval':[0,train_end], 'threshold_sample_interval':[train_end,threshold_end],
                        'static_test_sample_interval':[threshold_end,n], 'window_records':WINDOW,
                        'threshold_quantile':QUANTILE,'frozen_threshold_score':threshold,
                        'gain_score_unit_db':GAIN_UNIT_DB,'phase_score_unit_degrees':PHASE_UNIT_DEG},
        'untouched_static_false_alarms':static_fpr,
        'walking_nearby_false_alarms_assuming_no_hardware_fault':walking_fpr,
        'fault_injection':{'model':'D R D^H applied to measured CSI covariance','onset_samples_into_static_test':int(onset),
            'profiles':profiles,'total_trials':len(trials)},
        'limitations':[
           'This tests an exploratory 4-array CSI covariance detector, NOT frozen SANAD RC3 (7 arrays, 693+15 features).',
           'Digital injections are not observed hardware faults; target labels come from injected math.',
           'Measurement windows are about 0.13 seconds rather than 15-minute SANAD monitoring periods.',
           'A static or walking measurement is not a certified healthy-antenna label.',
           'Repeated windows and injection trials are correlated; frequencies are descriptive, not prospective confidence bounds.',
           'The calibration threshold was fixed using one real static run, not a cross-environment field certification.',
           'Phase is only synchronized inside each ESPARGOS array, never between arrays.',
           'Do not compare these detection rates numerically with the frozen Sionna 95.14% recall.'
        ],'research_only':True,'no_hardware_actuation':True,
    }
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    (output/'espargos_pilot_results.json').write_text(json.dumps(report,indent=2))
    with (output/'espargos_injection_trials.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(trials[0]));writer.writeheader();writer.writerows(trials)
    try:
        import matplotlib.pyplot as plt
        fig,axs=plt.subplots(2,1,figsize=(11,7),constrained_layout=True)
        for i,name in enumerate(ARRAY_NAMES):
            axs[0].plot(np.arange(len(test[i]))*WINDOW,test[i].max(axis=1),lw=1,label=name)
            axs[1].plot(np.arange(len(walks[i]))*WINDOW,walks[i].max(axis=1),lw=1,label=name)
        for a in axs:a.axhline(threshold,color='k',ls='--',label='calibration threshold');a.set_ylabel('Max array anomaly score');a.legend(ncol=3)
        axs[0].set_title('Real ESPARGOS static_middle (held-out; no digital fault)')
        axs[1].set_title('Real ESPARGOS walking_nearby (channel disturbance; no digital fault)')
        axs[1].set_xlabel(f'CSI record index, each score covers {WINDOW} records')
        fig.savefig(output/'espargos_real_csi_scores.png',dpi=150)
        plt.close(fig)
    except ImportError:
        pass
    print(json.dumps({'threshold':threshold,'static_false_alarms':static_fpr,'walking_false_alarms':walking_fpr,'profiles':profiles},indent=2),flush=True)
    print('Saved results to',output,flush=True)
    return report


def run(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data-dir',default='/content/espargos_data')
    p.add_argument('--out',default='/content/espargos_rc3_real_csi_pilot')
    p.add_argument('--no-download',action='store_true',help='Use manually supplied TFRecords')
    p.add_argument('--max-records',type=int,default=None,help='For format debugging only, NOT research reporting')
    args=p.parse_args(argv)
    d=Path(args.data_dir);d.mkdir(parents=True,exist_ok=True)
    files={k:d/f'espargos-0001-{("static_middle" if k=="static_middle" else "static_middle_with_person_walking_nearby")}.tfrecords' for k in URLS}
    for key,path in files.items():
        if not args.no_download:download_file(URLS[key],path)
        if not path.is_file():raise FileNotFoundError(f'{path} missing; download from {URLS[key]}')
    clean=read_real_covariances(files['static_middle'],max_records=args.max_records)
    walk=read_real_covariances(files['walking_nearby'],max_records=args.max_records)
    for name,data in [('static_middle',clean),('walking_nearby',walk)]:
        if args.max_records is None and len(data['cov'])!=EXPECTED_COUNT[name]:
            raise ValueError(f'Incorrect record count {name}: {len(data["cov"])} versus expected {EXPECTED_COUNT[name]}')
    return evaluate(clean,walk,sha256(files['static_middle']),sha256(files['walking_nearby']),args.out,max_records=args.max_records)


if __name__=='__main__':run()
