"""Real CLI IPC integration and checkpoint replay; standard library only."""
from pathlib import Path
import json,subprocess,sys
root=Path(__file__).resolve().parents[1]
exe=root/'target/release'/('kce-cli.exe' if sys.platform=='win32' else 'kce-cli')
c=json.loads(subprocess.check_output([str(exe),'config'],text=True));c['readable_ids']=['sample'];c['nest_ids']=['nest']
p=subprocess.Popen([str(exe),'serve'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,encoding='utf-8')
def rpc(method,data=None):
    p.stdin.write(json.dumps(dict(method=method,data=data),ensure_ascii=False)+'\n');p.stdin.flush()
    v=json.loads(p.stdout.readline());assert v['ok'],v
    return v['data']
try:
    rpc('initialize',c)
    assert rpc('get_state')['knowledge']==0
    rpc('ingest_text',dict(source_id='sample',text='森のこだま。森のこだま。森のこだま。',export_approved_terms=['こだま']))
    assert rpc('get_state')['knowledge']>0
    rpc('observe',dict(source_id='sample',food_available=True,user_present=True,file_changes=5.,resource_load=.2,security_warning=False))
    intents=rpc('tick',1.)
    checkpoint=rpc('save')
    for intent in intents:rpc('feedback',dict(intent_id=intent['id'],success=True,effectiveness=.8))
    after=rpc('save')
    rpc('load',checkpoint)
    for intent in intents:rpc('feedback',dict(intent_id=intent['id'],success=True,effectiveness=.8))
    assert after==rpc('save')
    assert set(rpc('bone')['vocabulary'])<= {'こだま'}
    assert rpc('get_emotion')['reason']
    schema=json.loads(subprocess.check_output([str(exe),'schema'],text=True))
    assert len(schema['definitions'])>=15
    assert schema==json.loads((root/'schemas/kce-v0.1.schema.json').read_text())
    print('IPC smoke: initialize, local learning, action/result, exact restore, safe bone, schema PASS')
finally:
    p.stdin.close();p.wait(timeout=5)
