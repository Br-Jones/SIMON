import tempfile,unittest
from pathlib import Path
from server.knowledge import Library
class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.lib=Library(Path(self.tmp.name)/"test.db")
    def tearDown(self):self.tmp.cleanup()
    def test_manual_search_delete(self):
        id=self.lib.save("Telescope","The telescope focal length is 900 mm.")
        self.assertEqual(self.lib.search("telescope")[0]["id"],id)
        self.lib.delete(id)
        self.assertFalse(self.lib.search("telescope"))
    def test_expiry(self):
        self.lib.save("Mars","Planet",provider="test",ttl=-1)
        self.assertFalse(self.lib.search("Mars"))
    def test_research_permission(self):
        id=self.lib.enqueue("Mars")
        self.lib.run(id,"Mars",lambda:False,lambda *a: self.fail("network called"))
        self.assertEqual(self.lib.jobs()[0]["status"],"failed")
    def test_research_saves(self):
        id=self.lib.enqueue("Mars")
        self.lib.run(id,"Mars",lambda:True,lambda *a:[{"title":"Mars","text":"Planet","url":"https://example.org/mars","provider":"test"}])
        self.assertEqual(self.lib.jobs()[0]["status"],"completed")
        self.assertEqual(len(self.lib.search("Mars")),1)
