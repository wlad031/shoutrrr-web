# shoutrrr-web

[![GitHub release (latest by date)](https://img.shields.io/github/v/release/wlad031/shoutrrr-web?style=for-the-badge&label=release&labelColor=282828&color=B8BB26&logo=github&logoColor=EBDBB2)](https://github.com/wlad031/shoutrrr-web/releases)
[![Docker Pulls](https://img.shields.io/docker/pulls/wlad031/shoutrrr-web?style=for-the-badge&label=pulls&labelColor=282828&color=83A598&logo=docker&logoColor=EBDBB2)](https://hub.docker.com/r/wlad031/shoutrrr-web)
[![License](https://img.shields.io/github/license/wlad031/shoutrrr-web?style=for-the-badge&label=license&labelColor=282828&color=D3869B)](https://github.com/wlad031/shoutrrr-web/blob/master/LICENSE)
[![GitHub issues](https://img.shields.io/github/issues/wlad031/shoutrrr-web?style=for-the-badge&label=issues&labelColor=282828&color=FE8019&logo=github&logoColor=EBDBB2)](https://github.com/wlad031/shoutrrr-web/issues)

![Warning: This project is vibecoded](assets/badges/warning.svg)

A Flask-based web interface for the [Shoutrrr](https://shoutrrr.nickfedor.com/) notification router, enabling HTTP-based access to various notification services. The container uses the [nicholas-fedor/shoutrrr](https://github.com/nicholas-fedor/shoutrrr) fork of the [original containrrr project](https://github.com/containrrr/shoutrrr).

[Docker Hub](https://hub.docker.com/r/wlad031/shoutrrr-web) | [Changelog](CHANGELOG.md) | [Contributing](CONTRIBUTING.md)

## Motivation

Shoutrrr is a powerful notification router that supports multiple services like Slack, Discord, Email, and more. However, it's primarily designed as a CLI tool. shoutrrr-web bridges this gap by providing a RESTful API interface to Shoutrrr, making it easy to:

- Send notifications from any application that can make HTTP requests
- Route notifications based on tags
- Configure multiple notification services with different purposes
- Manage notification routing through simple YAML configuration

## Installation

### Prerequisites

- Python 3.x
- [Shoutrrr CLI](https://containrrr.dev/shoutrrr/v0.8) installed and available in PATH

### Security

When `AUTH_ENABLED` is set to any non-empty value (including `0`), `/send` and `/notify` require an `X-Api-Key` header or `Authorization: token <key>`. API keys are stored in a text file (default: `api_keys.txt`), one key per line. Authentication is disabled only when `AUTH_ENABLED` is unset or empty. Webhook and script-read/test endpoints have separate access considerations described below.

Example `api_keys.txt`:
```text
your-api-key-1
your-api-key-2
```

### Steps

1. Clone the repository:
   ```bash
   git clone https://github.com/username/shoutrrr-web.git
   cd shoutrrr-web
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Set up API keys:
   ```bash
   cp keys-example.txt api_keys.txt
   # Edit api_keys.txt to add your API keys (one per line)
   ```

4. Create a configuration file based on the example:
   ```bash
   cp config-example.yml config.yml
   ```

4. Edit `config.yml` to add your notification services:
   ```yaml
   service1:
     url: "your-shoutrrr-url"
     is_default: true
     tags:
       - alert
       - notification
   ```

## Usage

### Docker Compose

You can run shoutrrr-web using Docker Compose. Here's a basic example:

```yaml
version: '3'
services:
  shoutrrr-web:
    image: ghcr.io/wlad031/shoutrrr-web:0.7.0
    environment:
      - PORT=80
      - CONFIG_PATH=/config/config.yml
      - API_KEYS_FILE=/config/api_keys.txt
      - AUTH_ENABLED=1
    volumes:
      - ./config:/config
    ports:
      - "80:80"
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:80/health"]
      interval: 30s
      timeout: 10s
      retries: 3
```

Make sure to create a `config` directory with your `config.yml` and `api_keys.txt` files before starting the container.

### Starting the Server (Manual)

```bash
export CONFIG_PATH=my_config.yml # Optional: defaults to config.yml
export API_KEYS_FILE=my_api_keys.txt  # Optional: defaults to api_keys.txt
python shoutrrr-web.py
```

The server will start on port 80 by default. You can change this using the `PORT` environment variable.

### API Endpoints

#### Health Check
```bash
curl http://localhost:80/health
```
Returns `200 OK` with `{"status": "healthy"}` when the service is running properly. This endpoint does not require authentication and is useful for monitoring and container orchestration.

#### Notifications

Send a notification to default services:
```bash
curl -X POST http://localhost:80/send \
  -H "Content-Type: application/json" \
  -H "X-Api-Key: your-api-key" \
  -d '{"message": "Hello, World!"}'
```

Send a notification to services with specific tags:
```bash
curl -X POST http://localhost:80/send \
  -H "Content-Type: application/json" \
  -H "X-Api-Key: your-api-key" \
  -d '{
    "message": "Alert: System CPU usage high",
    "tags": ["alert"]
  }'
```

#### Apprise-compatible notifications

`POST /notify` implements a **subset** of the stateless [Apprise API 2.4.0 notification schema](https://github.com/caronc/apprise-api/blob/86ae26bca99c583bdca911ee06fd8a8b0e6aa519/swagger.yaml). It uses the same API-key authentication as `/send` when `AUTH_ENABLED` is set and sends only to destinations configured in this service. Authentication is disabled when `AUTH_ENABLED` is unset. For example:

```bash
curl -X POST http://localhost:80/notify \
  -H 'Content-Type: application/json' \
  -H 'Authorization: token your-api-key' \
  -d '{"body":"CPU usage high", "title":"Alert", "tag":"alert"}'
```

JSON, URL-encoded and multipart forms accept a required non-empty string `body` and optional string `title` and `tag`. Plain `text/plain` bodies are also accepted. A title is prepended to the body with a newline. With no tag, the configured defaults are selected; `all` selects all configured destinations, and a single tag selects matching configured destinations. A successful response is HTTP 200 with JSON `{"error": null, "details": []}`. Invalid or unsupported input and no matching destinations return HTTP 400; a complete or partial delivery failure returns HTTP 424. Errors use the same JSON shape with a non-null `error`. Authentication failures retain the existing service response.

This is not a full Apprise server: request-provided URLs, saved configurations, attachments, templates, tag expressions, query parameters, `X-Apprise-*` headers, streaming, HTML/Markdown, and notification types other than `info` are not supported and are rejected. Only `format: "text"` and `type: "info"` may be supplied. Responses are JSON rather than negotiated logs. Existing `/send` behavior is unchanged.

### Webhook transforms

Set `WEBHOOK_ROUTER_ENABLED=1` to enable the optional router and mount a directory of Lua scripts at `SCRIPTS_DIR` (default `/scripts`). The first path segment in `POST /webhook/<route>` selects `<segment>.lua`; the full route is available as `ctx.route`. Each script defines `transform(event, ctx)` and returns a table with non-empty `message`, optional `tags` (default `alerts`), and optional `send = false` to suppress delivery. Notifications use this application's configured destinations directly.

`REQUEST_TIMEOUT` sets the positive, finite delivery deadline in seconds across all destinations for one webhook (default 10). Set the dispatcher HTTP timeout and reclaim interval longer than this deadline, allowing additional time for Lua execution and network overhead. `/send` and `/notify` are unaffected.

The router also exposes `GET /scripts`, `GET /scripts/<name>`, `POST /scripts/<name>/test`, `PUT /scripts/<name>`, and `DELETE /scripts/<name>`. Writes and deletes require `ROUTER_ADMIN_TOKEN` and an `X-Admin-Token` or `Authorization: Bearer` header; with no admin token they are disabled. Script reads, tests, and webhook execution are unauthenticated, as in the standalone router. Restrict network access and do not store credentials in scripts. Mount the directory read-only when scripts are managed outside the application. Lua execution is subject to an allocation limit and a CPU-time hook; these are not a substitute for process isolation or ingress resource controls.

### Configuration

The application uses a YAML configuration file to define notification services:

- `url`: The Shoutrrr URL for the service
- `is_default`: (boolean) Whether to send to this service when no tags are specified
- `tags`: (list) Tags for selective notification routing

Example configuration:
```yaml
service1:
  url: "slack://token@channel"
  is_default: true
  tags:
    - alert
    - monitoring

service2:
  url: "discord://token@channel"
  is_default: false
  tags:
    - logs
    - debug
```

### Environment Variables

- `CONFIG_PATH`: Path to the YAML configuration file
- `API_KEYS_FILE`: Path to the API keys file (default: "api_keys.txt")
- `PORT`: Server port (default: 80)
- `SHOUTRRR_BINARY`: Path to the Shoutrrr binary (default: "shoutrrr")

### Running tests

Create a Python virtual environment, install the development dependencies, and run the test suite:

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest -q
```

If the system Python lacks `ensurepip`, use `uv` instead:

```bash
uv venv --python 3.14 .venv
uv pip install --python .venv/bin/python -r requirements-dev.txt
.venv/bin/python -m pytest -q
```

The tests use temporary configuration and mock notification delivery; they do not send messages to real providers. To also exercise a real Shoutrrr binary against local fake ntfy and Telegram servers, run:

```bash
SHOUTRRR_TEST_BINARY=/path/to/shoutrrr .venv/bin/python -m pytest -q
```

The container image uses [nicholas-fedor/shoutrrr v0.29.0](https://github.com/nicholas-fedor/shoutrrr/releases/tag/v0.29.0). See the fork's [README](https://github.com/nicholas-fedor/shoutrrr#readme), [changelog](https://github.com/nicholas-fedor/shoutrrr/blob/main/CHANGELOG.md), and [documentation](https://shoutrrr.nickfedor.com/) for details and supported service URLs.

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE.md)  file for details.
