"""Sample the exported component surfaces against C3 at expression extrema and blends."""
import json
import numpy as np
import facial_construction_review as review

poses = {**review.face.PRE,'closed':{'blinkLeft':1,'blinkRight':1},
         'left':{'gaze':1},'right':{'gaze':-1},
         'half smile and gaze':{'blinkLeft':.5,'blinkRight':.5,'gaze':.6,'smile':.75}}
result = {}
for pose,controls in poses.items():
    result[pose] = {}
    for part,mesh in zip(review.parts,review.model(controls)[1:]):
        xyz,tris = mesh[:2]
        samples = np.vstack((xyz,xyz[tris].mean(1)))
        dz = [1000*(z-review.s.z(x,y)) for x,y,z in samples]
        result[pose][part[0]] = {'min_mm':round(min(dz),3),'max_mm':round(max(dz),3),
                                 'samples_under_skin':sum(int(v<0) for v in dz),'samples':len(dz)}
(review.OUT/'surface-clearance.json').write_text(json.dumps(result,indent=2)+'\n')
