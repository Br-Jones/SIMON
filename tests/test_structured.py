import unittest
from server.intelligence_structured import structured_spec,manual_match,author_values,structured_check,search_question,structured_direct
from server.benchmark import EXPANDED,expanded_grade

class StructuredTests(unittest.TestCase):
    def test_local_alias(self):
        self.assertTrue(manual_match(structured_spec("What GPU does SIMON use?"),{"title":"SIMON System Specifications","body":"NVIDIA GTX 1060 with 6GB VRAM","provider":"manual"}))
    def test_author_relation(self):
        s=structured_spec("Who wrote The Hobbit?")
        self.assertEqual(author_values(s,"The films are based on J. R. R. Tolkien's 1937 novel The Hobbit."),["J. R. R. Tolkien"])
        self.assertFalse(author_values(s,"The Hobbit screenplays were written by Peter Jackson."))
        self.assertFalse(structured_check("Peter Jackson wrote the screenplays.",[({"text":"The films are based on J. R. R. Tolkien's 1937 novel The Hobbit."},"")],s))
    def test_query(self):
        self.assertIn("Who wrote The Hobbit",search_question("Who wrote The Hobbit?",0))
    def test_list(self):
        s=structured_spec("Name three noble gases")
        chosen=[({"text":"Helium, neon, argon and krypton are noble gases."},"")]
        self.assertTrue(structured_check("Helium; neon; argon",chosen,s))
        self.assertFalse(structured_check("Helium; neon",chosen,s))
    def test_suite(self):
        self.assertEqual(len(EXPANDED),100)
        self.assertEqual(len({c[0] for c in EXPANDED}),100)
    def test_list_grade(self):
        case=next(c for c in EXPANDED if c[0]=="Name three noble gases.")
        self.assertEqual(expanded_grade(case,{"answer":"Helium","verification":"source_based"}),"review")
    def test_count_consensus(self):
        s=structured_spec("How many planets are in the solar system?")
        docs=[{"title":"Solar system","url":"https://nasa.gov/a"},{"title":"Solar system","url":"https://example.org/a"}]
        ranked=[{"doc":i,"text":"The solar system has eight planets.","score":15} for i in range(2)]
        self.assertIsNotNone(structured_direct(s,ranked,docs))
