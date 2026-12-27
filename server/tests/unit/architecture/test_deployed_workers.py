"""A worker left out of the deployment script never starts, or keeps running an old version, without any error."""
import re
from pathlib import Path

import pytest

VPS = Path(__file__).resolve().parents[4] / 'deploy' / 'vps'

pytestmark = pytest.mark.skipif(not VPS.is_dir(), reason='server folder alone, without the deployment files')


def test_the_deployment_starts_every_service_of_the_server_image():
    compose = (VPS / 'compose.yml').read_text()
    services = set(re.findall(r'^  ([\w-]+):\n    <<: \*server$', compose, re.MULTILINE))
    assert {'api', 'agenda'} <= services
    script = (VPS / 'scripts' / 'deploy.sh').read_text()
    [started] = re.findall(r'^kwaba_compose up -d --wait (api .+)$', script, re.MULTILINE)
    assert set(started.split()) == services
