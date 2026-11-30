"""Rebuild CF-07B labelled review sheets and the closeout from recorded evidence."""
import json,sys,hashlib
from pathlib import Path
from PIL import Image,ImageDraw
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'library')]
import master_body_deformation_repair as r
O=r.ROOT/'library/master-body-deformation-repair';E=json.load(open(O/'evidence.json')); b,d=[E['stages'][k] for k in ['C3','D2']]
# Labelled matched Studio captures; retain originals for traceability.
for pose in ['Rest','Seated','Glasses','Tea','Wave']:
 sheet=Image.new('RGB',(1200,700),'#ddd');draw=ImageDraw.Draw(sheet)
 for row,name in enumerate(['C3','D2']):
  for col,view in enumerate(['front','profile','three-quarter']):
   im=Image.open(O/f'studio-{name}-{pose}-{view}.png');im.thumbnail((400,320))
   sheet.paste(im,(col*400+(400-im.width)//2,row*350+25));draw.text((col*400+5,row*350+5),f'{name} / {pose} / {view}',fill='black')
 sheet.save(O/f'studio-comparison-{pose}.png')
# Larger matched software closeups expose the knee/hip tradeoff.
poses=json.load(open(r.ROOT/'studio/poses.json'));poses.update(dict(r.me.WRIST_PROXIES))
sheet=Image.new('RGB',(1200,800),'#ddd');draw=ImageDraw.Draw(sheet)
for row,(name,path) in enumerate([('C3',r.FACE),('D2',O/'D2-face.glb')]):
 for col,(pose,view,bounds) in enumerate([('Seated','left',(-.08,.55,.27)),('Glasses','front',(-.15,.85,.24)),('proxy: wrist twist','front',(-.38,.72,.16))]):
  im=r.render.render(r.meshes(path,poses[pose]),view,(400,375),bounds)[0]
  sheet.paste(Image.fromarray(im),(col*400,row*400+25));draw.text((col*400+5,row*400+4),f'{name} / {pose}',fill='black')
sheet.save(O/'joint-closeups.png')
lines=['# CF-07B · Bounded repair closeout','',
'**STOP — retain C3. D2 is a partially improved experimental candidate, not a successful overall repair.** One regional weight strategy and one correction were executed. Seated intersection counts and wrist twist improved, but visible overlap remains, knee collapse worsened, and wrist flex/extension each gained one crushed triangle. No further repair pass is authorized by this closeout.','',
'Base: latest main `b79fbef` (CF-07B plan), Studio baseline `b54477b6d0355cea1b27d186caf816c3c08e3754`. Pinned read-only Astral Bloom suite `'+r.REV+'`. Original body and face files and Studio default are unchanged. No Blender, Meshy, paid resources, client edits, reconstruction or Studio feature work.','',
'## Method and diagnosed regression','',
'Native `characterforge.meshops.stage(..., reweight-region)` receives explicit fixed seeds. Existing nonzero influences are raised to an exponent and renormalized; no bone influence is introduced. D1 sharpens the anterior leg/trunk blend (power 1.4) and forearm/hand blend (1.15). It worsens seated penetration and wrist twist, so it is rejected. The single correction D2 softens the same rows with powers 0.8 and 0.85. Elbow, shoulder, neck and head weights are not deliberately retuned. No optimizer, new solver, remeshing, corrective or motion change was introduced.','',
'**Mask audit:** the anterior leg/trunk selection tests `0 < sum(leg weights) < 1` without a tolerance. Float32 weights on some lower-leg and foot rows sum just below one, so the mask also includes those rows. The changed region therefore reaches the foot, not just the hip. This explains why the knee can change despite the intended hip scope; attribution is not a separate ablation test. This defect is preserved and disclosed rather than silently launching a third trial. A future reauthorized pass must constrain anatomical height and use a tolerance before any new evaluation.','',
'939 rows change: 516 anterior leg-mask rows and 423 wrist rows. Positions, normals, indices, topology and rest silhouette are exactly equal; max/p95 vertex movement and geometry deviation are **0 m**, hence rest silhouette IoU against C3 is **1** in every view. Weight changes and exact vertex IDs are in each plan and evidence.json.','',
'## Unchanged motion evidence','',
'All three body exports pass the unchanged 24-motion, 7-transition / 23-step replay. All required samples match, no motion or transition newly fails relative to C3. Raw runner comparison sections compare against the registered Birdsong replacement, not C3; use the three replay files or evidence.local_suite for C3 deltas. All local motion counts equal the authoritative runner counts.','',
'| Pose | C3 torn/crushed | D2 torn/crushed | C3 intersections | D2 intersections |','| --- | --- | --- | --- | --- |']
for pn in b['intersections']:
 counts='wrist_proxies' if pn.startswith('proxy:') else 'local_suite'
 before=b[counts].get(pn,[0,0]);after=d[counts].get(pn,[0,0])
 lines.append(f'| {pn} | {before[0]}/{before[1]} | {after[0]}/{after[1]} | {b["intersections"][pn]} | {d["intersections"][pn]} |')
lines+=['','Residual tears unchanged: wave 5; head turn and telescope 3 each; seated, glasses, head nod and sideways glance 1 each. See full sample map for transition counts.','',
'Intersection counts are non-adjacent triangle crossings, not penetration volume or a clearance guarantee. Matched renders show the belly/thigh overlap persists. Glasses and knitting forearms remain embedded in the torso. These poses conflict with the master body’s proportions; coupling the belly to the forearm would sacrifice independent control. Character-specific pose/prop fitting is a future option for Birdsong, not implemented here and not substituted for this replay.','',
'| Collapse proxy (higher is less radial collapse) | C3 min / p5 | D2 min / p5 |','| --- | --- | --- |']
for label,c in b['collapse'].items():
 a=d['collapse'][label];lines.append(f'| {label} | {c["min_ratio"]:.6f} / {c["p5_ratio"]:.6f} | {a["min_ratio"]:.6f} / {a["p5_ratio"]:.6f} |')
lines+=['','The knee minimum falls from 0.776145 to 0.724949 (about 6.6% relative); its p5 is unchanged. Hip minimum and tea elbow, wave shoulder, wrist flex and sip collapse are unchanged. Twist radial collapse changes slightly despite its crushed-triangle improvement: these metrics measure different defects. D2 fails the requested no-meaningful-regression gate.','',
'## Asset and preservation evidence','',
'| Asset | Triangles | Bytes | SHA-256 |','| --- | --- | --- | --- |']
for label,path in [('C3 body',r.BODY),('C3 face',r.FACE),('D1 body',O/'D1-rejected-body.glb'),('D1 face',O/'D1-rejected-face.glb'),('D2 body',O/'D2-body.glb'),('D2 face',O/'D2-face.glb')]:
 lines.append(f'| {label} | {10420 if "face" in label else 10000} | {path.stat().st_size} | `{r.sha(path)}` |')
lines+=['','All candidates retain 5,002 body vertices, 10,000 body / 10,420 assembled triangles, the 24-bone hierarchy, transforms, inverse binds and continuous closed body topology (one component, Euler 2, zero boundary/nonmanifold/duplicate/zero-area faces). Rest intersections remain zero. Byte growth comes from the existing append-only native weight writer; all assets remain below 2.5 MB.','',
'Preservation checks compare every original binary byte as a prefix, all nodes/skin/animations/materials, all seven face meshes and morph data, body position/normal/index accessors, head weights and nonzero influence support. The two exports receive the same seed plan, so the face-equipped body and bare-body weights agree. All eight clips, Head-local coordinates, attachment transforms and facial clearance are unchanged by construction and decoded checks.','',
'## Visual and runtime scope','',
'[Studio seated comparison](studio-comparison-Seated.png) · [rest](studio-comparison-Rest.png) · [glasses](studio-comparison-Glasses.png) · [tea](studio-comparison-Tea.png) · [wave](studio-comparison-Wave.png) · [joint closeups](joint-closeups.png). Software front/profile/three-quarter sheets also cover knitting and wrist twist. Both viewers use matched lighting and framing within their own before/after comparisons. Original Meshy and CF-01-P controls remain in CF-05A/B evidence; they were not regenerated or acquired here.','',
'Playwright used installed Chromium and SwiftShader on the existing Studio. A separately hash-registered in-memory test fixture serves each exact face GLB and replaces only the expected asset hash in the viewer module. Test-only object access permits fixed camera positioning. Unknown-file checks and the entire original lighting/material path remain active. Studio source and default asset are unchanged; its displayed “C3 / CF-06B” label remains the original UI, so identify D2 captures by filename and studio-validation.json hash, not that label.','',
'Both actual assets loaded with zero page exceptions; all eight clips advanced and scrubbed. Blink closed both eyes, wink closed only the right eye, and the existing client-vendored GLTFLoader smoke passed on D2. Body poses and Head attachments rendered in Studio. **Suspected overexposure remains visible in both baseline and candidate** and was not adjusted. Software rendering is a separate review proxy, not a claim about the client felt shader.','',
'## Tests and continuation','',
'Run and recorded: full pinned body replays (C3/D1/D2); five wrist proxies each; rest and 12 posed intersection checks each; collapse and topology; decoded preservation and byte-identical export reproduction; original facial-construction regression tests; existing loader smoke; Studio playback and matched captures. No physical phone/Safari, held props, garment fitting, client felt shader or general glTF conformance validation was run. Full replay is body-only; face-equipped preservation and playback use separate checks.','',
'Reproduce from repository root with the client pinned to the revision above:','',
'```sh','python library/master_body_deformation_repair.py --client /path/to/pinned-client --out /tmp/cf07b-fresh','python library/master_body_deformation_repair_review.py  # rebuild recorded sheets/report','python -m unittest discover -s library -p test_master_body_deformation_repair.py -v','node library/facial_construction_loader_smoke.cjs /path/to/pinned-client library/master-body-deformation-repair/D2-face.glb','python studio/serve.py  # after the existing locked npm installation','node library/master_body_deformation_repair_studio.cjs','```','',
'The experiment refuses existing output GLBs. Stop condition reached: one strategy and its single correction are exhausted; no safe net improvement was established. **C3 remains the retained baseline.** D2 is available for inspection only, with the numeric tradeoffs above. No second major pass, reconstruction or Studio expansion has started.']
(O/'README.md').write_text('\n'.join(lines)+'\n')
