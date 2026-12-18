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
    def test_room_descriptions(self):
        for phrase,alias,on in [
            ('turn off the food making room','kitchen lights',False),
            ('cooking room on','kitchen lights',True),
            ('turn off the room where we cook','kitchen lights',False),
            ('turn on primary bedroom lights','master bedroom lights',True),
        ]:
            with self.subTest(phrase=phrase):
                self.assertEqual(self.ask(phrase),'Changed')
                self.home.switch.assert_called_with(alias,on)
        self.model.assert_not_called()
    def test_room_description_preserves_device_type_and_ambiguity(self):
        self.home.aliases.return_value['kitchen fan']='native_kasa.kitchen fan'
        self.assertIn('Which device',self.ask('turn off food making room'))
        self.home.switch.assert_not_called()
        self.assertEqual(self.ask('turn off food making room fan'),'Changed')
        self.home.switch.assert_called_once_with('kitchen fan',False)
        self.model.assert_not_called()
    def test_model_output_formats_and_failures(self):
        for output in ['1','ID: 1','{"id":1}','```json\n{"id":1}\n```','kitchen lights','"kitchen lights"']:
            with self.subTest(output=output):
                self.model.return_value=output
                self.assertIn('Did you mean kitchen lights?',self.ask('turn off culinary space'))
        for output,reason in [('0','no unique match'),('999','invalid model response'),('1 or 2','invalid model response')]:
            self.model.return_value=output
            self.assertIn(reason,self.ask('turn off culinary space'))
        self.model.side_effect=TimeoutError
        self.assertIn('local model unavailable or timed out',self.ask('turn off culinary space'))
        self.home.switch.assert_not_called()
    def test_semantic_room_read_only(self):
        self.assertEqual(self.ask('are the food making room lights on?'),'Current state')
        self.home.state.assert_called_once_with('kitchen lights')
        self.home.switch.assert_not_called()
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
