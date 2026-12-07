from source import github_profile as gh


def test_public_metadata_cache(monkeypatch):
    calls = []
    def get(path):
        calls.append(path)
        return {'public_repos': 8, 'avatar_url': 'https://avatars.githubusercontent.com/u/1'} if path.startswith('users/') else {'stargazers_count': 0, 'forks_count': 0, 'language': 'Python'}
    monkeypatch.setattr(gh, '_cache', None)
    monkeypatch.setattr(gh, '_expiry', 0)
    monkeypatch.setattr(gh, '_get', get)
    a = gh.snapshot()
    assert a['status'] == 'current' and a['repository']['stargazers_count'] == 0
    assert gh.snapshot() == a and len(calls) == 2


def test_unavailable_metadata(monkeypatch):
    def fail(path):
        raise OSError('offline')
    monkeypatch.setattr(gh, '_cache', None)
    monkeypatch.setattr(gh, '_expiry', 0)
    monkeypatch.setattr(gh, '_get', fail)
    a = gh.snapshot()
    assert a['status'] == 'unavailable' and a['repository'] is None
    assert a['repository_url'].endswith('/Kelmarsh_Digital_Twin')
    assert gh._avatar('https://example.com/avatar') is None


def test_assistant_public_links_and_evidence(monkeypatch, tmp_path):
    from source import project_assistant as assistant
    assert gh.PROFILE_URL in assistant.creator_answer('GitHub link')
    assert gh.REPO_URL in assistant.SYSTEM
    monkeypatch.setattr(gh, 'snapshot', lambda: {'status':'unavailable', 'repository':None})
    evidence, sources = assistant.context(tmp_path, tmp_path/'release', 'GitHub repository stars', 1, None, [], [])
    assert 'GitHub public API metadata' in sources
    assert '"status": "unavailable"' in evidence
