import unittest
from server.agent import research,check_claims
class AgentTests(unittest.TestCase):
    def setUp(self):
        self.doc={"title":"Everest","text":"Everest is 8849 meters high.","provider":"test","url":"https://example.org"}
    def test_checks(self):
        self.assertTrue(check_claims([{"claim":"Everest is 8849 meters high.","source":1,"quote":"8849 meters high"}],[self.doc]))
        self.assertFalse(check_claims([{"claim":"Everest is 9999 meters high.","source":1,"quote":"8849 meters high"}],[self.doc]))
    def test_offline(self):
        replies=iter(["Everest is 8849 meters high.","SUPPORTED"])
        result=research("Everest height","Everest height",[self.doc],lambda *a:next(replies),lambda:False,providers={"bad":lambda q:self.fail("network called")})
        self.assertEqual(result[1],"source_checked")
    def test_reject(self):
        result=research("Everest height","Everest height",[self.doc],lambda *a:"Everest is 9999 meters high.",lambda:False,providers={})
        self.assertEqual(result[1],"evidence_only")
        self.assertNotIn("9999",result[0])
    def test_failed_provider(self):
        def fail(q):raise RuntimeError("failure")
        result=research("Everest","Everest",[],lambda *a:self.fail("model called"),lambda:True,providers={"bad":fail})
        self.assertEqual(result[1],"lookup_failed")
    def test_disabled(self):
        result=research("Everest","Everest",[],lambda *a:self.fail("model called"),lambda:False,providers={})
        self.assertEqual(result[1],"lookup_disabled")
    def test_empty(self):
        result=research("Everest","Everest",[],lambda *a:self.fail("model called"),lambda:True,providers={"empty":lambda q:[]})
        self.assertEqual(result[1],"no_evidence")
