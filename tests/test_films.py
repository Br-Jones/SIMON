import unittest
from server.films import film_year,film_examples
from server.evidence import factual
class FilmTests(unittest.TestCase):
    def test_question(self):
        self.assertEqual(film_year("what movies came out in 1999"),1999)
        self.assertIsNone(film_year("best movies in 1999"))
        self.assertIsNone(film_year("how many movies came out in 1999"))
        self.assertIsNone(film_year("what movies came out in 1999 and 2000"))
    def test_permission(self):
        self.assertIsNone(film_examples(1999,lambda:False))
    def test_factual(self):
        self.assertTrue(factual("list movies released in 1999"))
