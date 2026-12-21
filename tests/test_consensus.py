import unittest
from server.intelligence_consensus import spec_for,refine,adjusted,context_for,consensus,check,research_consensus,measure
from server.web_reader import Reader

class ConsensusTests(unittest.TestCase):
    def doc(self,title,text,url):
        return {"title":title,"text":text,"provider":"Web page","url":url}
    def test_refine_keeps_category(self):
        self.assertIn("movies came out in 1999",refine("What movies came out in 1999?",1))
        self.assertIn("speed of light",refine("What is the speed of light?",1))
    def test_measurement_consensus(self):
        docs=[self.doc("Moon distance","The average distance between Earth and Moon is 384,400 km.","https://nasa.gov/a"),self.doc("Moon distance","The average distance between Earth and Moon is 384 400 kilometres.","https://rmg.co.uk/a")]
        spec=spec_for("How far is the Moon from Earth?")
        self.assertIsNotNone(consensus(spec,adjusted(spec,docs,lambda *a:None),docs))
    def test_same_publisher_not_consensus(self):
        docs=[self.doc("Moon distance","The average distance between Earth and Moon is 384,400 km.","https://nasa.gov/a"),self.doc("Moon distance","The average distance between Earth and Moon is 384 400 kilometres.","https://science.nasa.gov/a")]
        spec=spec_for("How far is the Moon from Earth?")
        self.assertIsNone(consensus(spec,adjusted(spec,docs,lambda *a:None),docs))
    def test_speed_not_distance(self):
        self.assertEqual(measure("300,000 km/s","distance"),[])
    def test_private_no_verifier(self):
        d={"title":"SIMON System Specifications","body":"SIMON runs with an NVIDIA GTX 1060 GPU.","provider":"manual","url":""}
        calls=[]
        def generate(*args):calls.append(args);return "SIMON uses an NVIDIA GTX 1060 GPU."
        result=research_consensus("What GPU does SIMON use?","What GPU does SIMON use?",[d],generate,lambda:True,search=lambda *a:self.fail("Private search"))
        self.assertEqual(result[1],"source_based")
        self.assertEqual(len(calls),1)
    def test_list_numbers(self):
        spec=spec_for("What movies came out in 1999?")
        self.assertTrue(check("1. The Matrix\n2. Fight Club",[({"text":"The Matrix and Fight Club came out in 1999."},"")],spec))
    def test_table_rows(self):
        p=Reader();p.feed("<table><tr><td>1</td><td>The Matrix</td><td>1999</td></tr></table>")
        self.assertIn("1 | The Matrix | 1999",p.text())
