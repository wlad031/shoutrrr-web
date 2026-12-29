import importlib.util
from pathlib import Path
from unittest.mock import patch


def test_webhook_delivers_via_local_shoutrrr(tmp_path, monkeypatch):
    config = tmp_path / 'config.yml'
    config.write_text('target:\n  url: "generic://test"\n  tags: [alerts]\n')
    (tmp_path / 'example.lua').write_text(
        'function transform(event, ctx) return {message = event.text .. ":" .. ctx.route, tags = {"alerts"}} end'
    )
    monkeypatch.setenv('CONFIG_PATH', str(config))
    monkeypatch.setenv('SCRIPTS_DIR', str(tmp_path))
    monkeypatch.setenv('WEBHOOK_ROUTER_ENABLED', 'true')
    spec = importlib.util.spec_from_file_location('combined_app', Path(__file__).parents[1] / 'shoutrrr-web.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with patch.object(module.subprocess, 'run') as run:
        response = module.app.test_client().post('/webhook/example/team', json={'text': 'hello'})
    assert response.status_code == 200
    assert response.json['status'] == 'sent'
    assert response.json['shoutrrr']['status'] == 'success'
    assert run.call_args.args[0] == ['shoutrrr', 'send', '--url', 'generic://test', '--message', 'hello:example/team']


def test_local_delivery_reports_partial_and_failure(tmp_path, monkeypatch):
    config = tmp_path / 'config.yml'
    config.write_text('target:\n  url: "generic://test"\n  tags: [alerts]\n')
    (tmp_path / 'example.lua').write_text(
        'function transform(event, ctx) return {message="hello", tags={"alerts"}} end'
    )
    monkeypatch.setenv('CONFIG_PATH', str(config))
    monkeypatch.setenv('SCRIPTS_DIR', str(tmp_path))
    monkeypatch.setenv('WEBHOOK_ROUTER_ENABLED', 'true')
    spec = importlib.util.spec_from_file_location('combined_failures', Path(__file__).parents[1] / 'shoutrrr-web.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    client = module.app.test_client()
    with patch.object(module, 'send_notification', return_value=[{'success': True}, {'success': False}]):
        partial = client.post('/webhook/example', json={})
    assert partial.json['status'] == 'sent'
    assert partial.json['shoutrrr']['status'] == 'partial_success'
    with patch.object(module, 'send_notification', return_value=[]):
        failure = client.post('/webhook/example', json={})
    assert failure.json['status'] == 'send_failed'


def test_router_disabled_by_default(tmp_path, monkeypatch):
    config = tmp_path / 'config.yml'
    config.write_text('target:\n  url: "generic://test"\n  is_default: true\n')
    monkeypatch.setenv('CONFIG_PATH', str(config))
    monkeypatch.delenv('WEBHOOK_ROUTER_ENABLED', raising=False)
    spec = importlib.util.spec_from_file_location('combined_disabled', Path(__file__).parents[1] / 'shoutrrr-web.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.app.test_client().post('/webhook/example', json={}).status_code == 404


def test_destination_urls_are_not_logged_during_startup(tmp_path, monkeypatch, caplog):
    config = tmp_path / 'config.yml'
    config.write_text('target:\n  url: "generic://secret-token"\n  tags: [alerts]\n')
    monkeypatch.setenv('CONFIG_PATH', str(config))
    monkeypatch.delenv('WEBHOOK_ROUTER_ENABLED', raising=False)
    spec = importlib.util.spec_from_file_location('combined_logging', Path(__file__).parents[1] / 'shoutrrr-web.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with patch.object(module.subprocess, 'run'):
        module.verify_urls('shoutrrr', module.config)
    assert 'secret-token' not in caplog.text

def test_webhook_delivery_oserror_returns_send_failed(tmp_path, monkeypatch):
    config = tmp_path / 'config.yml'
    config.write_text('target:\n  url: "generic://test"\n  tags: [alerts]\n')
    (tmp_path / 'example.lua').write_text('function transform(event, ctx) return {message="hello", tags={"alerts"}} end')
    monkeypatch.setenv('CONFIG_PATH', str(config))
    monkeypatch.setenv('SCRIPTS_DIR', str(tmp_path))
    monkeypatch.setenv('WEBHOOK_ROUTER_ENABLED', 'true')
    spec = importlib.util.spec_from_file_location('combined_missing_binary', Path(__file__).parents[1] / 'shoutrrr-web.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with patch.object(module.subprocess, 'run', side_effect=FileNotFoundError('secret executable path')):
        response = module.app.test_client().post('/webhook/example', json={})
    assert response.status_code == 200
    assert response.json['status'] == 'send_failed'
    assert 'secret executable path' not in response.get_data(as_text=True)


def test_webhook_script_read_oserror_is_transform_failure(tmp_path, monkeypatch):
    config = tmp_path / 'config.yml'
    config.write_text('target:\n  url: "generic://test"\n  is_default: true\n')
    monkeypatch.setenv('CONFIG_PATH', str(config))
    monkeypatch.setenv('SCRIPTS_DIR', str(tmp_path))
    monkeypatch.setenv('WEBHOOK_ROUTER_ENABLED', 'true')
    spec = importlib.util.spec_from_file_location('combined_read_error', Path(__file__).parents[1] / 'shoutrrr-web.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with patch('shoutrrr_web.router.lua.LuaTransformer.transform', side_effect=OSError('read failed')):
        response = module.app.test_client().post('/webhook/example', json={})
    assert response.status_code == 400
    assert response.json['error'] == 'read failed'


def test_webhook_delivery_has_one_fanout_deadline(tmp_path, monkeypatch):
    config = tmp_path / 'config.yml'
    config.write_text('first:\n  url: "generic://one"\n  tags: [alerts]\nsecond:\n  url: "generic://two"\n  tags: [alerts]\n')
    (tmp_path / 'example.lua').write_text('function transform(event, ctx) return {message="hello", tags={"alerts"}} end')
    monkeypatch.setenv('CONFIG_PATH', str(config))
    monkeypatch.setenv('SCRIPTS_DIR', str(tmp_path))
    monkeypatch.setenv('WEBHOOK_ROUTER_ENABLED', 'true')
    monkeypatch.setenv('REQUEST_TIMEOUT', '10')
    spec = importlib.util.spec_from_file_location('combined_deadline', Path(__file__).parents[1] / 'shoutrrr-web.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with patch.object(module.time, 'monotonic', side_effect=[100, 101, 105]), patch.object(module.subprocess, 'run') as run:
        response = module.app.test_client().post('/webhook/example', json={})
    assert response.json['status'] == 'sent'
    assert [call.kwargs['timeout'] for call in run.call_args_list] == [9, 5]

def test_webhook_timeout_returns_sanitized_failure(tmp_path, monkeypatch):
    import subprocess
    config = tmp_path / 'config.yml'
    config.write_text('target:\n  url: "generic://secret"\n  tags: [alerts]\n')
    (tmp_path / 'example.lua').write_text('function transform(event, ctx) return {message="hello", tags={"alerts"}} end')
    monkeypatch.setenv('CONFIG_PATH', str(config))
    monkeypatch.setenv('SCRIPTS_DIR', str(tmp_path))
    monkeypatch.setenv('WEBHOOK_ROUTER_ENABLED', 'true')
    spec = importlib.util.spec_from_file_location('combined_timeout', Path(__file__).parents[1] / 'shoutrrr-web.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with patch.object(module.subprocess, 'run', side_effect=subprocess.TimeoutExpired('generic://secret', 10)):
        response = module.app.test_client().post('/webhook/example', json={})
    assert response.status_code == 200
    assert response.json['status'] == 'send_failed'
    assert 'generic://secret' not in response.get_data(as_text=True)

def test_local_delivery_reaps_a_timed_out_process(tmp_path, monkeypatch):
    import time
    config = tmp_path / 'config.yml'
    config.write_text('target:\n  url: "generic://test"\n  tags: [alerts]\n')
    binary = tmp_path / 'slow-shoutrrr'
    binary.write_text('#!/usr/bin/env python3\nimport time\ntime.sleep(10)\n')
    binary.chmod(0o755)
    (tmp_path / 'example.lua').write_text('function transform(event, ctx) return {message="hello", tags={"alerts"}} end')
    monkeypatch.setenv('CONFIG_PATH', str(config))
    monkeypatch.setenv('SCRIPTS_DIR', str(tmp_path))
    monkeypatch.setenv('WEBHOOK_ROUTER_ENABLED', 'true')
    monkeypatch.setenv('SHOUTRRR_BINARY', str(binary))
    monkeypatch.setenv('REQUEST_TIMEOUT', '0.2')
    spec = importlib.util.spec_from_file_location('combined_real_timeout', Path(__file__).parents[1] / 'shoutrrr-web.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    start = time.monotonic()
    response = module.app.test_client().post('/webhook/example', json={})
    elapsed = time.monotonic() - start
    assert 0.15 <= elapsed < 3
    assert response.json['status'] == 'send_failed'

def test_nul_message_returns_json_error_and_never_runs_delivery(tmp_path, monkeypatch):
    config = tmp_path / 'config.yml'
    config.write_text('target:\n  url: "generic://test"\n  tags: [alerts]\n')
    (tmp_path / 'example.lua').write_text('function transform(event, ctx) return {message=event.text, tags={"alerts"}} end')
    monkeypatch.setenv('CONFIG_PATH', str(config))
    monkeypatch.setenv('SCRIPTS_DIR', str(tmp_path))
    monkeypatch.setenv('WEBHOOK_ROUTER_ENABLED', 'true')
    spec = importlib.util.spec_from_file_location('combined_nul', Path(__file__).parents[1] / 'shoutrrr-web.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with patch.object(module.subprocess, 'run') as run:
        response = module.app.test_client().post('/webhook/example', json={'text': 'bad\x00message'})
    assert response.status_code == 400
    assert response.is_json
    assert 'error' in response.json
    run.assert_not_called()


def test_suppressed_nul_message_remains_ignored(tmp_path, monkeypatch):
    config = tmp_path / 'config.yml'
    config.write_text('target:\n  url: "generic://test"\n  tags: [alerts]\n')
    (tmp_path / 'example.lua').write_text('function transform(event, ctx) return {message=event.text, tags={"alerts"}, send=false} end')
    monkeypatch.setenv('CONFIG_PATH', str(config))
    monkeypatch.setenv('SCRIPTS_DIR', str(tmp_path))
    monkeypatch.setenv('WEBHOOK_ROUTER_ENABLED', 'true')
    spec = importlib.util.spec_from_file_location('combined_nul_ignored', Path(__file__).parents[1] / 'shoutrrr-web.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with patch.object(module.subprocess, 'run') as run:
        response = module.app.test_client().post('/webhook/example', json={'text': 'bad\x00message'})
    assert response.status_code == 200
    assert response.json['status'] == 'ignored'
    run.assert_not_called()
