import unittest
from server.intelligence_adaptive import plan,sentences,rank_passages,evidence_context,parse_extraction,research_adaptive

class AdaptiveTests(unittest.TestCase):
    def doc(self,title,text,url="https://example.org/a"):
        return {"title":title,"text":text,"provider":"Web page","url":url}
    def test_initials(self):
        self.assertIn("J. R. R. Tolkien",sentences("The Hobbit was written by J. R. R. Tolkien. It was published in 1937.")[0])
    def test_types(self):
        self.assertEqual(plan("How tall is a mountain?")["kind"],"measurement")
        self.assertEqual(plan("What movies came out in 1999?")["kind"],"list")
    def test_height_ranking(self):
        d=self.doc("Mountain height","The mountain has a base camp at 4,000 m. The mountain summit elevation is 8,848.86 meters above sea level.")
        ranked=rank_passages(plan("How tall is the mountain?"),[d])
        self.assertIn("8,848.86",ranked[0]["text"])
    def test_distance_relationship(self):
        d=self.doc("Earth Moon distances","The Moon and Sun are 150 million kilometers apart. The average distance between Earth and Moon is 384,400 kilometers.")
        ranked=rank_passages(plan("How far is the Moon from Earth?"),[d])
        self.assertIn("384,400",ranked[0]["text"])
    def test_quote_validation(self):
        d=self.doc("Mountain","The mountain summit height is 100 meters.")
        chosen=evidence_context(rank_passages(plan("How tall is the mountain?"),[d]),[d])
        self.assertFalse(parse_extraction('[{"id":"P1","value":"999","quote":"The mountain summit height is 999 meters."}]',chosen))
    def test_recovery(self):
        calls=[]
        d=self.doc("Mountain","The mountain summit height is 100 meters.")
        replies=iter(["[]","The mountain is 999 meters tall.","[]","The mountain is 100 meters tall.","YES"])
        def search(q,*args):calls.append(q);return [d]
        r=research_adaptive("How tall is the mountain?","How tall is the mountain?",[],lambda *a:next(replies),lambda:True,search=search)
        self.assertEqual(r[1],"source_checked")
        self.assertEqual(len(calls),2)
    def test_private(self):
        d={"title":"Local computer","body":"The local computer has a GTX 1060 GPU.","provider":"manual","url":""}
        replies=iter(["The local computer has a GTX 1060 GPU.","YES"])
        r=research_adaptive("What GPU does the local computer have?","private question",[d],lambda *a:next(replies),lambda:True,search=lambda *a:self.fail("Private search"))
        self.assertEqual(r[1],"source_checked")
    def test_abstain(self):
        r=research_adaptive("Who is unknown?","Who is unknown?",[],lambda *a:self.fail(),lambda:False)
        self.assertEqual(r[1],"no_evidence")
