"""The courtroom app's installer route (D-421): says when there is nothing to install, and serves the built file
with the sha256 the phone checks before it installs."""
import hashlib
import json

from fastapi import FastAPI
from fastapi.testclient import TestClient

from nizam.api import companion


def _client():
    app = FastAPI()
    companion.register(app)
    return TestClient(app)


def test_with_no_file_configured_the_route_says_it_is_not_available(monkeypatch):
    monkeypatch.delenv('NIZAM_COURTROOM_APK', raising=False)
    c = _client()
    assert c.get('/v1/apps/nomosphere').json() == {'package': 'pk.nizam.nomosphere', 'available': False}
    assert c.get('/v1/apps/nomosphere.apk').status_code == 404


def test_a_configured_file_that_does_not_exist_is_not_offered(monkeypatch, tmp_path):
    monkeypatch.setenv('NIZAM_COURTROOM_APK', str(tmp_path / 'missing.apk'))
    assert _client().get('/v1/apps/nomosphere').json()['available'] is False


def test_the_file_is_served_with_its_size_sha256_and_built_version(monkeypatch, tmp_path):
    apk = tmp_path / 'nomosphere.apk'
    data = b'PK\x03\x04 not really an apk' * 1000
    apk.write_bytes(data)
    (tmp_path / 'nomosphere.apk.json').write_text(json.dumps({'version': '0.9.0', 'version_code': 9}))
    monkeypatch.setenv('NIZAM_COURTROOM_APK', str(apk))
    c = _client()
    info = c.get('/v1/apps/nomosphere').json()
    want = hashlib.sha256(data).hexdigest()
    assert info == {'package': 'pk.nizam.nomosphere', 'available': True, 'version': '0.9.0', 'version_code': 9,
                    'size': len(data), 'sha256': want, 'download': '/v1/apps/nomosphere.apk'}
    got = c.get('/v1/apps/nomosphere.apk')
    assert got.status_code == 200
    assert got.content == data
    assert got.headers['content-type'] == companion.APK_TYPE
    assert got.headers['x-content-sha256'] == want


def test_a_rebuilt_file_is_hashed_again(monkeypatch, tmp_path):
    apk = tmp_path / 'nomosphere.apk'
    apk.write_bytes(b'first build')
    monkeypatch.setenv('NIZAM_COURTROOM_APK', str(apk))
    c = _client()
    first = c.get('/v1/apps/nomosphere').json()['sha256']
    apk.write_bytes(b'second build, longer')
    assert c.get('/v1/apps/nomosphere').json()['sha256'] == hashlib.sha256(b'second build, longer').hexdigest() != first
