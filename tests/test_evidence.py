import unittest
from server.evidence import factual,numeric_claims,grounded_answer
class EvidenceTests(unittest.TestCase):
    def test_number(self):
        self.assertFalse(numeric_claims("It is 9000 feet","It is 8000 feet"))
        self.assertTrue(numeric_claims("It is 29,032 feet","It is 29032 feet"))
    def test_check(self):
        replies=iter(["Everest is 8849 meters high.","FAIL"])
        answer,state=grounded_answer("How tall?",{"text":"Everest is 8849 meters high."},lambda *a:next(replies))
        self.assertEqual(state,"unconfirmed")
