"""Offline MVP. Mock execution never authorizes real-world release."""
import hashlib
import json
from pathlib import Path
import yaml
from .routing import route
from copy import deepcopy

WEIGHTS = (25, 20, 15, 15, 10, 10, 5)
ROLES = ('domain', 'evidence', 'outcome', 'adversarial')


def gate(a, rounds):
    if not isinstance(a, dict):
        return 'NOT PASS'
    if a.get('blocked') is True:
        return 'BLOCKED'
    scores = a.get('scores')
    if (not isinstance(scores, list) or len(scores) != 7 or
        any(type(s) is not int or not 0 <= s <= w for s,w in zip(scores, WEIGHTS)) or
        sum(scores) < 90 or type(rounds) is not int or not 1 <= rounds <= 4):
        return 'NOT PASS'
    if a.get('open_findings') != [] or any(a.get(k) is not True for k in
        ('evidence_complete','regression_clear','audit_approved')):
        return 'NOT PASS'
    if any(a.get(k) != 'PASS' for k in ('technical_gate','domain_gate')):
        return 'NOT PASS'
    return 'PASS WITH NOTES' if a.get('notes') else 'PASS'


def load(root, triggers, brief=""):
    root = Path(root).resolve()
    def read(path):
        p = (root / path).resolve()
        if not p.is_relative_to(root):
            raise ValueError('path escapes repository')
        data = p.read_bytes()
        return data.decode(), hashlib.sha256(data).hexdigest()
    raw, digest = read('REGISTRY/skills-registry.yml')
    reg = yaml.safe_load(raw)
    if (reg['default_qc_threshold'],reg['max_improvement_rounds'],reg['critical_issue_blocks_pass']) != (90,4,True):
        raise ValueError('unsupported CORE policy')
    entries = reg['skills']
    if len({s['id'] for s in entries}) != len(entries):
        raise ValueError('duplicate skill')
    s, level = route(brief, entries, triggers)
    body, sha=read(s['path'])
    meta=yaml.safe_load(body.split('---',2)[1])
    if any(meta[k]!=v for k,v in [('name',s['id']),('version',s['version']),('status','active')]):
        raise ValueError('skill metadata mismatch')
    core={p.name:read(str(p.relative_to(root))) for p in sorted((root/'CORE').glob('*.md'))}
    if not {'quality-control.md','skill-router.md','multi-expert-orchestration.md','final-audit.md'} <= core.keys():
        raise ValueError('missing CORE')
    return {'level':level,'registry_version':reg['registry_version'],'registry_sha256':digest,'skill':s['id'],'skill_version':s['version'],'skill_sha256':sha,'core_hashes':{k:v[1] for k,v in core.items()},'source_mode':'LOCAL_SNAPSHOT_UNVERIFIED'}, {'skill':body,'core':{k:v[0] for k,v in core.items()}}


class MockAdapter:
    """Deterministic synthetic responses; no network or paid calls."""
    def call(self, role, packet):
        if role in ROLES:
            return {'artifact': 'Synthetic candidate: '+role}
        if role=='judge':
            return {'selected':0}
        if role=='critic':
            return {'findings':[]}
        if role=='editor':
            return {'artifact':packet['artifact']}
        if role=='recheck':
            return {'regression_clear':True}
        if role=='auditor':
            return {'scores':list(WEIGHTS),'open_findings':[], 'evidence_complete':True,'regression_clear':True,'audit_approved':True,'technical_gate':'PASS','domain_gate':'PASS'}
        raise ValueError('unknown role')


def run(root, brief, triggers, output, max_calls=36, *, adapter=None):
    """Mock-only execution; no tool actions, no publication, no real approval."""
    if not isinstance(brief,str) or not brief.strip() or type(max_calls) is not int or max_calls<0:
        raise ValueError('invalid input')
    out=Path(output)
    out.mkdir(parents=True,exist_ok=False)
    ledger={'mode':'MOCK_SYNTHETIC','release_status':'UNVERIFIED','rounds':0,'events':[], 'cost':0,'token_usage':None}
    adapter=adapter if adapter is not None else MockAdapter()
    def call(role,packet):
        if len(ledger['events'])>=max_calls:
            raise RuntimeError('call budget exhausted')
        result=adapter.call(role,deepcopy(packet))
        ledger['events'].append({'role':role,'round':ledger['rounds'],'response':result,'response_sha256':hashlib.sha256(json.dumps(result,sort_keys=True).encode()).hexdigest()})
        return result
    try:
        source, instructions=load(root,triggers,brief)
        ledger['source']=source
        ledger['skill_state']={'selected':True,'loaded':True,'applied':False,'verified':False}
        packet={'brief':brief,'instructions':instructions}
        artifact=None
        for round_no in range(1,5):
            ledger['rounds']=round_no
            if round_no==1:
                candidates=[call(role,packet) for role in ROLES]
                if any(not isinstance(c.get('artifact'),str) or not c['artifact'].strip() for c in candidates):
                    raise ValueError('invalid candidate')
                choice=call('judge',{'candidates':candidates})['selected']
                if type(choice) is not int or not 0<=choice<len(candidates):
                    raise ValueError('invalid judge selection')
                artifact=candidates[choice]['artifact']
            candidate=artifact
            findings=call('critic',{'artifact':artifact})['findings']
            artifact=call('editor',{'artifact':artifact,'findings':findings})['artifact']
            checks=call('recheck',{'artifact':artifact,'findings':findings})
            audit=call('auditor',{'artifact':artifact,'checks':checks})
            if not isinstance(findings,list) or not isinstance(artifact,str) or not artifact.strip():
                raise ValueError('invalid review response')
            if findings or checks.get('regression_clear') is not True:
                audit=dict(audit,regression_clear=False)
            ledger['synthetic_gate']=gate(audit,round_no)
            ledger['candidate_sha256']=hashlib.sha256(candidate.encode()).hexdigest()
            ledger['artifact_sha256']=hashlib.sha256(artifact.encode()).hexdigest()
            (out/f'round-{round_no}.txt').write_text(artifact,encoding='utf-8')
            if ledger['synthetic_gate'] in ('PASS','PASS WITH NOTES','BLOCKED'):
                break
    except (OSError,ValueError,KeyError,TypeError,IndexError,AttributeError,RuntimeError,yaml.YAMLError) as exc:
        ledger['release_status']='BLOCKED'
        ledger['error_type']=type(exc).__name__
    finally:
        (out/'ledger.json').write_text(json.dumps(ledger,indent=2),encoding='utf-8')
    return ledger
