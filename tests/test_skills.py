import unittest
from server.skills import route, arithmetic
from decimal import Decimal
class Skills(unittest.TestCase):
    def test_calculation(self):
        self.assertEqual(route("what is three hundred and forty five plus two hundred and fifty three and a half")[1],"The answer is 598.5.")
    def test_safe_arithmetic(self):
        self.assertEqual(arithmetic("2+3*4"),Decimal(14))
        with self.assertRaises(ValueError): arithmetic("__import__('os')")
    def test_distance(self):
        self.assertIn("5280",route("how many feet in one mile")[1])
    def test_volume(self):
        self.assertIn("16",route("convert one gallon to cups")[1])
    def test_timer(self):
        self.assertEqual(route("set a timer for two minutes and thirty seconds")[2]["seconds"],150)
    def test_clock_variants(self):
        for question in ["what time is it", "What time is it?", "What’s the current time?",
                         "what time is it right now", "tell me the time", "what is the time",
                         "what date is it?", "what day is today?", "what's today's date?"]:
            with self.subTest(question=question):
                self.assertEqual(route(question)[0], "clock")
        self.assertIsNone(route("what time is it in Tokyo?"))
    def test_unknown(self):
        self.assertIsNone(route("tell me about mountains"))
if __name__=="__main__": unittest.main()
