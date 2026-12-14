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


    def test_context_keeps_neighboring_examples(self):
        from server.intelligence_qa import full_context
        docs=[{"title":"Local orchard varieties"}]
        ranked=[{"doc":0,"id":"P1","score":20,"text":"The orchard grows several varieties.","context":"The orchard grows several varieties. Examples include Gala, Fuji, Honeycrisp and Braeburn."}]
        chosen=full_context(ranked,docs)
        self.assertIn("Honeycrisp",chosen[0][1])
        self.assertIn("Braeburn",chosen[0][0]["text"])

    def test_context_budget(self):
        from server.intelligence_qa import full_context
        docs=[{"title":"Orchard"}]
        ranked=[{"doc":0,"id":"P1","score":20,"text":"Gala is an apple.","context":"Gala is an apple. "+"x"*500}]
        chosen=full_context(ranked,docs,budget=60)
        self.assertEqual(chosen[0][0]["text"],"Gala is an apple.")
        self.assertLessEqual(sum(len(line)+1 for _,line in chosen),60)

    def test_retry_unknown_with_same_evidence(self):
        from unittest.mock import patch
        docs=[{"title":"Ada Lovelace","text":"Ada Lovelace was an English mathematician known for her work on the Analytical Engine.","url":"https://example.org/ada","provider":"Web page"}]
        calls=[];searches=[]
        def generate(*args):
            calls.append(args)
            return "UNKNOWN" if len(calls)==1 else "Ada Lovelace was an English mathematician known for her work on the Analytical Engine."
        def search(*args):
            searches.append(args);return docs
        with patch("server.intelligence_qa.infer",return_value=None):
            answer,_,_,_=research_qa("Who was Ada Lovelace?","Who was Ada Lovelace?",[],generate,lambda:True,search=search)
        self.assertIn("mathematician",answer)
        self.assertEqual(len(calls),2)
        self.assertEqual(len(searches),1)

    def test_content_grade_independent(self):
        from server.benchmark import CASES,grade,answer_grade
        result={"answer":"Albert Einstein developed the theory of relativity.","verification":"unvalidated"}
        self.assertEqual(grade(CASES[1],result),"incomplete")
        self.assertEqual(answer_grade(CASES[1],result),"match")
        self.assertEqual(answer_grade(CASES[1],{**result,"answer":"UNKNOWN"}),"incomplete")

    def test_private_grade_detects_external_search(self):
        from server.benchmark import answer_grade
        case=["What is the fixture's code?","cedar","CEDAR","private"]
        self.assertEqual(answer_grade(case,{"answer":"CEDAR","verification":"unvalidated","inspection":[{"skill":"consensus_search"}]}),"review")
