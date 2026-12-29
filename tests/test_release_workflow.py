from pathlib import Path

import yaml


def test_release_workflow_uses_scoped_github_token_and_accepts_existing_tags():
    workflow = yaml.load(Path('.github/workflows/build-push-image.yml').read_text(), Loader=yaml.BaseLoader)
    assert workflow['permissions']['packages'] == 'write'
    assert workflow['permissions']['contents'] == 'read'
    assert 'workflow_dispatch' in workflow['on']
    assert workflow['on']['workflow_dispatch']['inputs']['tag']['required'] == 'true'
    steps = workflow['jobs']['build']['steps']
    login = next(step for step in steps if step.get('uses', '').startswith('docker/login-action@'))
    assert login['with']['password'] == '${{ secrets.GITHUB_TOKEN }}'
    checkout = next(step for step in steps if step.get('uses', '').startswith('actions/checkout@'))
    assert 'inputs.tag' in checkout['with']['ref']
    build = next(step for step in steps if step.get('uses', '').startswith('docker/build-push-action@'))
    assert 'inputs.tag' in build['with']['tags']
    assert set(build['with']['platforms'].split(',')) == {'linux/amd64', 'linux/arm64'}
    qemu = next(i for i, step in enumerate(steps) if step.get('uses', '').startswith('docker/setup-qemu-action@'))
    verify = next(i for i, step in enumerate(steps) if step.get('name') == 'Build and verify each architecture')
    publish = steps.index(build)
    assert qemu < verify < publish
    assert 'SHOUTRRR_TEST_BINARY' in steps[verify]['run']


def test_tag_push_checkout_pins_event_commit():
    workflow = yaml.load(Path('.github/workflows/build-push-image.yml').read_text(), Loader=yaml.BaseLoader)
    checkout = next(step for step in workflow['jobs']['build']['steps'] if step.get('uses', '').startswith('actions/checkout@'))
    assert 'github.sha' in checkout['with']['ref']
