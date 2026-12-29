import tempfile
import unittest
from pathlib import Path

from shoutrrr_web.router.config import Settings
from shoutrrr_web.router.scripts import ScriptRepository
from shoutrrr_web.router.web import create_blueprint
from flask import Flask


class FakeTransformer:
    def __init__(self, payload):
        self.payload = payload
        self.calls = []

    def transform(self, name, event, route):
        self.calls.append((name, event, route))
        return self.payload.copy()


class FakeShoutrrr:
    def __init__(self):
        self.payloads = []

    def send(self, payload):
        self.payloads.append(payload)
        return {"id": "sent"}


class WebTest(unittest.TestCase):
    def setUp(self):
        self.temporary_dir = tempfile.TemporaryDirectory()
        scripts = ScriptRepository(Path(self.temporary_dir.name))
        self.transformer = FakeTransformer({"message": "hello", "tags": ["alerts"]})
        self.shoutrrr = FakeShoutrrr()
        app = Flask(__name__)
        app.register_blueprint(create_blueprint(
            Settings(scripts_dir=Path(self.temporary_dir.name), admin_token="admin"),
            scripts=scripts,
            transformer=self.transformer,
            shoutrrr=self.shoutrrr,
        ))
        self.client = app.test_client()

    def tearDown(self):
        self.temporary_dir.cleanup()

    def test_script_write_requires_admin_token(self):
        response = self.client.put("/scripts/test", json={"content": "-- script"})
        self.assertEqual(response.status_code, 401)

        response = self.client.put(
            "/scripts/test",
            headers={"X-Admin-Token": "admin"},
            json={"content": "-- script"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {"name": "test", "status": "saved"})

    def test_webhook_forwards_transform_payload(self):
        response = self.client.post("/webhook/alertmanager/team-a", json={"alerts": []})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["status"], "sent")
        self.assertEqual(
            self.transformer.calls,
            [("alertmanager", {"alerts": []}, "alertmanager/team-a")],
        )
        self.assertEqual(
            self.shoutrrr.payloads, [{"message": "hello", "tags": ["alerts"]}]
        )

    def test_webhook_can_suppress_forwarding(self):
        self.transformer.payload["send"] = False

        response = self.client.post("/webhook/alertmanager", json={})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["status"], "ignored")
        self.assertEqual(self.shoutrrr.payloads, [])
