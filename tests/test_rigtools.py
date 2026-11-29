import math
import struct
import unittest
from characterforge.meshops import GLB
from characterforge.rigtools import bind, append, retarget
from test_meshops import fixture


def unrigged():
    g=GLB(fixture()); p=g.doc['meshes'][0]['primitives'][0]; del p['attributes']['JOINTS_0']; del p['attributes']['WEIGHTS_0']; del g.doc['skins']; g.doc['nodes']=[{'mesh':0}]; g.doc['scenes']=[{'nodes':[0]}]; g.doc['scene']=0; return g


def plan():
    return {'mesh':0,'primitive':0,'bones':[{'name':'root','head':[0,0,0],'tail':[0,1,0],'radius':2},{'name':'arm','parent':'root','head':[1,0,0],'tail':[1,1,0],'radius':2}],'seeds':{'0':{'root':1},'1':{'arm':1}}}


class RigTools(unittest.TestCase):
    def test_bind(self):
        g=unrigged(); r=bind(g,plan()); self.assertEqual(r['bones'],['root','arm']); self.assertEqual(g.doc['scenes'][0]['nodes'],[0,1]); self.assertEqual(g.doc['nodes'][1]['children'],[2]); self.assertEqual(g.doc['nodes'][2]['translation'],[1,0,0]); skin=g.doc['skins'][0]; a=g.doc['accessors'][skin['inverseBindMatrices']]; v=g.doc['bufferViews'][a['bufferView']]; m=struct.unpack_from('<16f',g.data,v['byteOffset']+64); self.assertEqual(m[12:15],(-1,0,0)); p,_,_=g.primitive(plan()); j=g.rows(p['attributes']['JOINTS_0'],'VEC4',[5123]); w=g.rows(p['attributes']['WEIGHTS_0'],'VEC4',[5126]); self.assertEqual((j[1][0],w[1][0]),(1,1)); self.assertTrue(all(abs(sum(v)-1)<1e-6 for v in w)); GLB(g.encode())

    def test_bind_refusals(self):
        p=plan(); p['bones'][0]['radius']=.01; p['bones'][1]['radius']=.01; p['seeds']={}; p['bones'][0]['vertices']=[0]; p['bones'][1]['vertices']=[1]
        with self.assertRaisesRegex(ValueError,'uncovered'): bind(unrigged(),p)
        with self.assertRaisesRegex(ValueError,'unrigged'): bind(GLB(fixture()),plan())

    def test_retarget_rotation_basis(self):
        donor=unrigged(); target=unrigged(); bind(donor,plan()); bind(target,plan()); q=math.sqrt(.5)
        ti=append(donor,[(0.,),(1.,)],'SCALAR'); vi=append(donor,[(0.,0.,0.,1.),(q,0.,0.,q)],'VEC4'); donor.doc['animations']=[{'name':'wave','samplers':[{'input':ti,'output':vi,'interpolation':'LINEAR'}],'channels':[{'sampler':0,'target':{'node':2,'path':'rotation'}}]}]
        req={'source_animation':0,'name':'copy','mapping':{'arm':{'target':'arm','basis':[0,0,q,q]}}}
        r=retarget(target,donor,req); self.assertEqual(r['keys'],2); clip=target.doc['animations'][0]; rows=target.rows(clip['samplers'][0]['output'],'VEC4',[5126]); self.assertAlmostEqual(rows[1][0],0,places=5); self.assertAlmostEqual(rows[1][1],q,places=5); self.assertAlmostEqual(rows[1][3],q,places=5); self.assertEqual(clip['channels'][0]['target']['node'],2)
        with self.assertRaisesRegex(ValueError,'duplicate'): retarget(target,donor,req)

    def test_retarget_unmapped(self):
        donor=unrigged(); target=unrigged(); bind(donor,plan()); bind(target,plan()); donor.doc['animations']=[{'channels':[{'target':{'node':1,'path':'translation'}}],'samplers':[]}]
        req={'source_animation':0,'name':'copy','mapping':{'arm':{'target':'arm','basis':[0,0,0,1]}}}
        with self.assertRaisesRegex(ValueError,'unmapped'): retarget(target,donor,req)


if __name__=='__main__': unittest.main()
