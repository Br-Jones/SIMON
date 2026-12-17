import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from server.agent_tasks import Tasks
from server.agent_commands import timer_command,agent_command
from server.smart_home import Home
from server import minecraft

class TaskTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'tasks.db'
        self.now=1000
        self.store=Tasks(self.path,lambda:self.now)

    def test_monitor_restart_and_end(self):
        id=self.store.create('minecraft','Minecraft',60,120)
        self.assertTrue(self.store.step('minecraft',lambda t,p:'Online'))
        self.assertFalse(self.store.step('minecraft',lambda t,p:'Online'))
        self.now+=60
        self.store=Tasks(self.path,lambda:self.now)
        self.store.step('minecraft',lambda t,p:'Online')
        self.now+=60
        self.store.step('minecraft',lambda t,p:'Online')
        r=self.store.report(id)
        self.assertEqual((r['status'],r['runs'],r['failures']),('completed',2,0))
        self.assertEqual(len(r['samples']),2)
        self.assertEqual(len(self.store.notices()),2)

    def test_research_pauses_without_internet_and_resumes(self):
        id=self.store.create('research','Astronomy',86400)
        self.assertFalse(self.store.step('research',lambda *a:self.fail(),lambda:False))
        self.assertEqual(self.store.report(id)['status'],'paused')
        self.store.step('research',lambda t,p:'Saved')
        self.assertEqual(self.store.report(id)['runs'],1)
        self.assertEqual(self.store.report(id)['status'],'queued')
        self.assertTrue(self.store.cancel(id))
        self.assertFalse(self.store.step('research',lambda *a:self.fail()))

    def test_failure_and_transition_notices(self):
        id=self.store.create('minecraft','Minecraft',60)
        def fail(*a):raise RuntimeError('Offline')
        self.store.step('minecraft',fail)
        self.now+=60
        self.store.step('minecraft',fail)
        self.now+=60
        self.store.step('minecraft',lambda t,p:'Online')
        self.assertEqual(self.store.report(id)['failures'],2)
        self.assertEqual(len(self.store.notices()),2)
        n=self.store.notices()[0]['id'];self.store.dismiss(n)
        self.assertEqual(len(self.store.notices()),1)

    def test_timer_status_and_ambiguous_cancel(self):
        rows=[{'id':'a'*16,'due':1090,'expired':False},{'id':'b'*16,'due':1200,'expired':False}]
        removed=[]
        self.assertIn('1 minute and 30 seconds',timer_command('How much time is left on my timer?',lambda:rows,removed.append,lambda:1000))
        self.assertIn('multiple',timer_command('Dismiss my timer',lambda:rows,removed.append))
        self.assertEqual(removed,[])
        self.assertIn('Dismissed 1',timer_command('Cancel next timer',lambda:rows,removed.append))
        self.assertEqual(removed,['a'*16])

    def test_explicit_research_route(self):
        r=agent_command('Research Saturn every week',self.store,Home(),minecraft,lambda:True)
        self.assertIn('queued',r)
        t=self.store.list()[0]
        self.assertEqual((t['topic'],t['interval']),('Saturn',604800))
        self.assertIsNone(agent_command('What is Saturn?',self.store,Home(),minecraft,lambda:True))

class HomeTests(unittest.TestCase):
    @patch.dict('os.environ',{'SIMON_HOME_URL':'http://127.0.0.1:8123','SIMON_HOME_TOKEN':'test','SIMON_HOME_DEVICES':'{"lamp":"light.lamp","thermostat":"climate.nest","doorbell":"camera.front"}'})
    def test_allowlisted_controls(self):
        h=Home()
        with patch.object(h,'request',side_effect=[{}, {'state':'on'}]) as req:
            self.assertIn('on',h.switch('lamp',True))
            self.assertEqual(req.call_args_list[0].args,('/api/services/light/turn_on',{'entity_id':'light.lamp'}))
        with self.assertRaises(ValueError):h.switch('doorbell',False)
        with self.assertRaises(ValueError):h.entity('switch.unapproved')
        with self.assertRaises(ValueError):Home(False).aliases()
        with patch.object(h,'request',side_effect=[{'unit_system':{'temperature':'°F'}},{'state':'cool','attributes':{'min_temp':55,'max_temp':85}}]) as req:
            with self.assertRaises(ValueError):h.temperature('thermostat',100)
            self.assertEqual(req.call_count,2)

    def test_minecraft_varint(self):
        import io
        for n in [0,1,127,128,255,131072,2147483647]:
            self.assertEqual(minecraft.read_varint(io.BytesIO(minecraft.varint(n)).read),n)
        with self.assertRaises(ValueError):minecraft.read_varint(io.BytesIO(b'\x80').read)
