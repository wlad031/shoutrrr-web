import subprocess
import time
import math
import os
import json
import yaml
import re
import hmac
from functools import wraps
from flask import Flask, request, jsonify, current_app
from common_python.web import (
    configure_logging,
    load_api_keys,
    create_health_blueprint,
    log_request_info,
)

app = Flask("Shoutrrr Web")
configure_logging(app)
health_bp = create_health_blueprint()
app.register_blueprint(health_bp)
app.before_request(log_request_info)


def require_api_key(function):
    """Preserve legacy authentication and response behavior without logging keys."""
    @wraps(function)
    def decorated(*args, **kwargs):
        auth_config = current_app.config.get("auth_config")
        if not auth_config:
            enabled = bool(os.getenv("AUTH_ENABLED"))
            keys = load_api_keys(os.getenv("API_KEYS_FILE", "api_keys.txt")) if enabled else []
            auth_config = (enabled, keys)
            current_app.config["auth_config"] = auth_config
        enabled, keys = auth_config
        if not enabled:
            return function(*args, **kwargs)
        authorization = request.headers.get("Authorization")
        if authorization:
            parts = authorization.split(" ")
            if len(parts) != 2 or parts[0] != "token":
                return jsonify({"status": "error", "message": "Invalid token"}), 401
            api_key = parts[1]
        else:
            api_key = request.headers.get("X-Api-Key")
        if not api_key:
            return jsonify({"status": "error", "message": "Missing API key"}), 401
        supplied = api_key.encode("utf-8")
        if not any(hmac.compare_digest(supplied, key.encode("utf-8")) for key in keys):
            return jsonify({"status": "error", "message": "Invalid API key"}), 401
        return function(*args, **kwargs)
    return decorated


def load_config(config_path=None):
    """Load the notification configuration from a YAML file."""
    if not config_path:
        config_path = os.getenv("CONFIG_PATH", "config.yml")
    if not os.path.exists(config_path):
        app.logger.error(f"Config file {config_path} does not exist")
        exit(1)
    try:
        app.logger.info(f"Loading configuration from {config_path}")
        with open(config_path, "r") as f:
            config = yaml.safe_load(f)
        config_with_service_names = {}
        for name, service in config.items():
            config_with_service_names[name] = {
                    "name": name,
                    "url": service.get("url"),
                    "is_default": service.get("is_default", False),
                    "tags": service.get("tags", []),
            }
        app.logger.info("Loaded %d configured notification services", len(config_with_service_names))
        return config_with_service_names
    except Exception as e:
        app.logger.error(f"Failed to load configuration from {config_path}: {str(e)}")
        exit(1)


def get_shoutrrr_binary():
    """Return the shoutrrr binary path."""
    return os.getenv("SHOUTRRR_BINARY", "shoutrrr")


config = load_config()
shoutrrr = get_shoutrrr_binary()


