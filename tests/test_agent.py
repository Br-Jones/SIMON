import unittest
from server.agent import research,check_claims
class AgentTests(unittest.TestCase):
    def setUp(self):
        self.doc={"title":"Everest","text":"Everest is 8849 meters high.","provider":"test","url":"https://example.org"}
    def test_checks(self):
        self.assertTrue(check_claims([{"claim":"Everest is 8849 meters high.","source":1,"quote":"8849 meters high"}],[self.doc]))
        self.assertFalse(check_claims([{"claim":"Everest is 9999 meters high.","source":1,"quote":"8849 meters high"}],[self.doc]))
        self.assertFalse(check_claims([{"claim":"Everest is high.","source":1,"quote":"invented quote"}],[self.doc]))
    def test_offline(self):
        replies=iter(['[{"claim":"Everest is 8849 meters high.","source":1,"quote":"8849 meters high"}]','PASS'])
        result=research("Everest height","Everest height",[self.doc],lambda *a:next(replies),lambda:False,providers={"bad":lambda q:self.fail("network called")})
        self.assertEqual(result[1],"source_checked")
    def test_reject(self):
        result=research("Everest height","Everest height",[self.doc],lambda *a:"[]",lambda:False,providers={})
        self.assertEqual(result[1],"unconfirmed")
