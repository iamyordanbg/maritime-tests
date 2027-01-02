"""The program itself, given to linked computers (services/desktop_engine.py)."""
import base64
import hashlib
import json

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from app.services import desktop as svc
from tests.unit.test_desktop_api import world  # noqa: F401  (fixture)


def test_only_a_linked_computer_gets_it(client, world):
    for path in ('/api/desktop/engine', '/api/desktop/engine/files'):
        assert client.get(path).status_code == 401


def test_signed_list_matches_the_files(client, world):
    _device, auth = world['link']()
    signed = client.get('/api/desktop/engine', headers=auth).get_json()
    Ed25519PublicKey.from_public_bytes(base64.b64decode(svc.public_key_b64())).verify(base64.b64decode(signed['signature']), signed['payload'].encode())
    listed = json.loads(signed['payload'])
    files = client.get('/api/desktop/engine/files', headers=auth).get_json()['files']
    assert {f['path']: f['sha256'] for f in listed['files']} == {p: hashlib.sha256(base64.b64decode(b)).hexdigest() for p, b in files.items()}
    assert 'main.js' in files and 'src/version.json' in files
    assert not {'boot.js', 'engine.js', 'app.config.json', 'package.json'} & set(files)
    assert not any(p.startswith(('test/', 'node_modules/', 'dist/')) for p in files)
