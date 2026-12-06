"""What a sign-in says about its device (ADR-054)."""
import pytest
from django.test import RequestFactory

from apps.users.infrastructure.http.device import device_of

IPHONE_SAFARI = ('Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) '
                 'Version/18.1 Mobile/15E148 Safari/604.1')
ANDROID_CHROME = ('Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) '
                  'Chrome/131.0 Mobile Safari/537.36')
EDGE_WINDOWS = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 '
                'Safari/537.36 Edg/131.0')
FIREFOX_MAC = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 14.1; rv:132.0) Gecko/20100101 Firefox/132.0'


@pytest.mark.parametrize('user_agent, browser, system', [
    (IPHONE_SAFARI, 'Safari', 'iOS'),
    (ANDROID_CHROME, 'Chrome', 'Android'),
    (EDGE_WINDOWS, 'Edge', 'Windows'),
    (FIREFOX_MAC, 'Firefox', 'macOS'),
    ('curl/8.0', '', ''),
])
def test_the_browser_and_system_are_read_from_the_user_agent(user_agent, browser, system):
    device = device_of(RequestFactory().get('/', HTTP_USER_AGENT=user_agent))

    assert (device.client, device.browser, device.operating_system) == ('web', browser, system)


def test_the_app_is_known_by_its_header():
    device = device_of(RequestFactory().get('/', HTTP_X_KWABA_CLIENT='mobile-ios', HTTP_USER_AGENT='Kwaba/1 CFNetwork',
                                            HTTP_X_KWABA_DEVICE_NAME='iPhone 15'))

    assert (device.client, device.browser, device.operating_system, device.device_name) == (
        'ios', '', 'iOS', 'iPhone 15')


def test_the_device_name_is_one_short_line():
    device = device_of(RequestFactory().get('/', HTTP_X_KWABA_DEVICE_NAME='Pixel​\n  7' + 'x' * 100))

    assert device.device_name.startswith('Pixel 7')
    assert len(device.device_name) == 60
