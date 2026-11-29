import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from asset_library import acquire
from test_asset_library import glb

class AcquisitionTests(unittest.TestCase):
    def fixture(self, doc):
        data = glb(doc)
        pin = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()
        return data, dict(id='synthetic-donor', filename='fixture.glb', revision='fixture', url='https://example.invalid/fixture.glb', git_blob_sha1=pin, rights='evaluation_only', license='CC0-1.0')

    def test_acquire_and_receipt(self):
        data, asset = self.fixture({'asset':{'version':'2.0'}, 'nodes':[{'name':'Hip'}], 'skins':[{'joints':[0]}]})
        with tempfile.TemporaryDirectory() as temp, patch('asset_library.urllib.request.urlopen', return_value=io.BytesIO(data)):
            report = acquire(asset, Path(temp))
            file = Path(report['local_path'])
            self.assertEqual(file.read_bytes(), data)
            self.assertEqual(report['sha256'], hashlib.sha256(data).hexdigest())
            self.assertEqual(json.loads((file.parent/'receipt.json').read_text()), report)
            self.assertFalse(report['production_approved'])

    def test_reject_bad_hash_without_writes(self):
        data, asset = self.fixture({'asset':{'version':'2.0'}})
        with tempfile.TemporaryDirectory() as temp, patch('asset_library.urllib.request.urlopen', return_value=io.BytesIO(data+b'x')):
            with self.assertRaises(ValueError):
                acquire(asset, Path(temp))
            self.assertEqual(list(Path(temp).iterdir()), [])

    def test_reject_external_dependency_without_writes(self):
        data, asset = self.fixture({'asset':{'version':'2.0'},'images':[{'uri':'texture.png'}]})
        with tempfile.TemporaryDirectory() as temp, patch('asset_library.urllib.request.urlopen', return_value=io.BytesIO(data)):
            with self.assertRaises(ValueError):
                acquire(asset, Path(temp))
            self.assertEqual(list(Path(temp).iterdir()), [])

    def test_research_rights_refuse_before_network(self):
        _, asset = self.fixture({'asset':{'version':'2.0'}})
        asset['rights'] = 'reference_only'
        with tempfile.TemporaryDirectory() as temp, patch('asset_library.urllib.request.urlopen') as request:
            with self.assertRaises(ValueError):
                acquire(asset, Path(temp))
            request.assert_not_called()
