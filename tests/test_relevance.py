import unittest
from server.agent import rank,research
from server.providers import public_queries
class RelevanceTests(unittest.TestCase):
    def test_entity_query(self):
        self.assertEqual(public_queries("how tall is mount everest")[0],"mount everest")
    def test_rank(self):
        docs=[{"title":"The Miocene elevation of Mount Everest","provider":"OpenAlex","text":"Prehistoric elevation of Mount Everest."},{"title":"Mount Everest","provider":"Wikipedia","text":"Mount Everest is 8,848.86 metres high."}]
        self.assertEqual([x["title"] for x in rank("how tall is mount everest",docs)],["Mount Everest"])
        self.assertTrue(rank("research Miocene elevation of Mount Everest",docs))
    def test_cached_irrelevant_does_not_block_lookup(self):
        old={"title":"The Miocene elevation of Mount Everest","provider":"OpenAlex","text":"Mount Everest prehistoric elevation."}
        new={"title":"Mount Everest","provider":"Wikipedia","text":"Mount Everest is 8,848.86 metres high."}
        queries=[]
        def wiki(q):queries.append(q);return [new]
        replies=iter(["Mount Everest is 8,848.86 metres high.","SUPPORTED"])
        result=research("how tall is mount everest","how tall is mount everest",[old],lambda *a:next(replies),lambda:True,providers={"Wikipedia":wiki})
        self.assertEqual(result[1],"source_checked")
        self.assertEqual(queries,["mount everest"])
