"""Run inside Blender 4.2+ in a fresh background process; never in a live scene."""
import json
import math
import sys
from pathlib import Path


def run(source, output, plan):
    import bpy
    import bmesh
    if bpy.app.version < (4, 2, 0):
        raise ValueError('Blender 4.2+ required')
    if output.exists() or source.resolve() == output.resolve():
        raise ValueError('candidate must be a new file')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if source.suffix.lower() == '.glb':
        bpy.ops.import_scene.gltf(filepath=str(source))
    elif source.suffix.lower() == '.blend':
        bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False, use_scripts=False)
    else:
        raise ValueError('expected GLB or trusted BLEND')
    def object_named(name, kind):
        obj = bpy.data.objects.get(name)
        if obj is None or obj.type != kind or obj.name not in bpy.context.view_layer.objects:
            raise ValueError('missing or invalid object: ' + name)
        return obj
    def activate(obj):
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
    op = plan['operation']
    if op == 'inventory':
        return {'objects': [{'name': o.name, 'type': o.type, 'vertices': len(o.data.vertices) if o.type == 'MESH' else None, 'bones': [b.name for b in o.data.bones] if o.type == 'ARMATURE' else []} for o in bpy.context.scene.objects]}
    target = object_named(plan['mesh'], 'MESH')
    if op == 'clean-unrigged':
        if target.data.shape_keys or target.vertex_groups or target.modifiers or target.parent or target.data.users != 1:
            raise ValueError('cleanup only on independent unrigged single-user mesh')
        tolerance = float(plan['distance'])
        if not math.isfinite(tolerance) or tolerance <= 0 or tolerance > 0.01:
            raise ValueError('distance must be in (0, 0.01] local units')
        bm = bmesh.new()
        try:
            bm.from_mesh(target.data)
            before = len(bm.verts)
            bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=tolerance)
            removed = before - len(bm.verts)
            if removed > int(plan['max_removed_vertices']):
                raise ValueError('vertex removal exceeds budget')
            bm.to_mesh(target.data)
            target.data.update()
        finally:
            bm.free()
        detail = {'removed_vertices': removed}
    elif op == 'bind-template':
        if target.data.shape_keys or target.vertex_groups or target.modifiers or target.parent:
            raise ValueError('automatic bind only on unrigged mesh')
        bones = plan['bones']
        names = [b['name'] for b in bones]
        if not names or len(set(names)) != len(names) or any(not n for n in names):
            raise ValueError('invalid bone names')
        arm_data = bpy.data.armatures.new('CF_Template')
        arm = bpy.data.objects.new('CF_Template', arm_data)
        bpy.context.collection.objects.link(arm)
        arm.matrix_world = target.matrix_world.copy()
        activate(arm)
        bpy.ops.object.mode_set(mode='EDIT')
        created = {}
        for spec in bones:
            name = spec['name']
            head, tail = spec['head'], spec['tail']
            if len(head) != 3 or len(tail) != 3 or not all(math.isfinite(float(v)) for v in head + tail) or math.dist(head, tail) < 1e-6:
                raise ValueError('invalid bone endpoints')
            bone = arm_data.edit_bones.new(name)
            if bone.name != name:
                raise ValueError('bone name changed by Blender')
            bone.head, bone.tail = head, tail
            parent = spec.get('parent')
            if parent is not None:
                bone.parent = created[parent]
            created[name] = bone
        bpy.ops.object.mode_set(mode='OBJECT')
        target.select_set(True)
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.parent_set(type='ARMATURE_AUTO')
        if not any(m.type == 'ARMATURE' and m.object == arm for m in target.modifiers):
            raise ValueError('automatic bind did not produce an armature modifier')
        detail = {'bones': names}
    elif op == 'transfer-garment':
        donor = object_named(plan['donor'], 'MESH')
        if target == donor or target.vertex_groups or target.modifiers or target.parent or target.data.shape_keys:
            raise ValueError('transfer requires independent unrigged target garment')
        arm = [m.object for m in donor.modifiers if m.type == 'ARMATURE' and m.object is not None]
        if len(arm) != 1 or not donor.vertex_groups:
            raise ValueError('donor must have one armature and weights')
        if donor.matrix_world != target.matrix_world:
            raise ValueError('align donor and garment in the same object frame first')
        activate(target)
        for group in donor.vertex_groups:
            target.vertex_groups.new(name=group.name)
        mod = target.modifiers.new('CF_WeightTransfer', 'DATA_TRANSFER')
        mod.object = donor
        mod.use_vert_data = True
        mod.data_types_verts = {'VGROUP_WEIGHTS'}
        mod.vert_mapping = 'POLYINTERP_NEAREST'
        mod.layers_vgroup_select_src = 'ALL'
        mod.layers_vgroup_select_dst = 'NAME'
        bpy.ops.object.modifier_apply(modifier=mod.name)
        mod = target.modifiers.new('CF_Armature', 'ARMATURE')
        mod.object = arm[0]
        detail = {'donor': donor.name, 'method': 'nearest face interpolation'}
    else:
        raise ValueError('unknown Blender operation')
    if op in ('bind-template', 'transfer-garment'):
        arm = next(m.object for m in target.modifiers if m.type == 'ARMATURE')
        names = {b.name for b in arm.data.bones if b.use_deform}
        groups = target.vertex_groups
        worst = 0.0
        for v in target.data.vertices:
            entries = [(g.group, g.weight) for g in v.groups if groups[g.group].name in names and g.weight > 0]
            if not entries or any(not math.isfinite(w) for _, w in entries):
                raise ValueError('unweighted or invalid garment/body vertex')
            top = sorted(entries, key=lambda x: (-x[1], x[0]))[:4]
            total = sum(w for _, w in top)
            discarded = 1 - total / sum(w for _, w in entries)
            worst = max(worst, discarded)
            if discarded > 0.05:
                raise ValueError('top-four truncation exceeds 5%')
            for i, _ in entries:
                groups[i].remove([v.index])
            for i, w in top:
                groups[i].add([v.index], w / total, 'REPLACE')
        detail['max_discarded_weight'] = worst
    # Export the full assembly, including donor and armature when present.
    if output.suffix.lower() == '.blend':
        bpy.ops.wm.save_as_mainfile(filepath=str(output))
    elif output.suffix.lower() == '.glb':
        bpy.ops.export_scene.gltf(filepath=str(output), export_format='GLB', export_animations=False, export_extras=True)
    else:
        raise ValueError('output must be .blend or .glb')
    if not output.is_file():
        raise ValueError('Blender did not write candidate')
    return detail


if __name__ == '__main__':
    src, dest, request, report = map(Path, sys.argv[sys.argv.index('--') + 1:])
    result = run(src, dest, json.loads(request.read_text()))
    report.write_text(json.dumps(result, sort_keys=True))
