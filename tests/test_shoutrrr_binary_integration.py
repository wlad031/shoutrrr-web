"""Optional end-to-end checks against a real Shoutrrr binary and a local fake ntfy server.

Set SHOUTRRR_TEST_BINARY to the binary path to run these tests. No real
notification provider is contacted.
"""

import importlib.util
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest


@pytest.fixture
def integration_app(tmp_path, monkeypatch):
    binary = os.environ.get("SHOUTRRR_TEST_BINARY")
    if not binary:
        pytest.skip("set SHOUTRRR_TEST_BINARY to exercise a real Shoutrrr binary")

    requests = []
    request_headers = []
    response_status = {"value": 200}

    class NtfyHandler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            requests.append((self.path, body))
            request_headers.append(dict(self.headers))
            self.send_response(response_status["value"])
            self.end_headers()
            self.wfile.write(b'{"ok":true,"result":{"message_id":1}}')

        def log_message(self, format, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), NtfyHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        config = tmp_path / "config.yml"
        config.write_text(
            f'default:\n  url: "ntfy://127.0.0.1:{server.server_port}/test?disabletls=yes&Title=Production%20title"\n'
            '  is_default: true\n  tags: [alert, arr]\n'
            f'telegram:\n  url: "telegram://123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi@telegram?'
            f'chats=123&parseMode=MarkdownV2&preview=no&apiurl=http%3A%2F%2F127.0.0.1%3A{server.server_port}"\n'
            '  tags: [telegram]\n'
        )
        monkeypatch.setenv("CONFIG_PATH", str(config))
        monkeypatch.setenv("SHOUTRRR_BINARY", binary)
        monkeypatch.setenv("WEBHOOK_ROUTER_ENABLED", "true")
        monkeypatch.setenv("SCRIPTS_DIR", str(Path(__file__).parent / "fixtures" / "router_scripts"))
        spec = importlib.util.spec_from_file_location(
            "shoutrrr_integration", Path(__file__).parents[1] / "shoutrrr-web.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.app.config.update(TESTING=True, auth_config=(True, ["secret"]))
        yield module.app.test_client(), requests, request_headers, response_status
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_send_and_notify_use_real_binary(integration_app):
    client, requests, request_headers, _ = integration_app
    headers = {"Authorization": "token secret"}
    response = client.post("/send", json={"message": "local send", "tags": ["alert"]}, headers=headers)
    assert response.status_code == 200
    response = client.post("/notify", json={"body": "local notify"}, headers=headers)
    assert response.status_code == 200
    assert requests == [("/test", b"local send"), ("/test", b"local notify")]
    assert [headers["Title"] for headers in request_headers] == ["Production title", "Production title"]


def test_webhook_transform_delivers_via_real_binary(integration_app):
    client, requests, _, _ = integration_app
    response = client.post(
        "/webhook/arr/health", json={"eventType": "Test", "instanceName": "Local arr"}
    )
    assert response.status_code == 200
    assert response.json["status"] == "sent"
    assert len(requests) == 1
    assert requests[0][0] == "/test"
    assert b"Local arr" in requests[0][1]


def test_real_binary_sends_telegram_with_existing_query_parameters(integration_app):
    client, requests, _, _ = integration_app
    response = client.post(
        "/send", json={"message": "local telegram", "tags": ["telegram"]},
        headers={"Authorization": "token secret"},
    )
    assert response.status_code == 200
    assert len(requests) == 1
    path, body = requests[0]
    assert path.endswith("/sendMessage")
    payload = json.loads(body)
    assert payload["chat_id"] == "123"
    assert payload["text"] == "local telegram"
    assert payload["parse_mode"] == "MarkdownV2"
    assert payload["link_preview_options"]["is_disabled"] is True


def test_real_binary_delivery_failure_is_reported(integration_app):
    client, requests, _, response_status = integration_app
    response_status["value"] = 500
    response = client.post(
        "/notify", json={"body": "local failure"}, headers={"Authorization": "token secret"}
    )
    assert response.status_code == 424
    assert requests == [("/test", b"local failure")]
