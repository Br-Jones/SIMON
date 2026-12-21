import unittest
from unittest.mock import patch,MagicMock
from server import knowledge,providers,films
from server.http_config import PUBLIC_HEADERS

class PublicClientTests(unittest.TestCase):
    def test_wikipedia_header(self):
        with patch("server.knowledge.httpx.Client") as factory:
            response=factory.return_value.__enter__.return_value.get.return_value
            response.json.return_value={"query":{"pages":{}}}
            knowledge.wikipedia("Mount Everest")
            self.assertEqual(factory.call_args.kwargs["headers"],PUBLIC_HEADERS)
    def test_provider_header(self):
        with patch("server.providers.httpx.Client") as factory:
            providers.request("https://www.wikidata.org/w/api.php",{})
            self.assertEqual(factory.call_args.kwargs["headers"],PUBLIC_HEADERS)
    def test_film_header(self):
        factory=MagicMock()
        factory.return_value.__enter__.return_value.get.return_value.json.return_value={}
        films.film_examples(1999,lambda:True,client_factory=factory)
        self.assertEqual(factory.call_args.kwargs["headers"],PUBLIC_HEADERS)
