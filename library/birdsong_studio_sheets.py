"""CF-08: compose Studio comparison sheets and check runtime skinning parity from birdsong_studio.cjs output.

    python library/birdsong_studio_sheets.py --client PINNED_ASTRAL_BLOOM_CHECKOUT

Sheets: reference | C3 (CF-06B) | Birdsong in matched Studio views, poses, face states and phone scale.
Parity: Three.js r149 SkinnedMesh.boneTransform positions versus the Workshop-equivalent numpy skinning.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'library')]
import birdsong_reconstruction as br  # noqa: E402
import master_body_eval as me  # noqa: E402

D = ROOT / 'library/birdsong'
S = D / 'studio'
REF = 'docs/visual-references/characters/CH-02-P-Mrs-Birdsong-Production-Turnaround.png'
CROPS = {'front': (60, 150, 960, 1300), 'profile': (1300, 150, 1800, 1300), 'back': (2060, 150, 2960, 1300)}
BG = (238, 234, 226)


def label(img, text):
    d = ImageDraw.Draw(img); d.rectangle((0, 0, img.width, 18), fill=BG); d.text((5, 3), text, fill='black'); return img


def fit(img, h):
    return img.resize((max(1, int(img.width * h / img.height)), h), Image.LANCZOS)


def row(tiles, h=420):
    tiles = [label(fit(t, h), name) for name, t in tiles]
    out = Image.new('RGB', (sum(t.width for t in tiles) + 8 * (len(tiles) - 1), h), BG); x = 0
    for t in tiles:
        out.paste(t, (x, 0)); x += t.width + 8
    return out


def stack(rows, path):
    W = max(r.width for r in rows); H = sum(r.height for r in rows) + 8 * (len(rows) - 1)
    out = Image.new('RGB', (W, H), BG); y = 0
    for r in rows:
        out.paste(r, (0, y)); y += r.height + 8
    out.save(path)


def crop_studio(name):
    """Trim the Studio viewport to the figure (background is the viewer's flat clear colour)."""
    im = Image.open(S / name).convert('RGB'); a = np.asarray(im).astype(int)
    bg = a[40, 40]; m = (np.abs(a - bg).sum(2) > 24)
    m[:10] = m[-10:] = False; m[:, :10] = m[:, -10:] = False  # ignore the viewport's rounded border
    ys, xs = np.where(m)
    pad = 12
    return im.crop((max(xs.min() - pad, 0), max(ys.min() - pad, 0), min(xs.max() + pad, im.width), min(ys.max() + pad, im.height)))


def sheets(client):
    ref = Image.open(client / REF).convert('RGB')
    rows = []
    for view in ('front', 'profile', 'back'):
        rows.append(row([(f'CH-02-P {view}', ref.crop(CROPS[view])), (f'C3 / CF-06B {view}', crop_studio(f'C3-Rest-{view}.png')),
                         (f'CF-08 Birdsong {view}', crop_studio(f'Birdsong-Rest-{view}.png'))]))
    stack(rows, D / 'studio-comparison-rest.png')
    poses = ['Wave', 'Seated', 'Glasses', 'Tea', 'Walk-step', 'Knitting-suite', 'Knitting-Birdsong-fit', 'Laughing-suite']
    for view in ('front', 'three-quarter', 'profile'):
        stack([row([(f'C3 {p} {view}', crop_studio(f'C3-{p}-{view}.png')) for p in poses], 300),
               row([(f'Birdsong {p} {view}', crop_studio(f'Birdsong-{p}-{view}.png')) for p in poses], 300)], D / f'studio-poses-{view}.png')
    a2 = Image.open(client / 'docs/visual-references/characters/CH-02-A2-Mrs-Birdsong-Personal-Accessories.png').convert('RGB').crop((470, 100, 800, 420))
    face = [('CH-02-A2 glasses', a2)] + [(f'{c} {v}', Image.open(S / f'Birdsong-face-{c}-{v}.png')) for c in ('Neutral', 'Blink', 'Wink', 'Surprise') for v in ('front',)]
    stack([row(face, 330), row([(f'{c} three-quarter', Image.open(S / f'Birdsong-face-{c}-three-quarter.png')) for c in ('Neutral', 'Blink', 'Wink', 'Surprise', 'Happy')], 330)], D / 'studio-face-and-glasses.png')
    phone = [(f'{n} {v} (iPhone 13 viewport)', Image.open(S / f'phone-{n}-{v}.png')) for n in ('C3', 'Birdsong') for v in ('front', 'three-quarter')]
    stack([row(phone, 620)], D / 'studio-phone-scale.png')


def parity():
    rec = json.loads((S / 'studio-validation.json').read_text())
    bird = next(r for r in rec['records'] if r['name'] == 'Birdsong')
    body, face, hair, glasses, garments, hidden = br.build()
    poses = json.loads((ROOT / 'studio/poses.json').read_text())
    sk = me.Skeleton(body.D)
    allP = np.vstack([p.P for p in garments]); allW = np.vstack([p.W for p in garments])
    out = {}
    for pose, rows in bird['parity'].items():
        if pose == 'structure':
            continue
        rest = np.array([r['rest'] for r in rows]); posed = np.array([r['posed'] for r in rows])
        d = np.linalg.norm(allP[None].astype(np.float32) - rest[:, None].astype(np.float32), axis=2)
        idx = d.argmin(1); assert d.min(1).max() < 1e-6, 'unmatched runtime vertex'
        X = me.skin(allP[idx], allW[idx], sk.mats(poses[pose]))
        err = np.linalg.norm(X - posed, axis=1)
        out[pose] = {'vertices': int(len(rows)), 'max_error_m': float(err.max()), 'max_error_body_heights': float(err.max() / 1.7)}
    return {'method': 'Three.js r149 SkinnedMesh.boneTransform (Studio, Chromium) vs numpy Workshop-equivalent skinning on sampled garment vertices',
            'proposed_tolerance_body_heights': 1e-5, 'poses': out, 'structure': bird['parity']['structure'],
            'within_tolerance': all(v['max_error_body_heights'] < 1e-5 for v in out.values())}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--client', type=Path, required=True)
    a = ap.parse_args()
    sheets(a.client)
    p = parity()
    review = json.loads((D / 'review.json').read_text())
    rec = json.loads((S / 'studio-validation.json').read_text())
    review['runtime'] = {'studio': {r['name']: {'sha256': r['sha256'], 'clips': r['clips'], 'page_errors': r['errors'], 'shots': len(r['shots'])} for r in rec['records']},
                         'studio_viewer_sha256': rec['studio_viewer_sha256'], 'skinning_parity': p}
    (D / 'review.json').write_text(json.dumps(review, indent=1, sort_keys=True) + '\n')
    print(json.dumps(p, indent=1))


if __name__ == '__main__':
    main()
