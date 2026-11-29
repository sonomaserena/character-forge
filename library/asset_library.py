"""Character Asset Library v2. Standard library only; no Blender, credits or GPU.

Catalog schema 2 pins every file of every artifact: a Git blob SHA-1 for files
fetched from a pinned Git revision, or a SHA-256 for files fetched by URL or
extracted from a pinned archive. Acquisition verifies every byte before
anything is written, stores blobs content-addressed in a private cache and
writes one receipt per artifact. Receipts and component records never enter a
client tree, and binaries are never committed.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import struct
import sys
import tempfile
import urllib.request
import zipfile

CATALOG = Path(__file__).with_name("catalog.json")
COMPONENTS = Path(__file__).with_name("components.json")
MAX_BYTES = 64 * 1024 * 1024
MAX_ARCHIVE = 512 * 1024 * 1024
CLEARED = {"CC0-1.0"}


def catalog():
    return json.loads(CATALOG.read_text(encoding="utf-8"))


def lookup(asset_id, cat=None):
    return next(a for a in (cat or catalog())["artifacts"] if a["id"] == asset_id)


def files_of(asset):
    """Schema 2 'files' list; schema 1 single-file artifacts are still accepted."""
    if "files" in asset:
        return asset["files"]
    return [{"path": asset["filename"], "url": asset["url"], "git_blob_sha1": asset["git_blob_sha1"]}]


def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def verify(data, pin):
    """Verify bytes against a file pin; return SHA-256. Accepts a schema-1 artifact as a pin."""
    if len(data) > MAX_BYTES:
        raise ValueError("asset exceeds acquisition budget")
    if "git_blob_sha1" in pin:
        if git_blob(data) != pin["git_blob_sha1"]:
            raise ValueError("upstream Git blob mismatch; do not import")
    elif "sha256" in pin:
        if hashlib.sha256(data).hexdigest() != pin["sha256"]:
            raise ValueError("SHA-256 mismatch; do not import")
    else:
        raise ValueError("file has no pin")
    if "bytes" in pin and len(data) != pin["bytes"]:
        raise ValueError("size mismatch; do not import")
    return hashlib.sha256(data).hexdigest()


def safe_name(path):
    p = PurePosixPath(path)
    if len(p.parts) != 1 or p.name in ("", ".", "..") or "\\" in path or "\0" in path:
        raise ValueError(f"unsafe file name in catalog: {path!r}")
    return p.name


def inspect_glb(data):
    """Schema-1 compatible JSON inventory of a GLB (kept for existing callers)."""
    if len(data) < 20:
        raise ValueError("truncated GLB")
    magic, version, length, size, kind = struct.unpack_from("<4sIIII", data)
    if magic != b"glTF" or version != 2 or length != len(data) or kind != 0x4E4F534A or size % 4 or 20 + size > length:
        raise ValueError("invalid GLB header or JSON chunk")
    return inventory(json.loads(data[20:20 + size]))


def inventory(doc):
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
        "limitations": "JSON inventory only; no full glTF validation, skin-weight or motion testing.",
    }


def declared_dependencies(asset, primary_bytes):
    """URIs the primary glTF needs that are not covered by pinned files or declared missing."""
    name = files_of(asset)[0]["path"]
    if name.endswith(".glb"):
        uris = inspect_glb(primary_bytes)["external_uris"]
    elif name.endswith(".gltf"):
        uris = inventory(json.loads(primary_bytes))["external_uris"]
    else:
        return []
    from urllib.parse import unquote
    covered = {f["path"] for f in files_of(asset)} | set(asset.get("missing_upstream_dependencies", []))
    return [u for u in uris if unquote(u) not in covered]


def check_rights(asset):
    if asset.get("rights") != "evaluation_only" or asset.get("license") not in CLEARED:
        raise ValueError("artifact not cleared for evaluation acquisition")


def read_url(url):
    with urllib.request.urlopen(url, timeout=120) as response:
        data = response.read(MAX_BYTES + 1)
    return data


def archive_record(cat, archive_id):
    return next(a for a in cat["archives"] if a["id"] == archive_id)


def open_archive(record, path):
    path = Path(path)
    if path.stat().st_size != record["bytes"] or path.stat().st_size > MAX_ARCHIVE:
        raise ValueError("archive size does not match its pin")
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    if h.hexdigest() != record["sha256"]:
        raise ValueError("archive SHA-256 mismatch; do not import")
    return zipfile.ZipFile(path)


def read_member(zf, member):
    info = zf.getinfo(member)  # exact catalog name only; never iterate arbitrary members
    if info.file_size > MAX_BYTES or info.is_dir():
        raise ValueError(f"archive member exceeds budget or is a directory: {member}")
    with zf.open(info) as f:
        data = f.read(MAX_BYTES + 1)
    return data


def store(cache, data, digest):
    obj = cache / "objects" / digest[:2] / digest
    if not obj.exists():
        obj.parent.mkdir(parents=True, exist_ok=True)
        tmp = obj.with_suffix(".part")
        tmp.write_bytes(data)
        os.replace(tmp, obj)
    return obj


def place(obj, target):
    try:
        os.link(obj, target)
    except OSError:
        shutil.copyfile(obj, target)


def acquire(asset, cache, archive=None, cat=None):
    """Fetch or extract every pinned file, verify all of them, then write. Returns the receipt."""
    check_rights(asset)
    cache = Path(cache)
    files = files_of(asset)
    for f in files:
        safe_name(f["path"])
    zf = None
    if asset.get("archive"):
        if archive is None:
            raise ValueError(f"artifact comes from archive {asset['archive']}; pass the pinned archive file")
        record = archive_record(cat or catalog(), asset["archive"])
        zf = open_archive(record, archive)
    verified = []
    for f in files:
        if "member" in f:
            if zf is None:
                raise ValueError("archive member without archive")
            data = read_member(zf, f["member"])
        else:
            data = read_url(f["url"])
        verified.append((f, data, verify(data, f)))
    pending = declared_dependencies(asset, verified[0][1])
    if pending:
        raise ValueError("dependent assets need a separate provenance record: " + ", ".join(pending))
    primary = verified[0][2]
    folder = cache / asset["id"] / primary
    folder.mkdir(parents=True, exist_ok=True)
    for f, data, digest in verified:
        target = folder / safe_name(f["path"])
        if target.exists():
            target.unlink()
        place(store(cache, data, digest), target)
    result = {
        "asset_id": asset["id"], "source_id": asset.get("source_id"), "revision": asset["revision"],
        "archive": asset.get("archive"),
        "source": files[0].get("url") or files[0].get("member"),
        "sha256": primary, "bytes": len(verified[0][1]),
        "files": [{"path": f["path"], "sha256": d, "bytes": len(b), "origin": f.get("url") or f.get("member")} for f, b, d in verified],
        "missing_upstream_dependencies": asset.get("missing_upstream_dependencies", []),
        "rights": asset["rights"], "license": asset.get("license"), "production_approved": False,
        "inventory": inspect_glb(verified[0][1]) if files[0]["path"].endswith(".glb") else (inventory(json.loads(verified[0][1])) if files[0]["path"].endswith(".gltf") else None),
        "local_path": str(folder / safe_name(files[0]["path"])),
    }
    (folder / "receipt.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def acquire_all(cache, archives_dir=None, only=None, offline=False):
    cat = catalog()
    results = []
    for asset in cat["artifacts"]:
        if only and asset["id"] not in only:
            continue
        archive = None
        if asset.get("archive"):
            record = archive_record(cat, asset["archive"])
            archive = Path(archives_dir) / record["filename"] if archives_dir else None
            if archive is None or not archive.exists():
                results.append({"asset_id": asset["id"], "status": "blocked", "reason": f"pinned archive {record['filename']} not supplied"})
                continue
        elif offline:
            results.append({"asset_id": asset["id"], "status": "skipped", "reason": "network fetch disabled"})
            continue
        try:
            r = acquire(asset, cache, archive, cat)
            results.append({"asset_id": asset["id"], "status": "acquired", "sha256": r["sha256"], "files": len(r["files"])})
        except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
            results.append({"asset_id": asset["id"], "status": "refused", "reason": str(exc)})
    return results


def receipts(cache):
    out = {}
    for r in sorted(Path(cache).glob("*/*/receipt.json")):
        rec = json.loads(r.read_text(encoding="utf-8"))
        out[rec["asset_id"]] = (rec, r.parent)
    return out


def analyze(cache, output=None):
    """Deep-inspect every receipted artifact and write portable component records."""
    import gltf_inspect as gi
    cat = catalog()
    by_id = {a["id"]: a for a in cat["artifacts"]}
    rec = receipts(cache)
    components, reports = [], {}
    for aid, (receipt, folder) in sorted(rec.items()):
        asset = by_id.get(aid)
        if asset is None:
            continue
        primary = folder / files_of(asset)[0]["path"]
        entry = {"id": aid, "source_id": asset["source_id"], "component": asset["component"], "revision": asset["revision"],
                 "sha256": receipt["sha256"], "files": [{k: f[k] for k in ("path", "sha256", "bytes")} for f in receipt["files"]],
                 "license": asset["license"], "rights": asset["rights"], "production_approved": False,
                 "missing_upstream_dependencies": asset.get("missing_upstream_dependencies", [])}
        if primary.suffix in (".glb", ".gltf"):
            r = gi.inspect_file(primary)
            reports[aid] = r
            entry["measured"] = summarize(r)
            if asset["component"]["type"] != "body":
                entry["measured"].pop("proportions", None)  # head/height ratios only mean something for whole bodies
        else:
            entry["measured"] = {"kind": "image", "bytes": receipt["bytes"]}
        components.append(entry)
    families = skeleton_families(reports, {a: by_id[a]["component"]["type"] for a in reports})
    for c in components:
        c["skeleton_family"] = families.get(c["id"])
    doc = {"schema_version": 1, "generated_from": "library/catalog.json receipts", "catalog_reviewed_at": cat.get("reviewed_at"),
           "note": "Measured records for exact bytes. Not production approval. No local paths. Regenerate with `asset_library.py analyze`.",
           "skeleton_families": family_table(families, reports), "components": components}
    if output:
        Path(output).write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return doc, reports


def summarize(r):
    s = r["skins"][0] if r.get("skins") else None
    prims = r["primitives"]
    out = {
        "counts": r["counts"], "totals": r["totals"],
        "skinned_rest_bounds": r.get("skinned_rest_bounds"), "rest_bounds": r.get("rest_bounds"),
        "up_axis_guess": r.get("up_axis_guess"), "proportions": r.get("proportions"),
        "primitives": [{k: p.get(k) for k in ("mesh", "primitive", "node", "attributes", "skin", "rigid_parent", "morph_targets")} |
                       {"topology": {k: p["topology"][k] for k in ("vertices", "triangles", "welded_vertices", "welded_components", "boundary_edges", "nonmanifold_edges", "closed")} if "topology" in p else None,
                        "max_influences": p.get("skin_weights", {}).get("max_influences"),
                        "zero_weight_vertices": p.get("skin_weights", {}).get("zero_weight_vertices"),
                        "weight_sum_errors": p.get("skin_weights", {}).get("weight_sum_off_by_1e-3"),
                        "dominant_joints_top": dict(list(p.get("skin_weights", {}).get("dominant_joint_vertices", {}).items())[:6])}
                       for p in prims],
        "materials": r["materials"], "images": r["images"],
        "animations": [{k: a[k] for k in ("name", "duration", "channels", "paths", "interpolation")} | {"moving_translation_joints": len(a["moving_translation_below_hips"])} for a in r["animations"]],
    }
    if s:
        out["skeleton"] = {k: s[k] for k in ("joint_count", "joints", "roles", "missing_core_roles", "bind_matches_rest", "bind_rest_spread", "joints_with_rest_rotation", "workshop_role_coverage")}
    return out


def skeleton_families(reports, types=None):
    import gltf_inspect as gi
    types = types or {}
    reps, fam = [], {}
    for aid in sorted(reports, key=lambda a: (types.get(a) != "body", types.get(a) != "skeleton", a)):
        r = reports[aid]
        if not r.get("skins"):
            continue
        for name, rep in reps:
            v = gi.compare_skeletons(reports[rep], r)["verdict"]
            if v in ("identical-skeleton", "same-hierarchy-different-rest"):
                fam[aid] = {"family": name, "relation_to_reference": v}
                break
        else:
            name = f"family-{len(reps) + 1}:{reports[aid]['skins'][0]['joint_count']}j:{aid}"
            reps.append((name, aid))
            fam[aid] = {"family": name, "relation_to_reference": "reference"}
    return fam


def family_table(families, reports):
    table = {}
    for aid, f in families.items():
        t = table.setdefault(f["family"], {"members": [], "joint_count": reports[aid]["skins"][0]["joint_count"]})
        t["members"].append(aid)
    return table


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    search = sub.add_parser("search")
    search.add_argument("term")
    fetch = sub.add_parser("acquire")
    fetch.add_argument("asset_id")
    fetch.add_argument("--cache", type=Path, required=True)
    fetch.add_argument("--archive", type=Path, help="local copy of the pinned archive, for archive-member artifacts")
    every = sub.add_parser("acquire-all")
    every.add_argument("--cache", type=Path, required=True)
    every.add_argument("--archives", type=Path, help="directory holding pinned archives by catalog filename")
    every.add_argument("--only", nargs="*")
    every.add_argument("--offline", action="store_true", help="only extract from supplied archives")
    local = sub.add_parser("inspect")
    local.add_argument("asset_id")
    local.add_argument("file", type=Path)
    local.add_argument("--deep", action="store_true", help="full geometry, skin, topology and animation report")
    an = sub.add_parser("analyze")
    an.add_argument("--cache", type=Path, required=True)
    an.add_argument("--output", type=Path, default=COMPONENTS)
    cmp_ = sub.add_parser("compare")
    cmp_.add_argument("a")
    cmp_.add_argument("b")
    cmp_.add_argument("--cache", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "list":
            result = catalog()
        elif args.command == "search":
            term = args.term.casefold()
            cat = catalog()
            result = [s for s in cat["sources"] + cat["artifacts"] if term in json.dumps(s, ensure_ascii=False).casefold()]
        elif args.command == "acquire":
            result = acquire(lookup(args.asset_id), args.cache, args.archive)
        elif args.command == "acquire-all":
            result = acquire_all(args.cache, args.archives, args.only, args.offline)
        elif args.command == "analyze":
            doc, _ = analyze(args.cache, args.output)
            result = {"components": len(doc["components"]), "skeleton_families": {k: len(v["members"]) for k, v in doc["skeleton_families"].items()}, "output": str(args.output)}
        elif args.command == "compare":
            import gltf_inspect as gi
            rec = receipts(args.cache)
            ra, rb = (gi.inspect_file(rec[x][0]["local_path"], topology=False) for x in (args.a, args.b))
            result = gi.compare_skeletons(ra, rb)
        else:
            asset = lookup(args.asset_id)
            if args.file.stat().st_size > MAX_BYTES:
                raise ValueError("asset exceeds acquisition budget")
            data = args.file.read_bytes()
            result = {"sha256": verify(data, files_of(asset)[0]), "production_approved": False}
            if args.deep:
                import gltf_inspect as gi
                result["report"] = gi.inspect_file(args.file)
            else:
                result["inventory"] = inspect_glb(data) if data[:4] == b"glTF" else inventory(json.loads(data))
    except (OSError, ValueError, KeyError, IndexError, StopIteration, zipfile.BadZipFile) as exc:
        parser.exit(1, "Library operation failed: " + str(exc) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent))
    main()
