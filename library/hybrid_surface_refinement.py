"""CF-05B: staged refinement of CF-05A candidate B (normals, armpit intersections, one forearm articulation hypothesis).

    python library/hybrid_surface_refinement.py --source MESHY_UNTEXTURED.glb --meshopt LIBMESHOPT.so \
        --client PINNED_ASTRAL_BLOOM_4ef6a30 --out SCRATCH --assets library/hybrid-surface-refinement \
        --evidence library/evidence/hybrid-surface-refinement-2026-11-29.json

Stages (see library/hybrid-surface-refinement.md); each is a separate candidate kept as evidence:
  C1  normals only (raw). B's exact positions, indices and weights; NORMAL replaced by the source's own stored normal at
      each retained source vertex (the source has no duplicate positions, so the correspondence is one to one).
      Rejected: smears the face with grooves the geometry no longer has.
  C1b C1 with the one bounded correction: where the source normal departs 10-30 degrees or more from the reduced
      surface's own normal, blend toward the reduced normal. Positions, indices and weights still equal B's.
  C2  C1 plus a symmetric, masked relaxation of the two armpit folds where B has intersecting triangles. Weights are
      unchanged; the normals of moved vertices and their neighbours are the source normals rotated by the change of
      the local surface normal, so shading stays continuous with C1.
  C3  C2 plus one articulation hypothesis on both forearms: elbow blend 0.75 -> 1.0 tube radius (the rule that fixed
      B's knee) and wrist blend 0.5 -> 0.65 tube radius. Weights are recomputed on B's geometry from B's parameters
      with only those two numbers changed. Leg, hip, shoulder, neck and head bands are B's.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'library')]
import hybrid_master_body as hb  # noqa: E402
import hybrid_master_body_eval as ev  # noqa: E402
import master_body as mb  # noqa: E402
import master_body_eval as mbe  # noqa: E402
import render  # noqa: E402
from characterforge import advanced, rigtools  # noqa: E402
from characterforge.meshops import GLB  # noqa: E402

VERSION = 'cf05b-hybrid-surface-refinement-0.1'
CONTROL = {'path': 'library/hybrid-master-body/B-body.glb', 'sha256': 'f6cf6b8f63e5ecf9518ed1b9dd819f32b49815846de3c07dff422a8982bdb030',
           'replay_report_id': 'b11e8cafbcc1a9a759926581ba18ae1c0d86a5e09e141df8bf3e1d342a6e3859'}
ARMPIT = {'centres': [[0.200, 0.814, 0.020], [-0.200, 0.814, 0.020]], 'radius': 0.035, 'falloff': '(1 - r/R)^2', 'step': 0.1,
          'operator': 'uniform Laplacian (one-ring mean), Jacobi, both sides in the same pass', 'max_passes': 10,
          'stop': 'first pass after which the whole surface has no intersecting triangle pair'}
NORMAL_BLEND = {'band_deg': [10.0, 30.0], 'rule': 'N = normalize((1 - t) N_source + t N_reduced), t = smoothstep(10, 30, angle between them)',
                'why': 'raw source normals (C1) keep engraved eye, brow and mouth grooves the 10k geometry no longer has, which smears the face; this is the one bounded correction of that diagnosed regression'}
ARTICULATION = {'elbow_blend_in_tube_radii': 1.0, 'wrist_blend_in_tube_radii': 0.65}
SKIN = (247, 199, 150)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def unrigged(P, F, N):
    w = mb.Writer()
    attrs = {'POSITION': w.add(P, 'VEC3', 5126, 34962, True), 'NORMAL': w.add(N, 'VEC3', 5126, 34962)}
    ind = w.add(F.reshape(-1), 'SCALAR', 5125, 34963)
    doc = {'asset': {'version': '2.0', 'generator': mb.VERSION}, 'scene': 0, 'scenes': [{'nodes': [0]}],
           'nodes': [{'name': 'master_body', 'mesh': 0}], 'materials': [mb.MATERIALS['body']],
           'meshes': [{'name': 'master_body', 'primitives': [{'attributes': attrs, 'indices': ind, 'mode': 4, 'material': 0}]}]}
    return w.glb(doc)


def bind(out, name, P, F, N, W, J):
    d = out / name; d.mkdir(parents=True, exist_ok=True)
    raw = unrigged(P, F, N); (d / 'body-unrigged.glb').write_bytes(raw)
    body = d / 'body.glb'
    if body.exists():
        body.unlink()
    rep = rigtools.execute('bind-template', d / 'body-unrigged.glb', sha(raw), body, hb.bind_plan(J, W))
    return {'body.glb': sha(body.read_bytes()), 'body-unrigged.glb': sha(raw), 'bind_plan_sha256': rep['plan_sha256'], 'bytes': body.stat().st_size}


def attributes(path):
    g = GLB(Path(path).read_bytes()); p = g.doc['meshes'][0]['primitives'][0]; out = {}
    for k, (kind, comp) in {'POSITION': ('VEC3', 5126), 'NORMAL': ('VEC3', 5126), 'JOINTS_0': ('VEC4', 5123), 'WEIGHTS_0': ('VEC4', 5126)}.items():
        out[k] = np.array(g.rows(p['attributes'][k], kind, [comp]))
    out['indices'] = np.array(g.rows(p['indices'], 'SCALAR', [5125]))
    out['nodes'] = g.doc['nodes']; out['skin'] = g.doc['skins']
    return out


def neighbours(n, F):
    nb = [[] for _ in range(n)]
    for a, b in hb.edges_of(F):
        nb[a].append(b); nb[b].append(a)
    return nb


def relax_armpits(P, F):
    nb = neighbours(len(P), F); fall = np.zeros(len(P))
    for c in ARMPIT['centres']:
        r = np.linalg.norm(P - np.array(c), axis=1); fall = np.maximum(fall, np.clip(1 - r / ARMPIT['radius'], 0, 1) ** 2)
    idx = np.where(fall > 0)[0]; X = P.copy(); passes = 0
    for passes in range(1, ARMPIT['max_passes'] + 1):
        avg = np.array([X[nb[i]].mean(0) for i in idx]); X[idx] += ARMPIT['step'] * fall[idx, None] * (avg - X[idx])
        if hb.self_intersections(X, F)['intersecting_pairs'] == 0:
            break
    d = np.linalg.norm(X - P, axis=1); moved = np.where(d > 0)[0]
    return X, {'passes': passes, 'candidate_vertices': int(len(idx)), 'moved_vertices': int(len(moved)), 'moved_ids': moved.tolist(),
               'max_displacement_m': float(d.max()), 'p95_displacement_m': float(np.percentile(d[moved], 95)),
               'per_side_moved': {'left (+x)': int((P[moved, 0] > 0).sum()), 'right (-x)': int((P[moved, 0] < 0).sum())}}


def rotate_normals(N, a, b):
    """Rotate each N by the rotation taking unit a to unit b (Rodrigues); identity where a == b."""
    a = a / np.linalg.norm(a, axis=1, keepdims=True); b = b / np.linalg.norm(b, axis=1, keepdims=True)
    v = np.cross(a, b); c = (a * b).sum(1); s = np.linalg.norm(v, axis=1); out = N.copy()
    rot = np.where(s > 1e-12)[0]  # only rows whose local surface normal changed are touched (and renormalized)
    for i in rot:
        k = v[i] / s[i]; K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
        R = np.eye(3) + s[i] * K + (1 - c[i]) * K @ K; out[i] = R @ N[i]; out[i] /= np.linalg.norm(out[i])
    return out


def build(source, meshopt, out):
    r = hb.build(source, meshopt, out / 'B', 'B')
    assert r['record']['hashes']['body.glb'] == CONTROL['sha256'], 'candidate B did not rebuild byte for byte'
    P, F, W, J, L, used = r['P'], r['F'], r['W'], r['J'], r['L'], r['used']
    _, N0, _, _ = hb.load_source(source)
    Ns = N0[used] / np.linalg.norm(N0[used], axis=1, keepdims=True)  # uniform scale and translation leave normals unchanged
    Nb = mb.vertex_normals(P, F)
    ang = np.degrees(np.arccos(np.clip((Nb * Ns).sum(1), -1, 1)))
    rec = {'control': CONTROL, 'source_normals': {'source_positions': int(len(N0)), 'distinct_positions': int(len(np.unique(hb.load_source(source)[0], axis=0))),
                                                   'ambiguous_vertices': 0, 'correspondence': 'candidate vertex i is source vertex used[i]; positions identical by construction',
                                                   'transform': 'uniform scale 0.89338 and floor translation: normals unchanged, renormalized',
                                                   'angle_B_recomputed_vs_source_deg': {'mean': float(ang.mean()), 'p95': float(np.percentile(ang, 95)), 'max': float(ang.max()),
                                                                                        'over_45': int((ang > 45).sum())}}}
    stages = {}
    stages['C1'] = {'hashes': bind(out, 'C1', P, F, Ns, W, J), 'P': P, 'N': Ns, 'W': W}
    t = mb.smooth(*NORMAL_BLEND['band_deg'], ang)[:, None]; Nc = (1 - t) * Ns + t * Nb; Nc /= np.linalg.norm(Nc, axis=1, keepdims=True)
    stages['C1b'] = {'hashes': bind(out, 'C1b', P, F, Nc, W, J), 'P': P, 'N': Nc, 'W': W,
                     'normal_blend': dict(NORMAL_BLEND, vertices_blended=int((t[:, 0] > 0).sum()), vertices_fully_reduced=int((t[:, 0] >= 1).sum()))}
    X, relax = relax_armpits(P, F)
    N2 = rotate_normals(Nc, mb.vertex_normals(P, F), mb.vertex_normals(X, F))
    changed_n = np.where(np.abs(N2 - Nc).max(1) > 0)[0]
    relax['normals_rotated'] = int(len(changed_n))
    stages['C2'] = {'hashes': bind(out, 'C2', X, F, N2, W, J), 'P': X, 'N': N2, 'W': W, 'relax': relax}
    wp = copy.deepcopy(hb.PARAMS['B']['weights']); wp.update(ARTICULATION)
    W3, _, _ = hb.weights(P, F, J, L, wp)
    dW = np.abs(W3 - W).sum(1)
    stages['C3'] = {'hashes': bind(out, 'C3', X, F, N2, W3, J), 'P': X, 'N': N2, 'W': W3,
                    'weights_changed': {'rows': int((dW > 1e-9).sum()), 'max_row_l1': float(dW.max()),
                                        'bones_touched': sorted({mb.JOINTS[j] for j in np.where(np.abs(W3 - W).max(0) > 1e-9)[0]})}}
    return r, rec, stages


# --------------------------------------------------------------------------- evaluation helpers

def posed_normals(N, W, M):
    R = np.einsum('vj,jab->vab', W, M[:, :, :3]); n = np.einsum('vab,vb->va', R, N)
    return n / np.linalg.norm(n, axis=1, keepdims=True)


def closeup(meshes, view, centre, half, size=(300, 300)):
    return render.render(meshes, view, size, (centre[0], centre[1], half))[0]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for k in ('source', 'meshopt', 'client', 'out', 'assets', 'evidence'):
        ap.add_argument('--' + k, type=Path, required=True)
    a = ap.parse_args(); out, assets = a.out, a.assets; out.mkdir(parents=True, exist_ok=True); assets.mkdir(parents=True, exist_ok=True)
    rev = subprocess.run(['git', '-C', str(a.client), 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
    sys.path[:0] = [str(a.client / 'workshop'), str(a.client / 'workshop/fixes')]
    import humanoid_check  # noqa: E402  (pinned client, read only)
    import geometry  # noqa: E402
    spec = humanoid_check.spec_for('birdsong'); samples = mbe.samples(spec)
    poses = {m['name']: m['pose'] for m in spec['motions']}; poses.update(dict(mbe.WRIST_PROXIES))
    r, rec, stages = build(a.source, a.meshopt, out)
    P0, N0, F0, _ = hb.load_source(a.source); Q, _ = hb.normalize(P0, 1.70)
    F = r['F']; D = r['D']
    evidence = {'evidence_id': 'cf05b-hybrid-surface-refinement-2026-11-29', 'schema_version': 1, 'version': VERSION,
                'question': 'Can B be refined in shading, rest intersections and forearm articulation without new failures, worse penetration or silhouette loss?',
                'client': {'repository': 'sonomaserena/astral-bloom', 'suite_revision': rev, 'read_only': True},
                'source': hb.SOURCE, 'parameters': {'armpit': ARMPIT, 'articulation': ARTICULATION, 'base': 'CF-05A PARAMS[B]'},
                'generator': {p: sha((ROOT / p).read_bytes()) for p in ('library/hybrid_surface_refinement.py', 'library/hybrid_master_body.py',
                                                                         'library/hybrid_master_body_eval.py', 'library/render.py')},
                'normals': rec['source_normals'], 'stages': {}, 'production_approved': False,
                'tests_run': [], 'tests_not_run': ['device or runtime shading', 'client felt shader', 'held props', 'garment fit', 'corrective morphs (none authored)']}
    # control attributes for the identity check
    ctrl = attributes(ROOT / CONTROL['path'])
    Pb, _, Wb, _ = ev.read_skinned(ROOT / CONTROL['path'])  # B as shipped (float32, top-4), so renders match its replay
    all_sets = {'B': (Pb, ctrl['NORMAL'].astype(float), Wb)}
    for name, st in stages.items():
        path = out / name / 'body.glb'; at = attributes(path); e = {'hashes': st['hashes']}
        e['identical_to_B'] = {k: bool(np.array_equal(at[k], ctrl[k])) for k in ('POSITION', 'NORMAL', 'JOINTS_0', 'WEIGHTS_0', 'indices')}
        e['identical_to_B']['skeleton_nodes_and_inverse_binds'] = at['nodes'][1:] == ctrl['nodes'][1:] and at['skin'] == ctrl['skin']
        if 'relax' in st:
            e['armpit_relaxation'] = {k: v for k, v in st['relax'].items() if k != 'moved_ids'}; e['armpit_relaxation']['moved_ids'] = st['relax']['moved_ids']
        if 'normal_blend' in st:
            e['normal_blend'] = st['normal_blend']
        if 'weights_changed' in st:
            e['weights_changed'] = st['weights_changed']
        Pq, Fq, Wq, Dq = ev.read_skinned(path)
        e['topology'] = hb.topology(Pq, Fq)
        nt = advanced.execute('topology', {'mesh': 0, 'primitive': 0}, path, st['hashes']['body.glb'])['detail']
        e['topology_native'] = {k: (len(x) if isinstance(x, list) else x) for k, x in nt.items()}
        e['self_intersections_rest'] = hb.self_intersections(Pq, Fq)
        dev = ev.closest_dist(Q[np.random.default_rng(5).choice(len(Q), 4000, replace=False)], Pq, Fq)
        e['surface_deviation_source_to_candidate_m'] = {'mean': float(dev.mean()), 'p95': float(np.percentile(dev, 95)), 'max': float(dev.max())}
        e['local_suite'] = ev.suite_counts(Pq, Fq, Wq, Dq, samples); e['wrist_proxies'] = ev.suite_counts(Pq, Fq, Wq, Dq, mbe.WRIST_PROXIES)
        e['torn_by_zone'] = {k: ev.localize(Pq, Fq, Wq, Dq, poses[k]) for k in poses if (e['local_suite'].get(k) or e['wrist_proxies'].get(k))[0]}
        sk = mbe.Skeleton(Dq); si = {}
        for pn in ev.INTERSECTION_POSES:
            X = Pq if pn == 'rest' else mbe.skin(Pq, Wq, sk.mats(poses[pn])); s = hb.self_intersections(X, Fq)
            si[pn] = {'intersecting_triangle_pairs': s['intersecting_pairs'], 'examples': s['examples'][:3]}
        e['posed_self_intersections'] = si
        col = {}
        for label, pn, joint in ev.COLLAPSE + [('wrist', 'proxy: wrist flex', 'LeftHand')]:
            ring = np.where(np.linalg.norm(Pq - Dq['joints'][joint], axis=1) < 0.16)[0]; M = sk.mats(poses[pn]); X = mbe.skin(Pq, Wq, M)
            jp = M[mb.JI[joint]] @ np.append(Dq['joints'][joint], 1); q = np.linalg.norm(X[ring] - jp, axis=1) / np.linalg.norm(Pq[ring] - Dq['joints'][joint], axis=1)
            col[f'{label} in {pn}'] = {'min_ratio': float(q.min()), 'p5_ratio': float(np.percentile(q, 5))}
        e['joint_collapse_proxy'] = col
        kn = poses['knitting']; _, moved, _, _ = geometry.pose(str(path), {k: dict(x) for k, x in kn.items()})
        e['posing_equivalence_knitting'] = float(np.abs(np.array(moved) - mbe.skin(Pq, Wq, sk.mats(kn))).max())
        run = subprocess.run([sys.executable, '-m', 'characterforge.candidate', '--case', ev.CASE, '--client', str(a.client), '--candidate', str(path),
                              '--sha256', st['hashes']['body.glb']], cwd=ROOT, capture_output=True, text=True)
        rep = json.loads(run.stdout); (out / name / 'replay.json').write_text(json.dumps(rep, sort_keys=True)); m = rep['measurements']
        e['workshop_replay'] = {'report_id': rep['report_id'], 'status': rep['status'], 'exit_code': run.returncode, 'baseline_report_id': rep['baseline_report_id'],
                                'summary': m['summary'], 'newly_failed': rep['comparison']['newly_failed'], 'same_samples': rep['comparison']['same_samples'],
                                'structure_checks': [{k: c.get(k) for k in ('check', 'pass', 'detail', 'warn') if k in c} for c in m['structure']['checks']],
                                'motions': {k: [x['stretched'], x['crushed'], x['pass']] for k, x in m['replay']['detail']['motions'].items()},
                                'transitions': {k: [[s['stretched'], s['crushed'], s['pass']] for s in x] for k, x in m['replay']['detail']['transitions'].items()}}
        e['local_predicates_equal_workshop_motion_counts'] = all(e['local_suite'][k] == x[:2] for k, x in e['workshop_replay']['motions'].items())
        evidence['stages'][name] = e; evidence['tests_run'].append(f'{name}: full pinned suite (24 motions, 7 transitions) via characterforge.candidate; five wrist proxies; topology; rest and posed intersections; collapse proxy')
        all_sets[name] = (Pq, at['NORMAL'].astype(float), Wq)
        print(name, st['hashes']['body.glb'][:12], rep['status'], m['summary']['failed_motions'], 'worst torn', max(x[0] for x in e['local_suite'].values()),
              'proxies', [x[0] for x in e['wrist_proxies'].values()], 'rest SI', e['self_intersections_rest']['intersecting_pairs'], 'id', e['identical_to_B'])
    evidence['renders'] = renders(all_sets, F, D, Q, F0, N0, poses, assets, evidence)
    for name in stages:
        for f in ('body.glb', 'body-unrigged.glb'):
            (assets / f'{name}-{f}').write_bytes((out / name / f).read_bytes())
    a.evidence.write_text(json.dumps(evidence, indent=1, sort_keys=True, default=float) + '\n')


def renders(sets, F, D, Q, F0, N0, poses, assets, evidence):
    files = {}; sk = mbe.Skeleton(D)
    src = ('Meshy source', [(Q, F0, SKIN, N0)])
    mesh = lambda k: [(sets[k][0], F, SKIN, sets[k][1])]
    order = [src, ('B (recomputed normals)', mesh('B')), ('C1 (raw source normals, rejected)', mesh('C1')), ('C1b (blended normals)', mesh('C1b')), ('C3 final', mesh('C3'))]

    def save(name, img):
        p = assets / name; img.save(p, optimize=True); files[name] = sha(p.read_bytes())
    # matched rest views
    rows = []
    for label, m in order:
        ims = [render.render(m, vw, (330, 500), (0, 0.86, 0.93))[0] for vw in ('front', 'left', 'back', 'three-quarter')]
        pil = Image.fromarray(np.concatenate(ims, 1)); ImageDraw.Draw(pil).text((8, 6), label, fill=(30, 30, 30)); rows.append(np.asarray(pil))
    save('rest-source-B-C1-C3.png', Image.fromarray(np.concatenate(rows, 0)))
    # silhouettes: identical masks expected for C1; C2/C3 moved 16 vertices by <= 2 mm
    refs = ev.reference_views(); sil = {}; src_masks = [ev.masks_at_reference([(Q, F0, SKIN)], rv)[0] for rv, _ in refs]
    for k in sets:
        sil[k] = {rv[0]: {'iou_vs_meshy_source': round(ev.iou(ev.masks_at_reference([(sets[k][0], F, SKIN)], rv)[0], sm), 4),
                          'iou_vs_CF-01-P': round(ev.iou(ev.masks_at_reference([(sets[k][0], F, SKIN)], rv)[0], rm), 4)} for (rv, rm), sm in zip(refs, src_masks)}
    evidence['silhouette_iou'] = sil
    # phone scale
    tiles = []
    for label, m in order:
        ims = [render.render(m, vw, (160, 240), (0, 0.85, 0.92))[0] for vw in ('front', 'left', 'back')]
        tiles.append((label, Image.fromarray(np.concatenate(ims, 1)).resize((300, 150), Image.LANCZOS)))
    canvas = Image.new('RGB', (310 * len(tiles) + 10, 190), render.BACKGROUND)
    for k, (label, im) in enumerate(tiles):
        canvas.paste(im, (10 + k * 310, 30)); ImageDraw.Draw(canvas).text((14 + k * 310, 8), label, fill=(40, 40, 40))
    save('phone-scale.png', canvas)
    # head shading close-up (normals cannot restore removed geometry)
    rws = [(f'{label} head', closeup(m, 'three-quarter', (0, 1.40), 0.33)) for label, m in order]
    ev.sheet(rws, assets / 'head-shading.png'); files['head-shading.png'] = sha((assets / 'head-shading.png').read_bytes())
    # armpit close-ups at rest: B vs C2 (geometry), wireframe-free shading
    rws = []
    for k in ('B', 'C1b', 'C2'):
        for vw, c in (('front', (0.20, 0.82)), ('three-quarter', (0.10, 0.82))):
            rws.append((f'{k} armpit {vw}', closeup([(sets[k][0], F, SKIN, sets[k][1])], vw, c, 0.11)))
    ev.sheet(rws, assets / 'armpit-closeup.png'); files['armpit-closeup.png'] = sha((assets / 'armpit-closeup.png').read_bytes())
    # joint close-ups in the priority poses, torn edges in red: B vs C3
    rws = []
    for k in ('B', 'C3'):
        P, N, W = sets[k]
        for pn, vw, c, half in (('looking over her glasses', 'three-quarter', (-0.12, 0.80), 0.25), ('raising a teacup', 'three-quarter', (-0.12, 0.80), 0.25),
                                ('proxy: wrist flex', 'three-quarter', (0.25, 0.72), 0.25), ('proxy: wrist twist', 'front', (0.0, 0.70), 0.45),
                                ('seated, hands on knees', 'left', (0.0, 0.55), 0.35)):
            M = sk.mats(poses[pn]); X = mbe.skin(P, W, M); NN = posed_normals(N, W, M); E, _, _ = ev.torn(P, F, W, D, poses[pn])
            im, b = render.render([(X, F, SKIN, NN)], vw, (300, 300), (c[0], c[1], half)); im = ev.overlay_torn(im, X, E, vw, b, (300, 300))
            rws.append((f'{k}: {pn} torn {len(E)}', im))
    for half in (0, 5):
        ev.sheet(rws[half:half + 5], assets / f'tmp-{half}.png')
    ev.stack([assets / 'tmp-0.png', assets / 'tmp-5.png'], assets / 'joint-closeups-B-vs-C3.png')
    for half in (0, 5):
        (assets / f'tmp-{half}.png').unlink()
    files['joint-closeups-B-vs-C3.png'] = sha((assets / 'joint-closeups-B-vs-C3.png').read_bytes())
    return files


if __name__ == '__main__':
    main()
