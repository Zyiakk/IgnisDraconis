"""Blender (headless): mesh checks of the dragon model (build/ignisdraconis/model/dragon.blend): per object and per loose part the
signed volume (negative = normals inside: a viewer culling back faces shows the part see-through), open edges (holes) and
non-manifold edges. Prints CHECK <object> parts=<n> inverted=<n> open=<n> nonmanifold=<n> and CHECK OK when all are clean.
Usage: blender -b <dragon.blend> --python-exit-code 1 --python tools/blender/id_check.py"""
import sys
import bpy, bmesh

bad = 0
for o in bpy.data.objects:
    if o.type != "MESH": continue
    bm = bmesh.new(); bm.from_mesh(o.data); bm.transform(o.matrix_world)
    bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    seen, parts, inverted, inv_where = set(), 0, 0, []
    for f0 in bm.faces:
        if f0.index in seen: continue
        stack, comp = [f0], []
        seen.add(f0.index)
        while stack:
            f = stack.pop(); comp.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g.index not in seen: seen.add(g.index); stack.append(g)
        parts += 1
        vol = 0.0
        for f in comp:
            vs = [v.co for v in f.verts]
            for i in range(1, len(vs) - 1): vol += vs[0].dot(vs[i].cross(vs[i + 1])) / 6.0
        if vol < 0:
            inverted += 1
            c = sum((v.co for f in comp for v in f.verts), comp[0].verts[0].co * 0) / sum(len(f.verts) for f in comp)
            inv_where.append(tuple(round(x, 2) for x in c))
    open_e = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    nonman = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    print("CHECK %s parts=%d inverted=%d open=%d nonmanifold=%d %s" % (o.name, parts, inverted, open_e, nonman, inv_where[:8]))
    bad += inverted + open_e + nonman
    bm.free()
print("CHECK OK" if bad == 0 else "CHECK FAILED %d" % bad)
sys.exit(0 if bad == 0 else 1)
