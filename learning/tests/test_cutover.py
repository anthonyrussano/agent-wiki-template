import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
spec=importlib.util.spec_from_file_location('cutover',Path(__file__).resolve().parents[1]/'deploy/cutover.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)

class CutoverTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.caddy=self.root/'Caddyfile';self.caddy.write_text('wiki unchanged\nlearning token TCP\n')
        self.candidate=self.root/'candidate';self.candidate.write_text('wiki unchanged\nlearning trusted Unix\n')
        self.old={'revision':'a'*40,'image':'agent-learning:'+'a'*40,'access_mode':'token'}
        self.events=[];outer=self
        class Release:
            root=outer.root
            state=outer.root/'state.json'
            def write(self,path,text):Path(path).write_text(text)
            def deploy(self,revision,mode):
                outer.events.append(('deploy',mode));value={'revision':revision,'image':'agent-learning:'+revision,'access_mode':mode}
                self.write(self.state,json.dumps(value));return value
            def compose(self,image,mode):outer.events.append(('compose',mode))
            def verify(self,revision,mode):outer.events.append(('verify',mode))
        self.release=Release();self.release.state.write_text(json.dumps(self.old))
        class TestCutover(module.Cutover):
            fail=False;fail_recovery=False
            def run(self,*args):return ''
            def reload(self):outer.events.append(('reload',self.caddy.read_text()))
            def verify_public(self,revision,mode):
                outer.events.append(('public',mode))
                if (self.fail and mode=='trusted-lan') or (self.fail_recovery and mode=='token'):raise RuntimeError('synthetic verify failure')
        self.transition=TestCutover(self.release,self.caddy)
    def test_failed_mode_transport_change_restores_caddy_image_mode_and_environment(self):
        self.transition.fail=True
        with self.assertRaises(RuntimeError):self.transition.deploy('b'*40,'trusted-lan',self.candidate)
        self.assertEqual(self.caddy.read_text(),'wiki unchanged\nlearning token TCP\n')
        self.assertEqual(json.loads(self.release.state.read_text()),self.old)
        self.assertIn(self.old['image'],(self.root/'release.env').read_text())
        self.assertIn(('compose','token'),self.events)
        self.assertFalse(self.transition.marker.exists())
    def test_failed_recovery_retains_marker_and_blocks_another_transition(self):
        self.transition.fail=True;self.transition.fail_recovery=True
        with self.assertRaises(RuntimeError):self.transition.deploy('b'*40,'trusted-lan',self.candidate)
        self.assertTrue(self.transition.marker.exists())
        with self.assertRaises(RuntimeError):self.transition.deploy('c'*40,'trusted-lan',self.candidate)
        self.transition.fail_recovery=False;self.transition.recover()
        self.assertFalse(self.transition.marker.exists())
    def test_success_keeps_exact_mode_and_matching_route(self):
        result=self.transition.deploy('b'*40,'trusted-lan',self.candidate)
        self.assertTrue(result['public_https_verified'])
        self.assertIn('trusted Unix',self.caddy.read_text())
        self.assertFalse(self.transition.marker.exists())
