import unittest
import test_engine
from RUNTIME.engine import run, MockAdapter

class UpgradeTests(unittest.TestCase):
    setUp = test_engine.RuntimeTests.setUp
    def test_auto_route(self):
        # fixture uses coding trigger rather than production programming trigger
        from RUNTIME.routing import route
        s,l=route('Viết mã nguồn Python runtime',[{'id':'coding-master','status':'active','triggers':['programming']}])
        self.assertEqual((s['id'],l),('coding-master','FULL'))
    def test_invalid_judge(self):
        class Bad(MockAdapter):
            def call(self,role,packet):
                return {'selected':-1} if role=='judge' else super().call(role,packet)
        self.assertEqual(run(self.root,'fixture',['coding'],self.root/'out',adapter=Bad())['release_status'],'BLOCKED')
    def test_failed_recheck_and_round_cap(self):
        class Bad(MockAdapter):
            def call(self,role,packet):
                return {'regression_clear':False} if role=='recheck' else super().call(role,packet)
        r=run(self.root,'fixture',['coding'],self.root/'out',adapter=Bad())
        self.assertEqual((r['synthetic_gate'],r['rounds'],len(r['events'])),('NOT PASS',4,21))
    def test_isolation(self):
        class Mutating(MockAdapter):
            def call(self,role,packet):
                if role in ('domain','evidence','outcome','adversarial'):
                    if 'leak' in packet: raise ValueError('leak')
                    packet['leak']=True
                return super().call(role,packet)
        self.assertEqual(run(self.root,'fixture',['coding'],self.root/'out',adapter=Mutating())['synthetic_gate'],'PASS')