def verify_shoutrrr_installed(shoutrrr):
    """Verify that the shoutrrr binary is installed."""
    try:
        output = subprocess.run(
            [shoutrrr, "--version"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=True,
        )
        app.logger.info(f"Detected shoutrrr:{shoutrrr}\n{output.stdout}")
    except subprocess.CalledProcessError as e:
        app.logger.error(f"Shoutrrr binary check failed: {e.stderr.strip()}")
        exit(1)


def verify_urls(shoutrrr, config):
    """Verify all URLs in the configuration."""
    for service in config.values():
        url = service.get("url", None)
        if not service.get("url", None):
            app.logger.error(f"Service {service.get('name')} has no URL")
            exit(1)
        try:
            app.logger.info("Verifying destination %s", service.get("name"))
            subprocess.run(
                [shoutrrr, "verify", "--url", url],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                check=True,
            )
            app.logger.info("Verification successful for destination %s", service.get("name"))
        except subprocess.CalledProcessError:
            app.logger.error(
                "Verification failed for destination %s", service.get("name")
            )
            exit(1)


def prepare_message(message, service):
    """Prepare the message for sending to a particular URL."""
    url = service.get("url")
    if url.startswith("telegram:"):
        app.logger.debug(f"Service: Telegram: {service.get('name')}")
        if "parseMode=MarkdownV2" in url:
            app.logger.debug(f"Service: Telegram MarkdownV2: {service.get('name')}")
            message = re.sub(r"([!\.\-#\(\)])", r"\\\1", message)
            app.logger.debug(f"Escaped message for Telegram MarkdownV2:\n{message}")
    return message


def choose_services(config, tags=None):
    result = []
    if not tags:
        app.logger.debug(f"No tags requested, looking for default services...")
        result = [
            (name, service)
            for name, service in config.items()
            if service.get("is_default", False)
        ]
        if not result:
            app.logger.error("No default URLs found. Check configuration.")
    else:
        requested_tags = [tag.lower() for tag in tags]
        result = [
            (name, service)
            for name, service in config.items()
            if any(rt in service.get("tags", []) for rt in requested_tags)
        ]
        if not result:
            app.logger.error(
                f"Requested tags: {tags}, but no matching configuration found"
            )
    return result


def send_notification(shoutrrr, config, message, tags=None, *, independent_messages=False, timeout=None):
    """Send a notification using the shoutrrr binary based on tags."""

    target_services = choose_services(config, tags)
    deadline = time.monotonic() + timeout if timeout is not None else None

    res = []
    for name, service in target_services:
        url = service.get("url")
        try:
            app.logger.info(f"Sending message to {name}:\n{message}")
            prepared_message = prepare_message(message, service)
            if not independent_messages:
                message = prepared_message
            options = {}
            if deadline is not None:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError("Notification delivery timed out")
                options["timeout"] = remaining
            subprocess.run(
                [shoutrrr, "send", "--url", url, "--message", prepared_message],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                check=True,
                **options,
            )
            app.logger.info(f"Message sent successfully to {name}")
            res.append({"url": url, "success": True})
        except subprocess.TimeoutExpired as exc:
            raise TimeoutError("Notification delivery timed out") from exc
        except subprocess.CalledProcessError:
            app.logger.error("Error sending message to destination %s", name)
            res.append({"url": url, "success": False})
    return res


def build_message(data):
    """Build the message string from the incoming data."""
    if "message" in data:
        return data["message"]
    return f"Unknown message:\n{json.dumps(data)}"


@app.route("/send", methods=["POST"])
@require_api_key
def send():
    data = request.json or {}
    message = build_message(data)
    tags = data.get("tags", None)
    send_result = send_notification(shoutrrr, config, message, tags)
    len_success = len([r for r in send_result if r["success"]])
    if send_result and len_success == len(send_result):
        return jsonify({"status": "success", "message": "Notification sent"}), 200
    if send_result and len_success > 0:
        return (
            jsonify(
                {
                    "status": "partial_success",
                    "message": "Notification sent",
                    "success": len_success,
                    "failed": len(send_result) - len_success,
                }
            ),
            200,
        )
    return jsonify({"status": "error", "message": "Notification failed"}), 500


@app.route("/notify", methods=["POST"])
@require_api_key
def apprise_notify():
    """Accept the documented, configured-destination subset of Apprise API."""
    def error(message, status=400):
        return jsonify({"error": message, "details": []}), status

    # Do not silently accept Apprise features that this adapter cannot honor.
    if (request.args or any(mimetype == "text/event-stream" and quality > 0
                   for mimetype, quality in request.accept_mimetypes)
            or any(key.lower().startswith("x-apprise-") for key in request.headers.keys())):
        return error("Apprise query parameters and headers are not supported")
    if request.mimetype == "application/json":
        data = request.get_json(silent=True)
    elif request.mimetype in ("application/x-www-form-urlencoded", "multipart/form-data"):
        if request.files or any(len(values) != 1 for _, values in request.form.lists()):
            return error("Attachments and repeated fields are not supported")
        data = request.form.to_dict()
    elif request.mimetype == "text/plain":
        data = {"body": request.get_data(as_text=True)}
    else:
        return error("Unsupported content type")
    if not isinstance(data, dict):
        return error("Expected an object")
    if set(data) - {"body", "title", "tag", "type", "format"}:
        return error("Unsupported notification field")
    body = data.get("body")
    title = data.get("title", "")
    tag = data.get("tag", "")
    if not isinstance(body, str) or not body.strip():
        return error("A non-empty body is required")
    if not isinstance(title, str) or not isinstance(tag, str):
        return error("Title and tag must be strings")
    try:
        for text in (body, title):
            if "\x00" in text:
                raise ValueError("NUL in text")
            os.fsencode(text)
    except (UnicodeError, ValueError):
        return error("Body and title must be valid subprocess text")
    if data.get("type", "info") != "info" or data.get("format", "text") != "text":
        return error("Only info notifications in text format are supported")
    if tag and tag != "all" and not re.fullmatch(r"[A-Za-z0-9_.-]+", tag):
        return error("Only a single tag is supported")
    message = f"{title}\n{body}" if title else body
    selected_config = (
        {name: {**service, "is_default": True} for name, service in config.items()}
        if tag == "all" else config
    )
    try:
        results = send_notification(shoutrrr, selected_config, message, [tag] if tag and tag != "all" else None, independent_messages=True)
    except OSError:
        app.logger.exception("Unable to execute notification delivery")
        return error("One or more notifications failed", 424)
    if not results:
        return error("No matching configured destinations")
    if not all(result["success"] for result in results):
        return error("One or more notifications failed", 424)
    return jsonify({"error": None, "details": []}), 200


class LocalDelivery:
    """Deliver router payloads without an HTTP request to this application."""

    def __init__(self, timeout):
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("REQUEST_TIMEOUT must be finite and positive")
        self.timeout = timeout

    def send(self, payload):
        results = send_notification(shoutrrr, config, payload["message"], payload.get("tags"), timeout=self.timeout)
        succeeded = sum(result["success"] for result in results)
        if results and succeeded == len(results):
            return {"status": "success", "message": "Notification sent"}
        if succeeded:
            return {"status": "partial_success", "message": "Notification sent",
                    "success": succeeded, "failed": len(results) - succeeded}
        raise OSError("Notification delivery failed")


def register_webhooks(application):
    from shoutrrr_web.router.config import Settings
    from shoutrrr_web.router.web import create_blueprint

    settings = Settings.from_env()
    application.register_blueprint(create_blueprint(settings, LocalDelivery(settings.request_timeout)))


if os.getenv("WEBHOOK_ROUTER_ENABLED", "").lower() in ("1", "true", "yes", "on"):
    register_webhooks(app)


def main():
    verify_shoutrrr_installed(shoutrrr)
    verify_urls(shoutrrr, config)


if __name__ == "__main__":
    main()
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 80)))
