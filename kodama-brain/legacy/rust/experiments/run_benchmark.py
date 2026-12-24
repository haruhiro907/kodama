"""Run the Rust implementation; Python provides orchestration, not a surrogate model."""
from pathlib import Path
import sys, subprocess, time, platform, json, hashlib, datetime
try: import resource
except ImportError: resource=None
root=Path(__file__).resolve().parents[1]
name=sys.argv[1] if len(sys.argv)>1 else 'dev_baseline'
split=sys.argv[2] if len(sys.argv)>2 else 'dev'
steps=sys.argv[3] if len(sys.argv)>3 else '400'
exe=root/'target/release'/('kce-cli.exe' if sys.platform=='win32' else 'kce-cli')
if (root/f'experiments/results/{name}.jsonl').exists():
    raise SystemExit('Result already exists; choose a new output name to preserve prior experiments')
source_hashes={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((root/'crates').rglob('*.rs'))}
start=time.perf_counter()
with (root/f'experiments/results/{name}.jsonl').open('w') as out:
    subprocess.run([str(exe),'benchmark',split,steps],stdout=out,check=True)
r=resource.getrusage(resource.RUSAGE_CHILDREN) if resource else None
meta={'timestamp_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'platform':platform.platform(),'python':sys.version,'rustc':subprocess.check_output(['rustc','--version'],text=True).strip(),'command':[str(exe),'benchmark',split,steps],'elapsed_s':time.perf_counter()-start,'child_user_s':r.ru_utime if r else None,'child_system_s':r.ru_stime if r else None,'peak_rss_bytes':(r.ru_maxrss if sys.platform=='darwin' else r.ru_maxrss*1024) if r else None,'executable_sha256':hashlib.sha256(exe.read_bytes()).hexdigest(),'source_sha256':source_hashes}
assert source_hashes=={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((root/'crates').rglob('*.rs'))}, 'sources changed during run'
(root/f'experiments/results/{name}.metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
print(json.dumps({k:v for k,v in meta.items() if k!='source_sha256'},indent=2))
