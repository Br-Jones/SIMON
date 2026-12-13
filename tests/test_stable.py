import unittest
from server.intelligence_stable import stable_spec, query_variants, relevant, supported_span, validate_candidate, research_stable
from server.skills import route
class StableTests(unittest.TestCase):
    def test_capital_scope(self):
        s=stable_spec("What is the capital of Norway?")
        self.assertEqual(s["entity"],"Norway")
        self.assertFalse(relevant(s,{"text":"Capital punishment in Norway was abolished."},{"title":"Capital punishment in Norway"}))
        self.assertIn("Norway",query_variants("What is the capital of Norway?"))
    def test_grounding(self):
        s=stable_spec("What is the capital of Norway?")
        self.assertFalse(validate_candidate(s,"Oslo",[({"text":"Capital punishment in Norway."},"")]))
        self.assertTrue(validate_candidate(s,"Oslo",[({"text":"Oslo is the capital of Norway."},"")]))
    def test_list(self):
        s=stable_spec("Name three noble gases.")
        self.assertTrue(validate_candidate(s,"helium; neon; argon",[({"text":"Noble gases include helium, neon and argon."},"")]))
        self.assertFalse(validate_candidate(s,"P1; P2; P3",[({"text":"P1 P2 P3"},"")]))
    def test_private_no_network(self):
        def fail(*args):raise AssertionError("Network must not be called")
        a,v,_,_=research_stable("What GPU does SIMON use?","What GPU does SIMON use?",[],fail,lambda:True,search=fail)
        self.assertEqual(v,"no_evidence")
    def test_units(self):
        self.assertIn("3600",route("How many seconds are in an hour?")[1])
        self.assertIn("1000",route("How many meters are in a kilometer?")[1])
    def test_span_boundary(self):
        self.assertFalse(supported_span("Fe","Female"))
    def test_diameter(self):
        self.assertEqual(stable_spec("What is the approximate diameter of the Moon?")["dimension"],"diameter")
