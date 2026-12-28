"""
app/services/desktop_engine.py
==============================
The Windows program itself (desktop/main.js, preload.js, src, renderer), given to linked computers so that a refresh renews
it without a new installer. The list is signed with the licence key; the program checks it (desktop/engine.js).
Not included: boot.js, engine.js, app.config.json and the libraries - they change only with a new installer.
"""
import base64
import hashlib
import json
import os

from app.services.desktop import sign_text

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'desktop'))


def _paths():
    found = ['main.js', 'preload.js']
    for top in ('src', 'renderer'):
        for folder, _dirs, names in os.walk(os.path.join(ROOT, top)):
            found += [os.path.relpath(os.path.join(folder, n), ROOT).replace(os.sep, '/') for n in names]
    return sorted(found)


def _files():
    out = {}
    for rel in _paths():
        with open(os.path.join(ROOT, rel), 'rb') as f:
            out[rel] = f.read()
    return out


def signed_list():
    files = _files()
    return sign_text(json.dumps({
        'version': json.loads(files['src/version.json'])['version'],
        'files': [{'path': p, 'sha256': hashlib.sha256(b).hexdigest()} for p, b in files.items()],
    }, sort_keys=True, separators=(',', ':')))


def contents():
    return {p: base64.b64encode(b).decode() for p, b in _files().items()}
