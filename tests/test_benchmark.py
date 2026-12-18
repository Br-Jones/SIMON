import unittest
from server.benchmark import CASES,grade
class BenchmarkTests(unittest.TestCase):
    def test_incomplete(self):
        self.assertEqual(grade(CASES[0],{"answer":"8848.86","verification":"evidence_only"}),"incomplete")
    def test_match(self):
        self.assertEqual(grade(CASES[7],{"answer":"Eight planets","verification":"v2_evidence_checked"}),"match")
    def test_wrong(self):
        self.assertEqual(grade(CASES[3],{"answer":"378,000 km","verification":"v2_evidence_checked"}),"review")
