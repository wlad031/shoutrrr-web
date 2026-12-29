from pathlib import Path

import pytest

from shoutrrr_web.router.lua import LuaTransformer
from shoutrrr_web.router.scripts import ScriptRepository


SCRIPTS = Path(__file__).parent / 'fixtures' / 'router_scripts'


@pytest.mark.parametrize('name,event,expected_tags,expected_text', [
    ('alertmanager', {'status': 'firing', 'alerts': []}, ['alerts'], 'Alertmanager firing'),
    ('arr', {'eventType': 'Test'}, ['arr'], 'Test'),
    ('backrest', {'Event': 1, 'Task': 'backup'}, ['alerts', 'important_push'], 'backup'),
    ('docker-event', {'event': 'start', 'container': {'Name': '/example'}}, ['alerts'], 'example'),
    ('nextcloud-files-scan', {'status': 'success', 'user': 'alice'}, ['alerts'], 'alice'),
    ('trading-binance', {'request': {'ticker': 'BTCUSDT'}}, ['trading'], 'BTCUSDT'),
    ('wud-pr-bridge', {'status': 'failure', 'step': 'build'}, ['alerts', 'important_push'], 'build'),
])
def test_deployed_transforms(name, event, expected_tags, expected_text):
    result = LuaTransformer(ScriptRepository(SCRIPTS)).transform(name, event, name)
    assert result['tags'] == expected_tags
    assert expected_text in result['message']


def test_resolved_arr_alert_is_suppressed():
    event = {'status': 'resolved', 'alerts': [{'labels': {'notification_tag': 'arr'}}]}
    result = LuaTransformer(ScriptRepository(SCRIPTS)).transform('alertmanager', event, 'alertmanager')
    assert result['send'] is False
    assert result['tags'] == ['arr']
