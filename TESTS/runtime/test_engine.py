import tempfile
import unittest
from pathlib import Path
from RUNTIME.engine import gate, run, load, WEIGHTS

class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        (self.root/'REGISTRY').mkdir(); (self.root/'SKILLS').mkdir(); (self.root/'CORE').mkdir()
        for name in ('quality-control','skill-router','multi-expert-orchestration','final-audit'):
            (self.root/'CORE'/f'{name}.md').write_text('fixture')
        (self.root/'REGISTRY'/'skills-registry.yml').write_text('''registry_version: fixture
default_qc_threshold: 90
max_improvement_rounds: 4
critical_issue_blocks_pass: true
skills:
- {id: example, version: '1', status: active, path: SKILLS/example.md, triggers: [coding]}
- {id: draft, version: '1', status: draft, path: SKILLS/draft.md, triggers: [security]}
''')
        (self.root/'SKILLS'/'example.md').write_text("---\nname: example\nversion: '1'\nstatus: active\n---\nfixture")
        self.audit=dict(scores=list(WEIGHTS),open_findings=[],evidence_complete=True,regression_clear=True,audit_approved=True,technical_gate='PASS',domain_gate='PASS')
    def test_clean(self): self.assertEqual(gate(self.audit,1),'PASS')
    def test_major(self): self.assertEqual(gate(dict(self.audit,open_findings=['Major']),1),'NOT PASS')
    def test_low_score(self): self.assertEqual(gate(dict(self.audit,scores=[0]*7),1),'NOT PASS')
    def test_round_cap(self): self.assertEqual(gate(self.audit,5),'NOT PASS')
    def test_domain(self): self.assertEqual(gate(dict(self.audit,domain_gate='NOT RUN'),1),'NOT PASS')
    def test_evidence(self): self.assertEqual(gate(dict(self.audit,evidence_complete=False),1),'NOT PASS')
    def test_blocked(self): self.assertEqual(gate(dict(self.audit,blocked=True),1),'BLOCKED')
    def test_draft(self):
        with self.assertRaises(ValueError): load(self.root,['security'])
    def test_mock(self):
        result=run(self.root,'fixture',['coding'],self.root/'out')
        self.assertEqual(result['synthetic_gate'],'PASS'); self.assertEqual(result['release_status'],'UNVERIFIED')
        self.assertEqual(len(result['events']),9)
    def test_budget(self): self.assertEqual(run(self.root,'fixture',['coding'],self.root/'out',1)['release_status'],'BLOCKED')
    def test_no_overwrite(self):
        with self.assertRaises(FileExistsError): run(self.root,'fixture',['coding'],self.root)
