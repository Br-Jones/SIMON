import unittest
from server.intelligence_simple import public_query,passages,choose_passages,research_simple,publisher
from server.web_reader import Reader
class SimpleTests(unittest.TestCase):
    def doc(self,text="Mount Everest has an elevation of 8,848.86 meters.",title="Mount Everest",url="https://example.org/everest"):
        return dict(title=title,text=text,url=url,provider="Web page")
    def test_query_unchanged(self):
        self.assertEqual(public_query("Who was Albert Einstein?"),"Who was Albert Einstein?")
    def test_bad_extractor_does_not_discard_evidence(self):
        d=self.doc()
        for bad in ("NO","unrelated",'{"passage":0,"value":""}'):
            self.assertIn(d["text"],choose_passages("How tall is Mount Everest?",d,lambda *a:bad,lambda *a:None))
    def test_pipeline(self):
        d=self.doc()
        replies=iter(["unrelated","Mount Everest is 8,848.86 meters tall."])
        r=research_simple("How tall is Mount Everest?","How tall is Mount Everest?",[],lambda *a:next(replies),lambda:True,mode="fast",search=lambda *a:[d])
        self.assertEqual(r[1],"source_based")
    def test_numeric_rejection(self):
        d=self.doc()
        replies=iter(["unrelated","Mount Everest is 9,000 meters tall."])
        r=research_simple("How tall is Mount Everest?","How tall is Mount Everest?",[],lambda *a:next(replies),lambda:True,mode="fast",search=lambda *a:[d])
        self.assertEqual(r[1],"evidence_only")
    def test_offline(self):
        r=research_simple("question","question",[],lambda *a:self.fail(),lambda:False,search=lambda *a:self.fail())
        self.assertEqual(r[1],"no_evidence")
    def test_publisher(self):
        self.assertEqual(publisher({"url":"https://science.nasa.gov/x"}),publisher({"url":"https://www.nasa.gov/y"}))
    def test_article(self):
        p=Reader();p.feed("<div>Unrelated menu</div><main><p>"+("Actual article content. "*30)+"</p></main>")
        self.assertNotIn("Unrelated menu",p.text())
