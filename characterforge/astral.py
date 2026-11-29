"""Astral Bloom's registered inputs and pinned, read-only Workshop operations."""
import json
from pathlib import Path
import sys


def paths(case):
    stage = Path(case["path"]).parent
    files = [Path("workshop") / name for name in
             ("registry.json", "articulation.py", "geometry.py", "fixes/glbedit.py", "procedural_wings.py")]
    if case["suite"] == "button":
        files += [stage / "spec.json", stage / "wings.glb"]
    else:
        files += [Path("workshop/fixes/humanoid_check.py"), stage / "check-final.txt"]
    return files + [stage / "manifest.json", stage / "model.glb"]


def recount(rows):
    return {
        "ok": rows["ok"],
        "motions": len(rows["motions"]),
        "failed_motions": {k: v[:2] for k, v in rows["motions"].items() if not v[2]},
        "transitions": len(rows["transitions"]),
        "failed_transitions": [k for k, steps in rows["transitions"].items()
                               if any(not step[2] for step in steps)],
        "steps": sum(map(len, rows["transitions"].values())),
    }


def inventory(document):
    meshes = []
    for mesh in document["meshes"]:
        primitives = []
        for primitive in mesh["primitives"]:
            attributes = primitive["attributes"]
            vertices = document["accessors"][attributes["POSITION"]]["count"]
            count = (document["accessors"][primitive["indices"]]["count"]
                     if "indices" in primitive else vertices)
            primitives.append({"vertices": vertices, "triangles": count // 3,
                               "morph_targets": len(primitive.get("targets", []))})
        meshes.append({"name": mesh.get("name"), "primitives": primitives,
                       "target_names": mesh.get("extras", {}).get("targetNames", [])})
    return meshes


def measure(root, case, operation):
    stage = root / Path(case["path"]).parent
    model = stage / "model.glb"
    button = case["suite"] == "button"
    sys.path.insert(0, str(root / "workshop"))
    import geometry
    import articulation

    result = {}
    manifest = stage / "manifest.json"
    if manifest.exists():
        manifest = json.loads(manifest.read_bytes())
        result["manifest"] = {"status": manifest["status"], "model_sha256": manifest["file"]["sha256"]}
    else:
        manifest = {}
    archive = stage / "check-final.txt"
    if archive.exists():
        rows = json.loads(archive.read_text().splitlines()[-1])
        result["archive"] = {"model_digest_recorded": False, **recount(rows)}
    status = "pass"
    if model.exists():
        registry = root / "workshop/registry.json"
        if not registry.exists():
            return result, "incomplete"
        limits = json.loads(registry.read_bytes())["assets"][stage.name].get("limits", {})
        assembled = []
        for file in [model, *(stage / name for name in case.get("part_sha256", {}))]:
            if not file.exists():
                continue
            document = geometry.Glb(str(file)).json
            if document.get("extensionsRequired") or any(
                    p.get("mode", 4) != 4 for m in document["meshes"] for p in m["primitives"]):
                result["unsupported"] = file.name
                return result, "incomplete"
            meshes = inventory(document)
            result.setdefault("meshes", {})[file.name] = meshes
            assembled.extend(p for m in meshes for p in m["primitives"])
        result["available_geometry"] = {
            "triangles": sum(p["triangles"] for p in assembled),
            "vertices": sum(p["vertices"] for p in assembled),
            "primitive_count": len(assembled),
            "bytes": sum((stage / name).stat().st_size for name in result["meshes"]),
        }
        info = geometry.inspect(str(model), limits)
        info["file"]["path"] = case["path"]
        result["structure"] = info
        if not info["ok"]:
            status = "fail"
    if operation == "evaluate" and model.exists():
        if button:
            if not all((stage / f).exists() for f in ("spec.json", "wings.glb")):
                return result, "incomplete"
            spec = json.loads((stage / "spec.json").read_bytes())
        else:
            from humanoid_check import spec_for
            spec = spec_for(case["suite"])
        checks, detail = articulation.validate(str(model), spec, str(stage))
        result["replay"] = {"checks": checks, "detail": detail}
        if not all(check["pass"] for check in checks):
            status = "fail"
        if button and manifest:
            result["matches_manifest_detail"] = detail == manifest["motions"]
            if not result["matches_manifest_detail"]:
                status = "fail"
        if not button:
            def row(pose):
                return [pose["stretched"], pose["crushed"], pose["pass"]]
            current = {"motions": {k: row(v) for k, v in detail["motions"].items()},
                       "transitions": {k: list(map(row, v)) for k, v in detail["transitions"].items()},
                       "ok": all(c["pass"] for c in checks)}
            result["summary"] = recount(current)
            if archive.exists():
                result["matches_archive_rows"] = current == rows
    return result, status


if __name__ == "__main__":
    case = json.loads(sys.stdin.read())
    print(json.dumps(measure(Path.cwd(), case, sys.argv[1])))
