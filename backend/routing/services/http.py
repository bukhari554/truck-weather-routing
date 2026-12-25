import requests
from django.conf import settings

_session = requests.Session()
_session.headers["User-Agent"] = settings.HTTP_USER_AGENT


class UpstreamError(Exception):
    """An external API failed or returned something unusable."""


def get_json(url, params=None, timeout=20):
    try:
        resp = _session.get(url, params=params, timeout=timeout)
        resp.raise_for_status()
        return resp.json()
    except (requests.RequestException, ValueError) as exc:
        raise UpstreamError(f"{url.split('?')[0]}: {exc}") from exc
