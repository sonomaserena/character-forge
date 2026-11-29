"""Invoke an existing Blender executable in isolation; no automatic installation."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--blender', default='blender')
    p.add_argument('--source', type=Path, required=True)
    p.add_argument('--sha256', required=True)
    p.add_argument('--plan', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    try:
        exe = shutil.which(a.blender)
        if not exe:
            raise RuntimeError('Blender executable unavailable; no installation attempted')
        src, out = a.source.resolve(), a.output.resolve()
        raw = src.read_bytes()
        if hashlib.sha256(raw).hexdigest() != a.sha256:
            raise ValueError('source SHA-256 mismatch')
        if src == out or out.exists() or not out.parent.is_dir():
            raise ValueError('output must be a new file in an existing candidate directory')
        plan = json.loads(a.plan.read_text())
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            copied = root / ('input' + src.suffix)
            copied.write_bytes(raw)
            req = root / 'plan.json'
            req.write_text(json.dumps(plan, sort_keys=True))
            candidate = root / ('candidate' + out.suffix)
            report = root / 'report.json'
            command = [exe, '--background', '--factory-startup', '--disable-autoexec', '--python-exit-code', '1', '--python', str(Path(__file__).with_name('blender_job.py').resolve()), '--', str(copied), str(candidate), str(req), str(report)]
            subprocess.run(command, cwd=d, capture_output=True, check=True, timeout=600)
            detail = json.loads(report.read_text())
            if plan['operation'] == 'inventory':
                print(json.dumps({'status': 'inspected', 'source_sha256': a.sha256, 'detail': detail}))
                return 0
            data = candidate.read_bytes()
            with out.open('xb') as f:
                f.write(data)
            print(json.dumps({'status': 'candidate-unvalidated', 'source_sha256': a.sha256, 'candidate_sha256': hashlib.sha256(data).hexdigest(), 'detail': detail, 'required_next': 'full client validation; separate owner approval'}))
            return 0
    except (OSError, ValueError, RuntimeError, KeyError, subprocess.SubprocessError) as e:
        message = str(e)
        if isinstance(e, subprocess.CalledProcessError):
            message = (e.stderr or e.stdout or b'').decode(errors='replace')[-2000:]
        print(json.dumps({'status': 'unavailable-or-refused', 'reason': message}))
        return 4


if __name__ == '__main__':
    raise SystemExit(main())
