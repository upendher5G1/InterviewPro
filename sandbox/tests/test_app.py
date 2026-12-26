import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["SANDBOX_TOKEN"] = "test-token"
from fastapi.testclient import TestClient  # noqa: E402

import app as sandbox_app  # noqa: E402


class AppTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(sandbox_app.app)

    def post(self, body, token="test-token"):
        return self.client.post("/run", json=body, headers={"Authorization": f"Bearer {token}"})

    def test_requires_token(self):
        self.assertEqual(self.post({"language": "python", "code": "print(1)"}, token="wrong").status_code, 401)
        self.assertEqual(self.client.post("/run", json={"language": "python", "code": "print(1)"}).status_code, 401)

    def test_runs_code(self):
        r = self.post({"language": "python", "code": "print(input()[::-1])", "stdin": "abc"})
        self.assertEqual(r.json()["stdout"].strip(), "cba")

    def test_rejects_unsupported_language_and_oversized_code(self):
        self.assertEqual(self.post({"language": "ruby", "code": "x"}).status_code, 422)
        self.assertEqual(self.post({"language": "python", "code": "x" * 30000}).status_code, 422)


if __name__ == "__main__":
    unittest.main()
