import unittest,tempfile,io,wave
from pathlib import Path
from server.knowledge import Library
from server.projects import Projects,plan_topics
from server.transcription import validate_wav
class ProjectTests(unittest.TestCase):
    def test_plan(self):
        self.assertEqual(len(plan_topics("astronomy",lambda *a:"invalid")),4)
    def test_project(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"test.db";lib=Library(path);p=Projects(path)
            id=p.create("astronomy",4)
            def collect(q,n,allowed):
                if allowed():yield {"title":q,"text":"astronomy facts","url":"https://example.org/"+q,"provider":"test"}
            p.run(id,"astronomy",4,lambda:True,lambda *a:"invalid",collect,lib.save)
            row=p.list()[0]
            self.assertEqual(row["status"],"completed")
            self.assertEqual(row["count"],4)
            self.assertEqual(len(row["documents"]),4)
    def test_wav(self):
        b=io.BytesIO()
        with wave.open(b,"wb") as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(bytes(320))
        validate_wav(b.getvalue())
        with self.assertRaises(Exception):validate_wav(b"bad")
