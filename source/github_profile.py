"""Read only public GitHub metadata, with a shared cache and bounded requests."""
import json
import threading
import time
from datetime import datetime, timezone
from urllib.request import Request, urlopen
from urllib.parse import urlparse

USER = 'RichWOkello'
REPO = 'Kelmarsh_Digital_Twin'
PROFILE_URL = f'https://github.com/{USER}'
REPO_URL = f'{PROFILE_URL}/{REPO}'
TTL = 900
_lock = threading.Lock()
_cache = None
_expiry = 0


def _get(path):
    req = Request('https://api.github.com/' + path, headers={
        'Accept': 'application/vnd.github+json', 'User-Agent': 'Kelmarsh-Digital-Twin'})
    with urlopen(req, timeout=5) as response:
        return json.loads(response.read(500_000))


def _avatar(value):
    if not isinstance(value, str):
        return None
    url = urlparse(value)
    return value if url.scheme == 'https' and url.netloc == 'avatars.githubusercontent.com' else None


def snapshot():
    """Never substitute invented counts for unavailable GitHub data."""
    global _cache, _expiry
    with _lock:
        if _cache is not None and time.monotonic() < _expiry:
            return dict(_cache)
        result = {'username': USER, 'profile_url': PROFILE_URL, 'repository_url': REPO_URL,
                  'profile': None, 'repository': None, 'fetched_at': datetime.now(timezone.utc).isoformat()}
        try:
            u = _get(f'users/{USER}')
            result['profile'] = {'avatar_url': _avatar(u.get('avatar_url')),
                'public_repos': u.get('public_repos'), 'bio': u.get('bio')}
        except (OSError, ValueError, TypeError, AttributeError):
            pass
        try:
            r = _get(f'repos/{USER}/{REPO}')
            result['repository'] = {key: r.get(key) for key in ('stargazers_count', 'forks_count', 'language', 'pushed_at', 'default_branch')}
        except (OSError, ValueError, TypeError, AttributeError):
            pass
        result['status'] = 'current' if result['profile'] is not None and result['repository'] is not None else 'partial' if result['profile'] is not None or result['repository'] is not None else 'unavailable'
        _cache, _expiry = result, time.monotonic() + TTL
        return dict(result)


def relevant(question):
    return any(word in question.casefold() for word in ('github', 'repository', 'repositories', 'source code link', 'richwokello', 'forks', 'stars', 'latest commit'))
