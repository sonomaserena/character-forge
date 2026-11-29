import hashlib
import json
import struct
import unittest
from asset_library import catalog, lookup, verify, inspect_glb

def glb(doc):
    payload = json.dumps(doc).encode()
    payload += b" " * (-len(payload) % 4)
    return struct.pack("<4sIIII", b"glTF", 2, 20 + len(payload), len(payload), 0x4E4F534A) + payload

class AssetLibraryTests(unittest.TestCase):
    def test_catalog_never_approves_sources(self):
        data = catalog()
        self.assertIn(data["schema_version"], (1, 2))
        ids = [s["id"] for s in data["sources"]]
        self.assertEqual(len(set(ids)), len(ids))
        for s in data["sources"]:
            self.assertFalse(s["production_approved"])
        for a in data["artifacts"]:
            self.assertIn(a["source_id"], ids)
            self.assertFalse(a["production_approved"])
    def test_pin(self):
        self.assertEqual(lookup("kaykit-knight")["rights"], "evaluation_only")
    def test_hash(self):
        data = b"test"
        asset = {"git_blob_sha1": hashlib.sha1(b"blob 4\0test").hexdigest()}
        self.assertEqual(verify(data, asset), hashlib.sha256(data).hexdigest())
        with self.assertRaises(ValueError):
            verify(b"wrong", asset)
    def test_inventory(self):
        data = glb({"nodes":[{"name":"Hip"}],"skins":[{"joints":[0]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0}}]}],"accessors":[{"count":3}],"animations":[{"name":"Walk"}]})
        report = inspect_glb(data)
        self.assertEqual(report["skins"][0][0]["name"], "Hip")
        self.assertEqual(report["position_accessor_counts"], [3])
        self.assertEqual(report["animations"], ["Walk"])
    def test_malformed(self):
        with self.assertRaises(ValueError):
            inspect_glb(b"no")
    def test_external_dependencies(self):
        self.assertEqual(inspect_glb(glb({"images":[{"uri":"texture.png"}]}))["external_uris"], ["texture.png"])

if __name__ == "__main__":
    unittest.main()
