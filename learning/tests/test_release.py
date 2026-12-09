import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
spec=importlib.util.spec_from_file_location('release',Path(__file__).resolve().parents[1]/'deploy/release.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)

class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.events=[];self.fail_candidate=False;self.fail_switch=False;self.fail_rollback=False
        outer=self
        class Fake(module.Release):
            def run(self,*cmd,**kw):return 'b'*40
            def candidate(self,image,mode='token'):
                outer.events.append('candidate')
                if outer.fail_candidate:raise RuntimeError('candidate failed')
            def compose(self,image,mode='token'):outer.events.append(image)
            def verify(self,revision,origin=None,mode='token'):
                if outer.fail_switch and revision=='b'*40:raise RuntimeError('post switch failed')
                if outer.fail_rollback and revision=='a'*40:raise RuntimeError('rollback failed')
        self.release=Fake(self.root,self.root/'state.json')
        self.old={'revision':'a'*40,'image':'agent-learning:'+'a'*40,'previous':None}
        self.release.state.write_text(json.dumps(self.old))
    def test_candidate_failure_does_not_switch(self):
        self.fail_candidate=True
        with self.assertRaises(RuntimeError):self.release.deploy('b'*40)
        self.assertEqual(self.events,['candidate']);self.assertFalse((self.root/'pending.json').exists())
    def test_failed_switch_rolls_back_and_preserves_state(self):
        self.fail_switch=True
        with self.assertRaises(RuntimeError):self.release.deploy('b'*40)
        self.assertEqual(self.events[-1],self.old['image'])
        self.assertEqual(json.loads(self.release.state.read_text()),self.old)
        self.assertFalse((self.root/'pending.json').exists())
    def test_failed_rollback_keeps_recovery_marker(self):
        self.fail_switch=True;self.fail_rollback=True
        with self.assertRaises(RuntimeError):self.release.deploy('b'*40)
        self.assertTrue((self.root/'pending.json').exists())
        self.fail_rollback=False;self.release.recover()
        self.assertFalse((self.root/'pending.json').exists())
    def test_exact_revision_success_and_pending_recovery_guard(self):
        value=self.release.deploy('b'*40)
        self.assertEqual(value['revision'],'b'*40)
        self.assertIn(value['image'],(self.root/'release.env').read_text())
        with self.assertRaises(ValueError):self.release.deploy('main')
        (self.root/'pending.json').write_text('{}')
        with self.assertRaises(RuntimeError):self.release.deploy('b'*40)
