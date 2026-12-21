import unittest
from unittest.mock import patch,Mock
from server.smart_home import Home
from server.agent_commands import agent_command

DASHBOARD={'SIMON_DASHBOARD_URL':'http://127.0.0.1:8001/smarthome',
 'SIMON_DASHBOARD_DEVICES':'{"lamp":"kasa.kitchen","entry":"dashboard_camera.cam1"}',
 'SIMON_HOME_URL':'','SIMON_HOME_TOKEN':''}

class DashboardTests(unittest.TestCase):
    @patch.dict('os.environ',DASHBOARD,clear=False)
    def test_devices_and_read_write(self):
        h=Home()
        self.assertEqual(h.devices(),[
            {'alias':'lamp','domain':'light','provider':'Kitchen dashboard','snapshot':False},
            {'alias':'entry','domain':'camera','provider':'Kitchen dashboard','snapshot':False}])
        with patch.object(h,'dashboard_request',side_effect=[{'ok':True},{'is_on':True}]) as r:
            self.assertIn('lamp: on',h.switch('lamp',True))
            self.assertEqual(r.call_args_list[0].args,('/kasa/kitchen/on',))
            self.assertEqual(r.call_args_list[0].kwargs,{'write':True})
            self.assertEqual(r.call_args_list[1].args,('/kasa/kitchen',))
        with patch.object(h,'dashboard_request',return_value={'online':False}) as r:
            self.assertEqual(h.details('entry')['state'],'offline')
            r.assert_called_once_with('/cameras/cam1/status')
        with patch.object(h,'dashboard_request',return_value={'is_on':'false'}):
            with self.assertRaises(RuntimeError):h.details('lamp')
        with self.assertRaises(ValueError):h.snapshot('entry')
        with self.assertRaises(ValueError):h.switch('entry',True)
        with self.assertRaises(ValueError):h.details('unknown')

    @patch.dict('os.environ',DASHBOARD,clear=False)
    def test_no_password_and_chat(self):
        with self.assertRaises(ValueError):Home(False).devices()
        h=Home()
        with patch.object(h,'dashboard_request',side_effect=[{'ok':True},{'is_on':False}]):
            result=agent_command('Turn off lamp',Mock(),h,Mock(),lambda:False)
            self.assertIn('lamp: off',result)
        with patch.dict('os.environ',{'SIMON_DASHBOARD_DEVICES':'{"lamp":"kasa.../admin"}'}):
            with self.assertRaises(ValueError):h.devices()

    @patch.dict('os.environ',{**DASHBOARD,'SIMON_HOME_URL':'http://127.0.0.1:8123','SIMON_HOME_TOKEN':'test','SIMON_HOME_DEVICES':'{"thermostat":"climate.nest"}'})
    def test_combined_backends_and_structured_climate(self):
        h=Home()
        self.assertEqual(set(h.aliases()),{'lamp','entry','thermostat'})
        with patch.object(h,'request',side_effect=[{'state':'cool','attributes':{'current_temperature':72,'temperature':74}},
             {'unit_system':{'temperature':'°F'}}]):
            self.assertEqual(h.details('thermostat'),{'alias':'thermostat','domain':'climate','state':'cool','current':72,'target':74,'unit':'°F','controllable':True})
        with patch.dict('os.environ',{'SIMON_HOME_DEVICES':'{"lamp":"light.lamp"}'}):
            with self.assertRaises(ValueError):h.devices()

if __name__=='__main__':unittest.main()
