"""Deterministic synthetic monitoring streams. No malware or OS access."""
import random,math,statistics,json
from collections import deque
from pathlib import Path

def score(method,series):
    warm=[];mean=0.;variance=1.;count=0;tp=fp=tn=fn=0
    for value,label in series:
        if method=='ewma': z=abs(value-mean)/math.sqrt(max(variance,1.)) if count>=20 else 0.
        elif method=='window': z=abs(value-statistics.mean(warm))/max(statistics.stdev(warm),1.) if len(warm)>=20 else 0.
        else:z=abs(value-mean)/math.sqrt(max(variance/max(count-1,1),1.)) if count>=20 else 0.
        alarm=z>4.
        if label and alarm:tp+=1
        elif label:fn+=1
        elif alarm:fp+=1
        else:tn+=1
        if not alarm:
            if method=='ewma':
                d=value-mean
                if count==0:mean=value;variance=1.
                else:mean+=.08*d;variance=.92*(variance+.08*d*d)
            elif method=='window':
                warm.append(value)
                if len(warm)>40:warm.pop(0)
            else:
                d=value-mean;mean+=d/(count+1);variance+=d*(value-mean)
            count+=1
    p=tp/(tp+fp) if tp+fp else 0.;r=tp/(tp+fn) if tp+fn else 0.
    return dict(tp=tp,fp=fp,tn=tn,fn=fn,precision=p,recall=r,f1=2*p*r/(p+r) if p+r else 0.,false_positive_rate=fp/(fp+tn))

def main():
    rows=[]
    for seed in range(10):
        rng=random.Random(seed);series=[]
        for t in range(1000):
            label=t>=30 and t%83 in (0,1,2)
            # Include benign gradual drift and only a subset of conspicuous spikes.
            baseline=6.+max(0,t-500)*.008
            series.append((max(0.,rng.gauss(baseline,1.5))+(rng.choice([4.,8.,40.]) if label else 0.),label))
        for method in ['ewma','window','online_z']:
            rows.append(dict(seed=seed,method=method,**score(method,series)))
    Path(__file__).with_name('results').joinpath('immune.json').write_text(json.dumps({'note':'Python EWMA mirrors Rust detector; other detectors research only; alpha=.08 threshold=4 warmup=20; no tuning against these labels','rows':rows},indent=2)+'\n')
if __name__=='__main__':main()
