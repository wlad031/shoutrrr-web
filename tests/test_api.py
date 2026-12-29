import importlib.util
import json
from pathlib import Path
from unittest.mock import patch

import pytest


@pytest.fixture
def app(tmp_path, monkeypatch):
    cfg = tmp_path / 'config.yml'
    cfg.write_text('default:\n  url: "generic://default"\n  is_default: true\nalerts:\n  url: "generic://alerts"\n  tags: [alert]\n')
    monkeypatch.setenv('CONFIG_PATH', str(cfg))
    spec = importlib.util.spec_from_file_location('shoutrrr_web', Path(__file__).parents[1] / 'shoutrrr-web.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.app.config.update(TESTING=True, auth_config=(True, ['secret']))
    return module


@pytest.fixture
def client(app):
    return app.app.test_client()


AUTH = {'Authorization': 'token secret'}


def test_legacy_send_and_authentication(client, app):
    assert client.post('/send', json={'message': 'hello'}).status_code == 401
    with patch.object(app.subprocess, 'run') as run:
        response = client.post('/send', json={'message': 'hello', 'tags': ['alert']}, headers=AUTH)
    assert response.status_code == 200
    assert response.json == {'status': 'success', 'message': 'Notification sent'}
    assert run.call_args.args[0] == ['shoutrrr', 'send', '--url', 'generic://alerts', '--message', 'hello']


def test_legacy_failure_and_partial_failure(client, app):
    with patch.object(app, 'send_notification', return_value=[{'success': True}, {'success': False}]):
        response = client.post('/send', json={'message': 'hello'}, headers=AUTH)
    assert response.json == {'status': 'partial_success', 'message': 'Notification sent', 'success': 1, 'failed': 1}
    with patch.object(app, 'send_notification', return_value=[]):
        assert client.post('/send', json={'message': 'hello'}, headers=AUTH).status_code == 500


def test_apprise_json_success_and_auth(client, app):
    assert client.post('/notify', json={'body': 'hello'}).status_code == 401
    with patch.object(app.subprocess, 'run') as run:
        response = client.post('/notify', json={'body': 'hello'}, headers=AUTH)
    assert response.status_code == 200
    assert response.is_json
    assert response.json['error'] is None
    assert isinstance(response.json['details'], list)
    assert run.call_args.args[0] == ['shoutrrr', 'send', '--url', 'generic://default', '--message', 'hello']


@pytest.mark.parametrize('content_type,data', [
    ('application/x-www-form-urlencoded', {'body': 'hello'}),
    ('text/plain', 'hello'),
])
def test_apprise_content_types(client, app, content_type, data):
    with patch.object(app.subprocess, 'run') as run:
        response = client.post('/notify', data=data, content_type=content_type, headers=AUTH)
    assert response.status_code == 200
    assert run.call_args.args[0][-1] == 'hello'


def test_apprise_title_and_tag(client, app):
    with patch.object(app.subprocess, 'run') as run:
        response = client.post('/notify', json={'body': 'hello', 'title': 'Alert', 'tag': 'alert'}, headers=AUTH)
    assert response.status_code == 200
    assert run.call_args.args[0][-3:] == ['generic://alerts', '--message', 'Alert\nhello']


@pytest.mark.parametrize('payload', [None, [], {}, {'body': 5}, {'body': ''}, {'body': 'x', 'urls': ['https://example.com']}, {'body': 'x', 'format': 'html'}, {'body': 'x', 'type': 'warning'}, {'body': 'x', 'tag': 'a+b'}, {'body': 'x', 'unknown': 'value'}])
def test_apprise_rejects_invalid_or_unsupported_requests(client, app, payload):
    with patch.object(app.subprocess, 'run') as run:
        response = client.post('/notify', data=json.dumps(payload), content_type='application/json', headers=AUTH)
    assert response.status_code == 400
    assert response.is_json
    assert isinstance(response.json['error'], str) and response.json['error']
    assert isinstance(response.json['details'], list)
    run.assert_not_called()


def test_apprise_delivery_failures(client, app):
    with patch.object(app, 'send_notification', return_value=[{'success': True}, {'success': False}]):
        response = client.post('/notify', json={'body': 'hello'}, headers=AUTH)
        assert response.status_code == 424
        assert isinstance(response.json['error'], str) and response.json['error']
        assert isinstance(response.json['details'], list)
    with patch.object(app, 'send_notification', return_value=[]):
        assert client.post('/notify', json={'body': 'hello'}, headers=AUTH).status_code == 400


def test_apprise_all_tag_includes_nondefaults(client, app):
    with patch.object(app.subprocess, 'run') as run:
        response = client.post('/notify', json={'body': 'x', 'tag': 'all'}, headers=AUTH)
    assert response.status_code == 200
    assert run.call_count == 2


@pytest.mark.parametrize('path,headers', [('/notify?tag=alert', AUTH), ('/notify', {**AUTH, 'X-Apprise-Config-ID': 'saved'}), ('/notify', {**AUTH, 'Accept': 'text/event-stream'})])
def test_apprise_does_not_ignore_unsupported_controls(client, app, path, headers):
    with patch.object(app.subprocess, 'run') as run:
        response = client.post(path, json={'body': 'x'}, headers=headers)
    assert response.status_code == 400
    run.assert_not_called()


def test_apprise_operating_system_send_error(client, app):
    with patch.object(app.subprocess, 'run', side_effect=OSError('unavailable')):
        response = client.post('/notify', json={'body': 'x'}, headers=AUTH)
    assert response.status_code == 424
    assert 'unavailable' not in response.get_data(as_text=True)


def test_apprise_multipart_and_attachments(client, app):
    import io
    with patch.object(app.subprocess, 'run') as run:
        assert client.post('/notify', data={'body': 'hello'}, content_type='multipart/form-data', headers=AUTH).status_code == 200
        run.reset_mock()
        response = client.post('/notify', data={'body': 'hello', 'attach': (io.BytesIO(b'data'), 'x.txt')}, content_type='multipart/form-data', headers=AUTH)
    assert response.status_code == 400
    run.assert_not_called()


def test_apprise_subprocess_failure(client, app):
    import subprocess
    with patch.object(app.subprocess, 'run', side_effect=subprocess.CalledProcessError(1, 'shoutrrr', stderr='secret')):
        response = client.post('/notify', json={'body': 'hello'}, headers=AUTH)
    assert response.status_code == 424
    assert 'secret' not in response.get_data(as_text=True)


def test_apprise_rejects_bad_json_and_media_type(client, app):
    with patch.object(app.subprocess, 'run') as run:
        assert client.post('/notify', data='{', content_type='application/json', headers=AUTH).status_code == 400
        assert client.post('/notify', data='hello', content_type='text/html', headers=AUTH).status_code == 400
    run.assert_not_called()


def test_apprise_accepts_wildcard_accept_header(client, app):
    with patch.object(app.subprocess, 'run'):
        response = client.post('/notify', json={'body': 'hello'}, headers={**AUTH, 'Accept': '*/*'})
    assert response.status_code == 200


@pytest.mark.parametrize('field,value', [('body', 'invalid\x00text'), ('body', '\ud800'), ('title', 'invalid\x00title'), ('title', '\ud800')])
def test_apprise_invalid_subprocess_text_is_json_error(client, app, field, value):
    payload = {'body': 'hello', field: value}
    with patch.object(app.subprocess, 'run', side_effect=ValueError('bad argument')) as run:
        response = client.post('/notify', json=payload, headers=AUTH)
    assert response.status_code == 400
    assert response.is_json and isinstance(response.json['error'], str)
    run.assert_not_called()


def test_apprise_fanout_formats_each_destination_independently(client, app):
    app.config = {
        'telegram': {'url': 'telegram://test?parseMode=MarkdownV2', 'is_default': True},
        'generic': {'url': 'generic://test', 'is_default': True},
    }
    with patch.object(app.subprocess, 'run') as run:
        response = client.post('/notify', json={'body': 'Alert!'}, headers=AUTH)
    assert response.status_code == 200
    assert [call.args[0][-1] for call in run.call_args_list] == ['Alert\\!', 'Alert!']


def test_configured_auth_loader_protects_apprise(client, app, tmp_path, monkeypatch):
    keys = tmp_path / 'keys.txt'
    keys.write_text('secret\n')
    monkeypatch.setenv('AUTH_ENABLED', '1')
    monkeypatch.setenv('API_KEYS_FILE', str(keys))
    app.app.config.pop('auth_config', None)
    with patch.object(app.subprocess, 'run') as run:
        assert client.post('/notify', json={'body': 'hello'}).status_code == 401
        run.assert_not_called()
        assert client.post('/notify', json={'body': 'hello'}, headers=AUTH).status_code == 200
        run.assert_called_once()


def test_legacy_truthy_auth_setting_and_invalid_token_response(client, app, tmp_path, monkeypatch):
    keys = tmp_path / 'keys.txt'
    keys.write_text('secret\n')
    monkeypatch.setenv('AUTH_ENABLED', '0')
    monkeypatch.setenv('API_KEYS_FILE', str(keys))
    app.app.config.pop('auth_config', None)
    response = client.post('/send', json={'message': 'hello'}, headers={'Authorization': 'Bearer secret'})
    assert response.status_code == 401
    assert response.json == {'status': 'error', 'message': 'Invalid token'}
    assert client.post('/send', json={'message': 'hello'}).status_code == 401
    with patch.object(app.subprocess, 'run'):
        assert client.post('/send', json={'message': 'hello'}, headers=AUTH).status_code == 200
