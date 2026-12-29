from unittest import TestCase
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.core.access import AccessPolicy, AccessGuard, session_router, COOKIE
from app.core.security import add_local_guards


class AccessTests(TestCase):
    def setUp(self):
        self.token = "test-access-secret-for-fixture-only-12345"
        self.policy = AccessPolicy(self.token)
        app = FastAPI()
        app.add_middleware(AccessGuard, policy=self.policy)
        add_local_guards(app)
        app.include_router(session_router(self.policy))
        @app.get("/documents/")
        def docs():
            return {"documents": []}
        @app.post("/chat/")
        def chat():
            return {"response": "test"}
        self.client = TestClient(app, base_url="http://localhost")

    def test_session_cookie_and_logout(self):
        self.assertEqual(self.client.get("/documents/").status_code, 401)
        self.assertFalse(self.client.get("/session/").json()["authenticated"])
        response = self.client.post("/session/", json={"token": self.token})
        self.assertEqual(response.status_code, 200)
        cookie = response.headers["set-cookie"].lower()
        self.assertIn("httponly", cookie)
        self.assertIn("samesite=strict", cookie)
        self.assertNotIn(self.token, cookie)
        self.assertEqual(self.client.get("/documents/").status_code, 200)
        self.client.delete("/session/")
        self.assertEqual(self.client.get("/documents/").status_code, 401)

    def test_bearer_tampered_expired_cookie(self):
        self.assertEqual(self.client.get("/documents/", headers={"Authorization": "Bearer " + self.token}).status_code, 200)
        self.client.cookies.set(COOKIE, self.policy.issue() + "tampered")
        self.assertEqual(self.client.get("/documents/").status_code, 401)
        with patch("app.core.access.time.time", return_value=1):
            expired = self.policy.issue()
        self.client.cookies.set(COOKIE, expired)
        self.assertEqual(self.client.get("/documents/").status_code, 401)

    def test_rate_limited_login_and_chat(self):
        for _ in range(5):
            self.assertEqual(self.client.post("/session/", json={"token":"wrong"}).status_code, 401)
        self.assertEqual(self.client.post("/session/", json={"token":self.token}).status_code, 429)
        for _ in range(12):
            self.assertEqual(self.client.post("/chat/", headers={"Authorization": "Bearer " + self.token}).status_code, 200)
        response = self.client.post("/chat/", headers={"Authorization": "Bearer " + self.token})
        self.assertEqual(response.status_code, 429)
        self.assertIn("retry-after", response.headers)

    def test_cross_origin_login_rejected(self):
        self.assertEqual(self.client.post("/session/", json={"token":self.token},
                                         headers={"Origin":"https://foreign.invalid"}).status_code, 403)
