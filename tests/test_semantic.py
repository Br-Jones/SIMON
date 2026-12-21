import unittest
from server.intelligence_semantic import semantic_spec,semantic_query,relation_values,semantic_direct,semantic_check
from server.benchmark import normalized_grade
class SemanticTests(unittest.TestCase):
    def test_qualifier(self):
        s=semantic_spec("Who wrote the original novel The Shining?")
        self.assertEqual(s["subject"],"The Shining")
        self.assertEqual(s["entity_type"],"book")
    def test_composer(self):
        self.assertEqual(semantic_spec("Who composed The Four Seasons?")["role"],"composer")
        self.assertIn("musical composition",semantic_query("Who composed The Four Seasons?"))
    def test_original(self):
        s=semantic_spec("Who wrote The Hobbit?")
        self.assertEqual(relation_values(s,"The films are based on J. R. R. Tolkien's 1937 novel The Hobbit."),["J. R. R. Tolkien"])
        self.assertFalse(relation_values(s,"The Hobbit screenplays were written by Peter Jackson."))
    def test_list(self):
        s=semantic_spec("What movies came out in 1999?")
        docs=[{"title":"The Best Movies of 1999","url":"https://example.org"}]
        ranked=[{"doc":0,"text":"Ranging from Toy Story 2 to Fight Club, Office Space to The Green Mile."}]
        self.assertEqual(semantic_direct(s,ranked,docs)[0],"Toy Story 2; Fight Club; Office Space; The Green Mile")
    def test_no_ids(self):
        s=semantic_spec("Name three noble gases.")
        self.assertFalse(semantic_check("P1; P2; P3",[({"text":"Helium; neon; argon"},"")],s))
    def test_seasons(self):
        self.assertEqual(semantic_spec("Why do we have seasons?")["terms"],["seasons"])
    def test_normalized_grade(self):
        self.assertEqual(normalized_grade(("Name three noble gases.","",""),{"answer":"He; Ne; Ar","verification":"source_based"},"review"),"match")
