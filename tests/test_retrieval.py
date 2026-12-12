import unittest
from server.retrieval import chunks,bm25,rrf,rank,context_for
from server.intelligence_hybrid import research_hybrid
class RetrievalTests(unittest.TestCase):
    def test_context(self):
        s="Mount Everest is the highest mountain on Earth. Its height is 8,848.86 meters."
        self.assertTrue(any("Mount Everest" in p and "8,848.86" in p for p in chunks(s)))
    def test_bm25(self):
        a=bm25("How far is the Moon from Earth?",["Average distance of the Moon from Earth is 384400 km.","Bananas grow in tropical climates."])
        self.assertGreater(a[0],a[1])
    def test_rrf(self):
        self.assertEqual(rrf([0,1,2],[2,1,3])[0],2)
    def test_neural_ranking(self):
        docs=[{"title":"A","text":"Moon Earth distance is 100 km."},{"title":"B","text":"Moon Earth distance is 200 km."}]
        def scorer(action,q,texts,trace):return [0,1] if action=="rerank" else [1,0]
        self.assertEqual(rank("Moon Earth distance",docs,scorer=scorer)[0]["doc"],1)
    def test_fallback(self):
        docs=[{"title":"Moon","text":"Average Moon distance is 384,400 km."}]
        self.assertTrue(context_for("Moon distance",docs,scorer=lambda *a:None))
    def test_manual(self):
        d={"title":"SIMON System Specifications","body":"GPU: NVIDIA GTX 1060","provider":"manual","url":""}
        r=research_hybrid("What GPU does SIMON use?","What GPU does SIMON use?",[d],lambda *a:"SIMON uses an NVIDIA GTX 1060.",lambda:False)
        self.assertEqual(r[1],"source_based")
