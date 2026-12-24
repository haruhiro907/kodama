"""Common numeric stream checks Rust EWMA against Python research formula."""
from pathlib import Path
import json,random,math,subprocess,sys
root=Path(__file__).resolve().parents[1];exe=root/'target/release'/('kce-cli.exe' if sys.platform=='win32' else 'kce-cli')
p=subprocess.Popen([str(exe),'serve'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
def rpc(method,data=None):
    p.stdin.write(json.dumps(dict(method=method,data=data))+'\n');p.stdin.flush();r=json.loads(p.stdout.readline());assert r['ok'],r;return r['data']
rng=random.Random(123);mean=0.;variance=1.;count=0;alarms=0
try:
    for t in range(250):
        x=max(0.,rng.gauss(5,1))+(30. if t%47==40 else 0.);explicit=t==3
        z=abs(x-mean)/math.sqrt(max(variance,1.)) if count>=20 else 0.
        alarm=explicit or z>4.
        if not alarm:
            d=x-mean
            if count==0:mean=x;variance=1.
            else:mean+=.08*d;variance=.92*(variance+.08*d*d)
            count+=1
        rpc('observe',dict(source_id=None,food_available=False,user_present=False,file_changes=x,resource_load=.2,security_warning=explicit))
        assert (rpc('get_state')['fear']==.8)==alarm,dict(t=t,z=z)
        alarms+=alarm
    print(f'Rust/Python EWMA parity PASS: 250 observations, {alarms} alarms')
finally:p.stdin.close();p.wait(timeout=5)
