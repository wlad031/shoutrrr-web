# Changelog

All notable changes to this project will be documented in this file.

## [0.7.0](https://github.com/wlad031/shoutrrr-web/releases/tag/0.7.0) - 2026-12-29

### Changed
- Use the maintained [nicholas-fedor/shoutrrr](https://github.com/nicholas-fedor/shoutrrr) fork, [version 0.29.0](https://github.com/nicholas-fedor/shoutrrr/releases/tag/v0.29.0), in the container image for AMD64 and ARM64.
- Publish multi-architecture images after binary smoke checks and integration tests.

### Added
- Optional real-binary integration tests using local fake ntfy and Telegram services.

## [0.6.2](https://github.com/wlad031/shoutrrr-web/releases/tag/0.6.2) - 2026-12-29

### Fixed
- Reject invalid webhook delivery messages, including messages containing NUL characters.

### Changed
- Exercise real webhook delivery timeouts in the test suite.

## [0.6.1](https://github.com/wlad031/shoutrrr-web/releases/tag/0.6.1) - 2026-12-29

### Fixed
- Bound webhook fan-out by a shared delivery deadline and preserve JSON error responses.

## [0.6.0](https://github.com/wlad031/shoutrrr-web/releases/tag/0.6.0) - 2026-12-29

### Added
- Integrated optional webhook routing and Lua transforms into the notification service, including nested routes and script administration.
- Added execution time and memory limits for Lua transforms.

### Changed
- Deliver transformed notifications in process while preserving existing notification APIs and authentication compatibility.

## [0.3.1](https://github.com/wlad031/shoutrrr-web/releases/tag/0.3.1) - 2026-12-29

### Fixed
- Validate Apprise message text and isolate formatting between destinations.
- Pin tag-triggered image builds to the triggering commit.

### Changed
- Publish container images using the GitHub Actions token with package permissions.

## [0.3.0](https://github.com/wlad031/shoutrrr-web/releases/tag/0.3.0) - 2026-12-29

### Added
- A configured-destination stateless Apprise-compatible notification endpoint.

## [0.2.3](https://github.com/wlad031/shoutrrr-web/releases/tag/0.2.3) - 2025-02-23

### Changed
- Escaping for special characters in Telegram MarkdownV2 messages: added `(` and `)` characters.

## [0.2.2](https://github.com/wlad031/shoutrrr-web/releases/tag/0.2.2) - 2025-02-21

This release doesn't bring significant changes, just a little bit better logging and refactoring.

## [0.2.1](https://github.com/wlad031/shoutrrr-web/releases/tag/0.2.1) - 2025-02-18

### Added
- Escaping for special characters in Telegram MarkdownV2 messages

## [0.2.0](https://github.com/wlad031/shoutrrr-web/releases/tag/0.2.0) - 2025-02-18

Since I'm made changes in [common-python](https://github.com/wlad031/common-python) library, the same applies here.

### Added
- Authentication can now be disabled by setting `AUTH_ENABLED` environment variable to `false` (default).

### Deprecated
- `X-Api-Key` header is deprecated in favor of `Authorization` header with `token api_key` format

## [0.1.1](https://github.com/wlad031/shoutrrr-web/releases/tag/0.1.1) - 2025-02-14

### Changed
- Set up the container image build and publishing workflow.

## [0.1.0](https://github.com/wlad031/shoutrrr-web/releases/tag/0.1.0) - 2025-02-12

### Added
- Initial release of shoutrrr-web
- Flask-based web interface for Shoutrrr
- RESTful API endpoint `/send` for sending notifications
- Support for multiple notification services via YAML configuration
- Tag-based notification routing
- API key authentication
- Health check endpoint `/health`
- Docker support with health checks
- Environment variable configuration
- Example configuration files
