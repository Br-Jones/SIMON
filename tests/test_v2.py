import unittest
from server.intelligence_v2 import extract,research_v2
from server.web_reader import target,Reader,public_addresses
from unittest.mock import patch
class V2Tests(unittest.TestCase):
    def doc(self,title,text,url="https://example.org"):
        return {"title":title,"text":text,"provider":"Web page","url":url}
    def test_quote_not_in_source(self):
        self.assertIsNone(extract("height?",self.doc("Mountain","The mountain is 8000 meters high."),lambda *a:"The mountain is 9000 meters high."))
    def test_wrong_entity(self):
        replies=iter(["0"])
        self.assertIsNone(extract("How tall is Mount Everest?",self.doc("Mount Everest","Mount Everest is a ship built in 2010."),lambda *a:next(replies)))
    def test_pipeline(self):
        doc=self.doc("Everest","Mount Everest is 8848.86 meters high.")
        replies=iter(["Everest elevation","1","AGREE","Mount Everest is 8848.86 meters high.","YES"])
        result=research_v2("Everest height","Everest height",[],lambda *a:next(replies),lambda:True,mode="fast",search=lambda *a:[doc])
        self.assertEqual(result[1],"v2_evidence_checked")
    def test_private(self):
        self.assertEqual(research_v2("Everest","Everest",[],lambda *a:self.fail(),lambda:False,search=lambda *a:self.fail())[1],"no_evidence")
    def test_url(self):
        for url in ("file:///etc/passwd","http://localhost:8001","https://user:pass@example.org"):
            with self.assertRaises(ValueError):target(url)
        with patch("server.web_reader.socket.getaddrinfo",return_value=[(2,1,6,"",("127.0.0.1",80))]):
            with self.assertRaises(ValueError):public_addresses("test",80)
    def test_html(self):
        p=Reader();p.feed("<script>bad</script><p>Good text</p>")
        self.assertNotIn("bad","".join(p.parts))

    def test_passage_is_original(self):
        doc=self.doc("Mountain","The mountain is 8000 meters high.")
        self.assertEqual(extract("height?",doc,lambda *a:"1")["text"],doc["text"])
    def test_selection_invalid(self):
        self.assertIsNone(extract("height?",self.doc("Mountain","The mountain is 8000 meters high."),lambda *a:"3"))

    def test_initials(self):
        from server.intelligence_v2 import numbered_passages
        self.assertTrue(any("J. R. R. Tolkien" in p for p in numbered_passages("Who wrote The Hobbit?","The Hobbit is a novel by J. R. R. Tolkien. It was published in 1937.")))
    def test_exact_wikipedia(self):
        from server.intelligence_v2 import prioritize
        a={**self.doc("Albert Einstein","Physicist"),"provider":"Wikipedia"}
        b={**self.doc("Hans Albert Einstein","Engineer"),"provider":"Wikipedia"}
        self.assertEqual(prioritize("Who was Albert Einstein?",[b,a]),[a])
    def test_word_numbers(self):
        from server.evidence import numeric_claims
        self.assertTrue(numeric_claims("There are 8 planets.","There are eight planets."))
    def test_uncertain_evaluation_can_compose(self):
        doc=self.doc("Washington","George Washington was the first president.")
        replies=iter(["first president","1","INSUFFICIENT","George Washington was the first president.","YES"])
        result=research_v2("Who was the first president?","Who was the first president?",[],lambda *a:next(replies),lambda:True,mode="fast",search=lambda *a:[doc])
        self.assertEqual(result[1],"v2_evidence_checked")
