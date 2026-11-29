"""Snapshot and authenticate each input before invoking the Workshop."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

from . import astral

ROOT = Path(__file__).resolve().parents[1]
CODES = {"pass": 0, "fail": 2, "incomplete": 3, "refused": 4}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(client, *args):
    return subprocess.run(["git", "--no-replace-objects", "-C", client, *args],
                          capture_output=True, check=True).stdout.decode().strip()


def snapshot(client, case, scratch, report):
    if git(client, "rev-parse", "HEAD") != case["revision"]:
        raise ValueError("client revision differs from case pin")
    for path in astral.paths(case):
        source = client / path
        if source.resolve() != source:
            raise ValueError(f"unexpected symlink: {path}")
        if not source.exists():
            report["missing"].append(str(path))
            continue
        data = source.read_bytes()
        entry = git(client, "ls-tree", "HEAD", "--", str(path)).split()
        blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        actual = digest(data)
        report["inputs"][str(path)] = actual
        expected = case.get("part_sha256", {}).get(path.name)
        if str(path) == case["path"]:
            expected = case["model_sha256"]
        if len(entry) != 4 or entry[0] not in ("100644", "100755") or entry[2] != blob or (expected and expected != actual):
            raise ValueError(f"input differs from pin: {path}")
        target = scratch / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)


def main():
    cases = {c["case_id"]: c for c in json.loads((ROOT / "docs/foundation/cases.json").read_bytes())["cases"]}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["inspect", "evaluate"])
    parser.add_argument("--case", choices=cases, required=True)
    parser.add_argument("--client", required=True, type=Path)
    parser.add_argument("--cache", type=Path, help="private report directory outside the client checkout")
    args = parser.parse_args()
    case = cases[args.case]
    client = args.client.resolve()
    report = {"schema_version": 1, "adapter": "astral-bloom", "case": args.case,
              "operation": args.operation, "revision": case["revision"], "suite": case["suite"],
              "expected_model": case["model_sha256"], "expected_parts": case.get("part_sha256", {}),
              "unmeasured": ["visual review", "runtime and device", "release readiness"],
              "baseline": case["baseline"], "case_sha256": digest(canonical(case)),
              "runner": {p.name: digest(p.read_bytes()) for p in (Path(__file__), Path(astral.__file__))},
              "python": [platform.python_implementation(), platform.python_version(), platform.machine(), sys.platform],
              "inputs": {}, "missing": [], "production_approval": "client review required"}
    status = "incomplete"
    try:
        cache = args.cache.resolve() if args.cache else None
        if cache and (cache.is_relative_to(client) or client.is_relative_to(cache)):
            raise ValueError("choose a separate report directory outside the client checkout")
        with tempfile.TemporaryDirectory() as tmp:
            scratch = Path(tmp)
            snapshot(client, case, scratch, report)
            key = digest(canonical(report))
            report["input_key"] = key
            dest = cache / (key + ".json") if cache else None
            if dest and dest.is_file():
                saved = json.loads(dest.read_bytes())
                evidence = saved.pop("report_id")
                if (any(saved.get(k) != v for k, v in report.items()) or
                        evidence != digest(canonical(saved)) or saved.get("status") not in ("pass", "fail")):
                    raise ValueError("cached report integrity mismatch")
                print(canonical(dict(saved, report_id=evidence)).decode())
                return CODES[saved["status"]]
            if not any(path.endswith(".py") for path in report["missing"]):
                run = subprocess.run([sys.executable, "-IB", astral.__file__, args.operation], cwd=tmp,
                                     input=canonical(case), capture_output=True, timeout=600, check=True)
                report["measurements"], status = json.loads(run.stdout)
            if report["missing"] and status != "fail":
                status = "incomplete"
        report["status"] = status
        if dest and status in ("pass", "fail") and not report["missing"]:
            cache.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=cache, delete=False) as f:
                f.write(canonical(dict(report, report_id=digest(canonical(report)))))
            os.replace(f.name, dest)
    except (ValueError, PermissionError) as exc:
        status = "refused"
        report["reason"] = str(exc)
    except (OSError, subprocess.SubprocessError, KeyError) as exc:
        status = "incomplete"
        report["reason"] = f"{type(exc).__name__} while reading inputs or running Workshop"
        if isinstance(exc, subprocess.CalledProcessError):
            report["diagnostic"] = exc.stderr.decode(errors="replace").splitlines()[-1:]
    report["status"] = status
    report["report_id"] = digest(canonical(report))
    print(canonical(report).decode())
    return CODES[status]
