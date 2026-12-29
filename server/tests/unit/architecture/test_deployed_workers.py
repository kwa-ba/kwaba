"""A worker left out of the deployment script never starts, or keeps running an old version, without any error."""
import re
from pathlib import Path

import pytest

VPS = Path(__file__).resolve().parents[4] / 'deploy' / 'vps'

pytestmark = pytest.mark.skipif(not VPS.is_dir(), reason='server folder alone, without the deployment files')


def _server_services() -> dict[str, bool]:
    """Services of the server image: True for a one-off tool (profile « tools »), which never stays started."""
    compose = (VPS / 'compose.yml').read_text()
    blocks = re.findall(r'^  ([\w-]+):\n    <<: \*server\n((?:    .*\n|\n)*)', compose, re.MULTILINE)
    return {name: 'profiles: [tools]' in block for name, block in blocks}


def test_the_deployment_starts_every_service_of_the_server_image():
    services = {name for name, is_tool in _server_services().items() if not is_tool}
    assert {'api', 'agenda'} <= services
    script = (VPS / 'scripts' / 'deploy.sh').read_text()
    [started] = re.findall(r'^kwaba_compose up -d --wait (api .+)$', script, re.MULTILINE)
    assert set(started.split()) == services


def test_the_deployment_runs_the_migrations_before_the_new_version():
    assert _server_services()['migrate']
    script = (VPS / 'scripts' / 'deploy.sh').read_text()
    assert script.index('kwaba_compose run --rm --no-deps migrate\n') < script.index('kwaba_compose up -d --wait api')
