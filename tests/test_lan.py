import unittest,base64
from server.lan import access
class LanTests(unittest.TestCase):
    def test_access(self):
        pw="a-long-test-password"
        auth="Basic "+base64.b64encode(("simon:"+pw).encode()).decode()
        def run(client="192.168.1.20",host="192.168.1.10",origin="",authorization=auth,lan=True):
            return access(client,host,origin,"http",host+":8000",authorization,lan,pw,"192.168.1.10")
        self.assertEqual(run(),200)
        self.assertEqual(run(authorization=""),401)
        self.assertEqual(run(client="8.8.8.8"),403)
        self.assertEqual(run(host="evil.example"),403)
        self.assertEqual(run(origin="http://evil.example"),403)
        self.assertEqual(run(origin="http://192.168.1.10:8000"),200)
        self.assertEqual(run(lan=False),403)
        self.assertEqual(run(client="127.0.0.1",host="localhost",lan=False,authorization=""),200)

    def test_password_free_testing(self):
        def run(client="10.0.0.20",host="10.0.0.5",origin="",bypass=True):
            return access(client,host,origin,"http",host+":8000","",True,"","10.0.0.5",bypass)
        self.assertEqual(run(),200)
        self.assertEqual(run(bypass=False),401)
        self.assertEqual(run(client="8.8.8.8"),403)
        self.assertEqual(run(host="evil.example"),403)
        self.assertEqual(run(origin="http://evil.example"),403)
