"""The courtroom app's installer, served by the API (D-421).

The 3D courtroom (unity/, package pk.nizam.nomosphere) is its own Android app. The Nizam app opens it when it is
installed, and otherwise downloads it from here and hands it to Android's own installer, which asks the reader to
confirm. The phone checks the file's sha256 against this route's before it installs anything (docs/11: what is
installed must be what was built).

``NIZAM_COURTROOM_APK`` names the built file. The build (unity/Assets/Editor/BuildNomosphereAndroid.cs) writes
``<apk>.json`` beside it with the version it set. With no file configured, the route says so: the app then tells the
reader the courtroom cannot be installed yet, which is an outcome, not an error.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

APK_TYPE = 'application/vnd.android.package-archive'
PACKAGE = 'pk.nizam.nomosphere'

_digest: dict[tuple[str, int, int], str] = {}


def _apk() -> Path | None:
    name = os.environ.get('NIZAM_COURTROOM_APK', '').strip()
    if not name:
        return None
    path = Path(name)
    return path if path.is_file() else None


def sha256_of(path: Path) -> str:
    """The file's sha256, computed once per (path, size, mtime): a rebuilt file is hashed again."""
    st = path.stat()
    key = (str(path), st.st_size, st.st_mtime_ns)
    if key not in _digest:
        h = hashlib.sha256()
        with path.open('rb') as f:
            for block in iter(lambda: f.read(1 << 20), b''):
                h.update(block)
        _digest.clear()
        _digest[key] = h.hexdigest()
    return _digest[key]


def describe(path: Path | None) -> dict:
    if path is None:
        return {'package': PACKAGE, 'available': False}
    meta: dict = {}
    sidecar = path.with_name(path.name + '.json')
    if sidecar.is_file():
        try:
            meta = json.loads(sidecar.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            meta = {}
    return {
        'package': PACKAGE,
        'available': True,
        'version': meta.get('version'),
        'version_code': meta.get('version_code'),
        'size': path.stat().st_size,
        'sha256': sha256_of(path),
        'download': '/v1/apps/nomosphere.apk',
    }


def register(app: FastAPI) -> None:
    @app.get('/v1/apps/nomosphere')
    def nomosphere():
        return describe(_apk())

    @app.get('/v1/apps/nomosphere.apk')
    def nomosphere_apk():
        path = _apk()
        if path is None:
            raise HTTPException(404, 'The courtroom app is not available from this server yet.')
        return FileResponse(path, media_type=APK_TYPE, filename='nomosphere.apk',
                            headers={'X-Content-SHA256': sha256_of(path)})
