"""Character Asset Library v1. No Blender or third-party dependencies."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import urllib.request

CATALOG = Path(__file__).with_name("catalog.json")
MAX_BYTES = 64 * 1024 * 1024

def catalog():
    return json.loads(CATALOG.read_text(encoding="utf-8"))

def lookup(asset_id):
    return next(a for a in catalog()["artifacts"] if a["id"] == asset_id)

def verify(data, asset):
    if len(data) > MAX_BYTES:
        raise ValueError("asset exceeds acquisition budget")
    digest = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
    if digest != asset["git_blob_sha1"]:
        raise ValueError("upstream Git blob mismatch; do not import")
    return hashlib.sha256(data).hexdigest()

def inspect_glb(data):
    if len(data) < 20:
        raise ValueError("truncated GLB")
    magic, version, length, size, kind = struct.unpack_from("<4sIIII", data)
    if magic != b"glTF" or version != 2 or length != len(data) or kind != 0x4E4F534A or size % 4 or 20 + size > length:
        raise ValueError("invalid GLB header or JSON chunk")
    doc = json.loads(data[20:20+size])
    nodes = doc.get("nodes", [])
    accessors = doc.get("accessors", [])
    primitives = [p for m in doc.get("meshes", []) for p in m.get("primitives", [])]
    return {
        "mesh_count": len(doc.get("meshes", [])),
        "primitive_count": len(primitives),
        "position_accessor_counts": [accessors[p["attributes"]["POSITION"]]["count"] for p in primitives if "POSITION" in p.get("attributes", {})],
        "primitive_attributes": [sorted(p.get("attributes", {})) for p in primitives],
        "skins": [[{"node": j, "name": nodes[j].get("name")} for j in skin.get("joints", [])] for skin in doc.get("skins", [])],
        "animations": [a.get("name") for a in doc.get("animations", [])],
        "material_count": len(doc.get("materials", [])),
        "external_uris": [x["uri"] for x in doc.get("buffers", []) + doc.get("images", []) if "uri" in x and not x["uri"].startswith("data:")],
        "extensions_required": doc.get("extensionsRequired", []),
        "limitations": "JSON inventory only; no full glTF validation, skin-weight or motion testing."
    }

def acquire(asset, cache):
    if asset["rights"] != "evaluation_only" or asset["license"] != "CC0-1.0":
        raise ValueError("artifact not cleared for evaluation acquisition")
    with urllib.request.urlopen(asset["url"], timeout=60) as response:
        data = response.read(MAX_BYTES + 1)
    digest = verify(data, asset)
    report = inspect_glb(data)
    if report["external_uris"]:
        raise ValueError("dependent assets need a separate provenance record")
    folder = cache / asset["id"] / digest
    folder.mkdir(parents=True, exist_ok=True)
    file = folder / asset["filename"]
    file.write_bytes(data)
    result = {"asset_id": asset["id"], "revision": asset["revision"], "source": asset["url"], "sha256": digest, "bytes": len(data), "rights": asset["rights"], "production_approved": False, "inventory": report, "local_path": str(file)}
    (folder / "receipt.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    search = sub.add_parser("search")
    search.add_argument("term")
    fetch = sub.add_parser("acquire")
    fetch.add_argument("asset_id")
    fetch.add_argument("--cache", type=Path, required=True)
    local = sub.add_parser("inspect")
    local.add_argument("asset_id")
    local.add_argument("file", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "list":
            result = catalog()
        elif args.command == "search":
            term = args.term.casefold()
            result = [s for s in catalog()["sources"] if term in json.dumps(s, ensure_ascii=False).casefold()]
        elif args.command == "acquire":
            result = acquire(lookup(args.asset_id), args.cache)
        else:
            asset = lookup(args.asset_id)
            if args.file.stat().st_size > MAX_BYTES:
                raise ValueError("asset exceeds acquisition budget")
            data = args.file.read_bytes()
            result = {"sha256": verify(data, asset), "inventory": inspect_glb(data), "production_approved": False}
    except (OSError, ValueError, KeyError, IndexError, StopIteration) as exc:
        parser.exit(1, "Library operation failed: " + str(exc) + "\n")
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
