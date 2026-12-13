import unittest
from server.intelligence_qa import stable_spec,validate_candidate,supported_span,evidence_rank,query_variants,research_qa
class QATests(unittest.TestCase):
    def test_number_word(self):
        s=stable_spec("How many planets are in the solar system?")
        self.assertTrue(validate_candidate(s,"8",[({"text":"Our solar system has eight planets."},"")]))
    def test_not_echo(self):
        s=stable_spec("Who was Albert Einstein?")
        self.assertFalse(validate_candidate(s,"Albert Einstein",[({"text":"Albert Einstein was a theoretical physicist."},"")]))
    def test_title_ranking(self):
        s=stable_spec("Who was Albert Einstein?")
        docs=[{"title":"Hans Albert Einstein","text":"Hans Albert Einstein was a Swiss-American engineer and son of Albert Einstein.","url":"https://en.wikipedia.org/wiki/Hans_Albert_Einstein"},{"title":"Albert Einstein","text":"Albert Einstein was a German-born theoretical physicist best known for developing the theory of relativity.","url":"https://en.wikipedia.org/wiki/Albert_Einstein"}]
        self.assertEqual(evidence_rank(s,docs,lambda *a:None)[0]["doc"],1)
    def test_list_query(self):
        self.assertIn("list of movies of 1999",query_variants("What movies came out in 1999?"))
    def test_boundary(self):
        self.assertFalse(supported_span("Fe","Female"))
    def test_private(self):
        def fail(*a):raise AssertionError("Unexpected network/model call")
        self.assertEqual(research_qa("What GPU does SIMON use?","What GPU does SIMON use?",[],fail,lambda:True,search=fail)[1],"no_evidence")
    def test_no_veto(self):
        from unittest.mock import patch
        docs=[{"title":"Presidents of the United States","text":"George Washington was the first president of the United States.","url":"https://example.org/presidents","provider":"Web page"}]
        calls=[]
        def generate(*a):calls.append(a);return "George Washington"
        with patch("server.intelligence_qa.infer",return_value=None):
            answer,verification,_,_=research_qa("Who was the first US president?","Who was the first US president?",[],generate,lambda:True,search=lambda *a:docs)
        self.assertEqual(answer,"George Washington")
        self.assertEqual(len(calls),1)
        self.assertEqual(verification,"source_based")

    def test_shadow_returns_rejected_draft(self):
        from unittest.mock import patch
        docs=[{"title":"Ada Lovelace","text":"Ada Lovelace was an English mathematician known for her work on the Analytical Engine.","url":"https://example.org/ada","provider":"Web page"}]
        draft="Ada Lovelace was an English mathematician who worked on the Analytical Engine."
        events=[]
        with patch.dict("os.environ",{"SIMON_STRICT_VALIDATION":"0"}),patch("server.intelligence_qa.infer",return_value=None):
            answer,verification,sources,_=research_qa("Who was Ada Lovelace?","Who was Ada Lovelace?",[],lambda *a:draft,lambda:True,search=lambda *a:docs,trace=lambda *a:events.append(a))
        self.assertEqual(answer,draft)
        self.assertEqual(verification,"unvalidated")
        self.assertEqual(sources,[])
        self.assertTrue(any(x[0]=="validation_shadow" for x in events))
