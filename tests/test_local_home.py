import asyncio
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch,Mock
from server.local_home import KasaController,LocalHome,validate_config
from server.smart_home import Home
from server.agent_commands import agent_command

class Device:
    def __init__(self,alias,is_on=False):
        self.alias=alias;self.is_on=is_on;self.writes=0;self.closes=0;self.fail=False
    async def update(self):
        if self.fail:raise RuntimeError('offline')
    async def turn_on(self):self.writes+=1;self.is_on=True
    async def turn_off(self):self.writes+=1;self.is_on=False
    async def disconnect(self):self.closes+=1

class LocalHomeTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.cfg=Path(temp.name)/'home.json'
        self.cfg.write_text(json.dumps({'lights':{'kitchen lights':['First','Second']},'cameras':{}}))
        self.env=patch.dict('os.environ',{'SIMON_LOCAL_HOME_CONFIG':str(self.cfg),'SIMON_HOME_URL':'',
                                         'SIMON_HOME_TOKEN':'','SIMON_DASHBOARD_URL':''})
        self.env.start();self.addCleanup(self.env.stop)
        self.a=Device('First',True);self.b=Device('Second',False);self.other=Device('Unconfigured')
        async def discover():return {'a':self.a,'b':self.b,'c':self.other}
        self.controller=KasaController(discover);self.addCleanup(self.controller.close)
        self.h=Home();self.h.local=LocalHome(self.controller)

    def test_native_group_and_chat(self):
        self.assertEqual(self.h.devices()[0]['provider'],'Built-in Kasa')
        self.assertEqual(self.h.details('kitchen lights')['state'],'mixed')
        self.assertIn('2/2 on',self.h.switch('kitchen lights',True))
        self.assertEqual(self.h.details('kitchen lights')['state'],'on')
        self.assertIn('0/2 on',agent_command('Turn off kitchen lights',Mock(),self.h,Mock(),lambda:False))
        self.assertEqual(self.other.writes,0)
        self.controller.close()
        self.assertEqual(self.a.closes,1)

    def test_missing_or_unavailable_preflight(self):
        self.h.details('kitchen lights')
        self.b.fail=True
        with self.assertRaises(RuntimeError):self.h.switch('kitchen lights',False)
        self.assertEqual(self.a.writes,0)
        self.assertEqual(self.b.writes,0)
        with self.assertRaises(ValueError):self.h.details('unconfigured')

    def test_duplicate_discovery_alias(self):
        async def duplicate():return {'a':self.a,'b':Device('FIRST'),'c':self.b}
        ctl=KasaController(duplicate);self.addCleanup(ctl.close)
        with self.assertRaises(RuntimeError):ctl.group(['first'],True)
        self.assertEqual(self.a.writes,0)

    def test_no_password_mode(self):
        with self.assertRaises(ValueError):Home(False).devices()

    def test_local_camera_validation(self):
        with self.assertRaises(ValueError):validate_config({'cameras':{'bad':{'snapshot_url':'https://example.org/image'}}})
        with self.assertRaises(ValueError):validate_config({'cameras':{'bad':{'status_url':'http://user:pass@192.168.1.3'}}})
        self.cfg.write_text(json.dumps({'cameras':{'doorbell':{'status_url':'http://192.168.1.10/status','snapshot_url':'http://192.168.1.10/image.jpg'}}}))
        self.assertTrue(self.h.devices()[0]['snapshot'])
        with patch('server.local_home.httpx.Client') as client:
            response=client.return_value.__enter__.return_value.stream.return_value.__enter__.return_value
            response.headers={'content-type':'image/jpeg'};response.iter_bytes.return_value=[b'fake-image']
            self.assertEqual(self.h.snapshot('doorbell'),(b'fake-image','image/jpeg'))

    def test_importer_no_execution(self):
        path=Path(__file__).resolve().parents[1]/'scripts'/'import-home-dashboard.py'
        spec=importlib.util.spec_from_file_location('import_dashboard',path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        source="raise RuntimeError('never execute')\nLIGHT_MAP={'kitchen':['Fixture A']}\nCAMERAS=[{'name':'Front Door','streamUrl':'/camera/test/'}]"
        cfg,skipped=module.mapping(source)
        self.assertEqual(cfg['lights'],{'kitchen lights':['fixture a']})
        self.assertEqual(skipped,1)
        cfg,skipped=module.mapping(source,'http://192.168.1.20:8001')
        self.assertEqual(cfg['cameras']['front door']['status_url'],'http://192.168.1.20:8001/camera/test/')
        self.assertEqual(skipped,0)

if __name__=='__main__':unittest.main()
