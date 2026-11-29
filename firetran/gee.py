"""
Google Earth Engine session.

By default, the SHARED ACCOUNT of MonitorEO (as the Borreguiles app and the MonitorEO
tools do): the program asks MonitorEO's service (the "broker", on Cloud Run) for a
one-hour token of the monitoreo-public service account, renewed automatically; no key
travels with the program. Each installation has an anonymous identifier (the same file
as MonitorEO, ~/.config/monitoreo/user_id) that tags its computations and gives it some
hours of Earth Engine computing per month.

With a Google Cloud project registered in Earth Engine, the user's own Google account
instead (ee.Authenticate() opens the browser once per computer).
"""
from __future__ import annotations

import datetime as dt
import os
import re
import secrets
import urllib.parse

BROKER = 'https://monitoreo-broker-872770286973.europe-west1.run.app'
USER_ID_FILE = os.path.join('~', '.config', 'monitoreo', 'user_id')
REGISTER_URL = 'https://code.earthengine.google.com/register'

_user = None
_shared = False
_ready = False


class BrokerError(RuntimeError):
    def __init__(self, message, code=None):
        super().__init__(message)
        self.code = code


def _broker(path, timeout=30, **params):
    import requests
    url = os.environ.get('MONITOREO_BROKER', BROKER).rstrip('/') + path
    if params:
        url += '?' + urllib.parse.urlencode(params)
    r = requests.get(url, timeout=timeout, headers={'User-Agent': 'firetran-plot-finder'})
    if r.status_code != 200:
        if 'json' not in r.headers.get('Content-Type', ''):
            raise BrokerError(f'HTTP {r.status_code}')
        d = r.json()
        raise BrokerError(d.get('error') or f'HTTP {r.status_code}', d.get('code'))
    return r.json()


def user_id() -> str:
    """Anonymous identifier of this installation (shared with MonitorEO tools)."""
    global _user
    if _user:
        return _user
    path = os.path.expanduser(USER_ID_FILE)
    try:
        with open(path, encoding='utf-8') as f:
            text = f.read().strip()
        if re.fullmatch(r'mo-[0-9a-f]{16}', text):
            _user = text
            return _user
    except OSError:
        pass
    _user = 'mo-' + secrets.token_hex(8)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(_user + '\n')
    except OSError:
        pass
    return _user


def _shared_token():
    d = _broker('/token', user=user_id())
    expires = dt.datetime.fromtimestamp(d['expires_at'], dt.timezone.utc).replace(tzinfo=None)
    return d['access_token'], expires, d['project']


def shared_usage():
    """Hours left this month for this installation on the shared account, or None."""
    try:
        return _broker('/usage', timeout=10, user=user_id())
    except Exception:                                    # noqa: BLE001
        return None


OWN_ACCOUNT = ('To continue, use your own account: enter a Google Cloud project '
               f'registered in Earth Engine ({REGISTER_URL}).')


def initialize(project: str | None = None) -> tuple[bool, str]:
    """Start Earth Engine. Without a project, with MonitorEO's shared account.
    Returns (ok, message)."""
    global _shared, _ready
    import ee
    project = (project or '').strip() or None
    if project:
        try:
            ee.Initialize(project=project)
            ee.Number(1).getInfo()
        except Exception as e:                           # noqa: BLE001
            _ready = False
            return False, (f'Earth Engine could not start with project {project}: {e}. '
                           'If this computer has never used Earth Engine, authenticate '
                           'first.')
        _shared, _ready = False, True
        return True, f'Earth Engine with your project {project}'
    try:
        import google.oauth2.credentials
        token, expires, proj = _shared_token()
        creds = google.oauth2.credentials.Credentials(
            token, expiry=expires,
            refresh_handler=lambda request, scopes=None: _shared_token()[:2])
        ee.Initialize(credentials=creds, project=proj)
        ee.data.setDefaultWorkloadTag(user_id())
        ee.Number(1).getInfo()
    except BrokerError as e:
        _ready = False
        if e.code == 'spent':
            return False, ('This computer has used up its monthly hours on the shared '
                           'MonitorEO account (they renew on the 1st). ' + OWN_ACCOUNT)
        if e.code == 'project':
            return False, ('The shared MonitorEO account has used up its hours this '
                           'month. ' + OWN_ACCOUNT)
        return False, f'Could not connect to the shared MonitorEO account ({e}). ' + OWN_ACCOUNT
    except Exception as e:                               # noqa: BLE001
        _ready = False
        return False, (f'Could not connect to the shared MonitorEO account '
                       f'({type(e).__name__}: {e}). ' + OWN_ACCOUNT)
    _shared, _ready = True, True
    return True, f'Earth Engine with the shared MonitorEO account (project {proj})'


def ready() -> bool:
    return _ready


def shared() -> bool:
    return _shared
