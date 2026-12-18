import unittest
from unittest.mock import Mock
from server.agent_commands import agent_command
from server.smart_home import Home
from server.device_resolution import resolve, switch_intent

class DeviceResolutionTests(unittest.TestCase):
    def setUp(self):
        self.home=Mock()
        self.home.enabled=True
        self.home.configured.return_value=True
        self.home.aliases.return_value={
            'master bedroom lights':'native_kasa.master bedroom lights',
            'master lamps':'native_kasa.master lamps',
            'master fan':'native_kasa.master fan',
            'kitchen lights':'native_kasa.kitchen lights',
            'doorbell':'native_camera.doorbell'
        }
        self.home.domain.side_effect=Home.domain
        self.home.switch.return_value='Changed'
        self.home.state.return_value='Current state'
        self.model=Mock(return_value='1')
    def ask(self,text):
        return agent_command(text,Mock(),self.home,Mock(),lambda:False,self.model)
    def test_shorthand_and_plural(self):
        for phrase,alias,on in [
            ('master lights on','master bedroom lights',True),
            ('lamps off','master lamps',False),
            ('turn off the master lights','master bedroom lights',False),
            ('could you turn the master lamp on please?','master lamps',True),
            ('turn on kitchen light','kitchen lights',True),
            ('switch off master fan','master fan',False),
        ]:
            with self.subTest(phrase=phrase):
                self.assertEqual(self.ask(phrase),'Changed')
                self.home.switch.assert_called_with(alias,on)
        self.model.assert_not_called()
    def test_ambiguity_no_write(self):
        answer=self.ask('lights off')
        self.assertIn('Which device',answer)
        self.assertIn('master bedroom lights',answer)
        self.assertIn('kitchen lights',answer)
        self.home.switch.assert_not_called()
        self.model.assert_not_called()
    def test_model_suggestion_requires_explicit_confirmation(self):
        self.model.return_value='3' # sorted aliases: kitchen lights, master bedroom lights, master fan, master lamps
        result=self.ask('turn off ceiling blower')
        self.assertIn('Did you mean master fan?',result)
        self.assertIn('turn off master fan',result)
        self.model.assert_called_once()
        self.home.switch.assert_not_called()
        self.model.return_value='999'
        self.assertIn('Unknown device',self.ask('turn on garage light'))
        self.home.switch.assert_not_called()
    def test_question_is_read_only(self):
        self.assertEqual(self.ask('Are the lamps off?'),'Current state')
        self.home.state.assert_called_with('master lamps')
        self.home.switch.assert_not_called()
    def test_unknown_compound_and_unrelated(self):
        self.assertIn('one configured',self.ask('turn off master lamps and kitchen lights'))
        self.assertIsNone(self.ask("don't turn the lights off"))
        self.assertIsNone(self.ask('the game is on'))
        self.assertIn('Only configured',self.ask('turn off doorbell'))
        self.home.switch.assert_not_called()
    def test_exact_name_prioritized_and_model_outage(self):
        self.home.aliases.return_value['lamp']='native_kasa.lamp'
        self.assertEqual(self.ask('lamp off'),'Changed')
        self.home.switch.assert_called_with('lamp',False)
        self.model.side_effect=RuntimeError('unavailable')
        self.assertIn('Unknown device',self.ask('turn on garage light'))
    def test_auth_error_remains(self):
        self.home.aliases.side_effect=ValueError('Smart home requires password-protected LAN mode or localhost.')
        self.assertIn('password-protected',self.ask('lamps off'))
        self.home.switch.assert_not_called()
