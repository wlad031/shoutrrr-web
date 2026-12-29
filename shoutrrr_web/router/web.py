import hmac
from typing import Any

from flask import Blueprint, current_app, jsonify, request

from .config import Settings
from .lua import LuaTransformer
from .scripts import ScriptRepository


def create_blueprint(settings, shoutrrr, scripts=None, transformer=None):
    """Create router routes using an injected notification delivery adapter."""
    scripts = scripts or ScriptRepository(settings.scripts_dir)
    transformer = transformer or LuaTransformer(scripts)
    app = Blueprint("webhook_router", __name__)

    @app.get("/scripts")
    def list_scripts():
        return jsonify({"scripts": scripts.list()})

    @app.get("/scripts/<name>")
    def get_script(name: str):
        try:
            return jsonify(
                {"name": scripts.path_for(name).stem, "content": scripts.read(name)}
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except FileNotFoundError:
            return jsonify({"error": "not found"}), 404

    @app.put("/scripts/<name>")
    def put_script(name: str):
        if error := admin_error(settings):
            return jsonify(error[0]), error[1]
        try:
            content = (request.get_json(silent=True) or {}).get("content")
            if not isinstance(content, str):
                return jsonify(
                    {"error": "JSON body must include string field 'content'"}
                ), 400
            return jsonify({"status": "saved", "name": scripts.write(name, content)})
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @app.delete("/scripts/<name>")
    def delete_script(name: str):
        if error := admin_error(settings):
            return jsonify(error[0]), error[1]
        try:
            return jsonify({"status": "deleted", "name": scripts.delete(name)})
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @app.post("/scripts/<name>/test")
    def test_script(name: str):
        event, error = json_event()
        if error:
            return jsonify({"error": error}), 400
        try:
            return jsonify({"payload": transformer.transform(name, event, name)})
        except Exception as exc:
            current_app.logger.exception("script test failed")
            return jsonify({"error": str(exc)}), 400

    @app.post("/webhook/<path:route>")
    def webhook(route: str):
        event, error = json_event()
        if error:
            return jsonify({"error": error}), 400
        script_name = route.strip("/").split("/", 1)[0]
        try:
            payload = transformer.transform(script_name, event, route.strip("/"))
            if payload.pop("send", True) is False:
                return jsonify(
                    {"status": "ignored", "script": script_name, "payload": payload}
                )
            if "\x00" in payload["message"]:
                raise ValueError("Notification message contains a NUL character")
        except FileNotFoundError as exc:
            return jsonify({"error": str(exc)}), 404
        except Exception as exc:
            current_app.logger.exception("webhook transform failed")
            return jsonify({"error": str(exc)}), 400
        try:
            result = shoutrrr.send(payload)
        except OSError:
            current_app.logger.warning("failed to send shoutrrr message")
            return jsonify(
                {
                    "status": "send_failed",
                    "script": script_name,
                    "payload": payload,
                    "error": "Notification delivery failed",
                }
            )
        except Exception:
            # Preserve the legacy JSON 400 contract for invalid delivery inputs.
            current_app.logger.warning("invalid notification delivery input")
            return jsonify({"error": "Invalid notification delivery input"}), 400
        return jsonify(
            {
                "status": "sent",
                "script": script_name,
                "payload": payload,
                "shoutrrr": result,
            }
        )

    return app


def admin_error(settings: Settings) -> tuple[dict[str, str], int] | None:
    if not settings.admin_token:
        return {"error": "ROUTER_ADMIN_TOKEN is not configured"}, 403
    token = request.headers.get("X-Admin-Token") or request.headers.get(
        "Authorization", ""
    ).removeprefix("Bearer ")
    if not hmac.compare_digest(token.encode("utf-8"), settings.admin_token.encode("utf-8")):
        return {"error": "unauthorized"}, 401
    return None


def json_event() -> tuple[dict[str, Any], str | None]:
    event = request.get_json(silent=True) or {}
    if not isinstance(event, dict):
        return {}, "json body must be an object"
    return event, None
