import unittest
from server.intelligence_v3 import parse_fact,source_weight,norm,extract_fact,research_v3
class FactTests(unittest.TestCase):
    def test_fabricated_value(self):
        self.assertIsNone(parse_fact('{"passage":1,"value":"9000 meters"}',["Height is 8000 meters."]))
    def test_value_from_source(self):
        self.assertEqual(parse_fact('{"passage":1,"value":"8,848.86 m"}',["Height is 8,848.86 m."])[0],"8,848.86 m")
    def test_domain(self):
        self.assertGreater(source_weight({"url":"https://science.nasa.gov/x"}),source_weight({"url":"https://facebook.com/x"}))
        self.assertEqual(source_weight({"url":"https://nasa.gov.example.com/x"}),2)
    def test_word_numbers(self):
        self.assertEqual(norm("eight"),norm("8"))
    def test_wrong_event_rejected(self):
        replies=iter(['{"passage":1,"value":"July 16, 1969"}','NO'])
        d={"title":"Apollo 11 launches","text":"Apollo 11 launched July 16, 1969.","url":"https://example.org"}
        self.assertIsNone(extract_fact("When did Apollo 11 land?",d,lambda *a:next(replies),lambda *a:None))
    def test_pipeline(self):
        d={"title":"Solar system","text":"The solar system has eight planets.","url":"https://example.org","provider":"Web page"}
        replies=iter(["solar system planet count",'{"passage":1,"value":"eight planets"}',"YES","The solar system has eight planets.","YES"])
        r=research_v3("How many planets are in the solar system?","How many planets are in the solar system?",[],lambda *a:next(replies),lambda:True,mode="fast",search=lambda *a:[d])
        self.assertEqual(r[1],"qa_checked")
    def test_offline(self):
        r=research_v3("question","question",[],lambda *a:self.fail(),lambda:False,search=lambda *a:self.fail())
        self.assertEqual(r[1],"no_evidence")
