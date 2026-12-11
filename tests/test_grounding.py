import unittest
from server.agent import rank,research
from server.direct_facts import direct_fact
from server.providers import public_queries
class GroundingTests(unittest.TestCase):
    def doc(self,title,text,provider="Wikipedia"):
        return {"title":title,"text":text,"provider":provider,"url":"https://example.org/"+title}
    def test_entity_collision(self):
        docs=[self.doc("Hans Albert Einstein","Albert Einstein's son was a hydraulic engineer."),self.doc("Albert Einstein","Albert Einstein was a theoretical physicist.")]
        self.assertEqual([d["title"] for d in rank("Who was Albert Einstein?",docs)],["Albert Einstein"])
    def test_duplicate_entity(self):
        docs=[self.doc("Nikola Tesla","Nikola Tesla was an inventor."),self.doc("Nikola Tesla","Inventor","Wikidata")]
        self.assertEqual(len(rank("Who was Nikola Tesla?",docs)),1)
    def test_height(self):
        d=self.doc("Mount Everest","Its height was most recently measured in 2020 through a joint survey by Nepalese and Chinese authorities as 8,848.86 m (29,031 ft 8+½ in).")
        self.assertIn("29,032",direct_fact("How tall is Mount Everest",d))
    def test_query(self):
        self.assertEqual(public_queries("How far is the Moon from Earth?")[0],"Moon")
        self.assertEqual(public_queries("When was the first Moon landing?")[0],"Apollo 11")
    def test_no_unrelated_measurement(self):
        self.assertIsNone(direct_fact("How tall is Mount Everest",self.doc("Mount Everest","Base camp is 5,000 m above sea level.")))
