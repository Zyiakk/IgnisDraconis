"""Blender (headless, --factory-startup), stage 4: the fire patch's mesh SM_ID_Pool, copied from Ragnarok (tools/blender/ragnarok.py,
the pool at its end; 2026-12-28): a low fuel bed with staggered tongues and overhead slices, UV.x a separate noise phase per sheet
(scripts/pool.hlsl draws the flames), radius fire.PATCH_RADIUS. Symmetric: the import's y mirror does not matter.
Usage: blender -b --factory-startup --python-exit-code 1 --python tools/blender/id_pool.py -- <build>/fire"""
import math, os, sys
from math import cos, sin
import bpy
HERE = os.path.dirname(os.path.abspath(__file__)); W = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(W, "scripts"))
from ignisdraconis import fire as V
OUT = sys.argv[sys.argv.index("--") + 1]; os.makedirs(OUT, exist_ok=True)
for o in list(bpy.data.objects): bpy.data.objects.remove(o)

verts, faces, coords = [], [], []
def sheet(corners, phase):
    start = len(verts)
    verts.extend(corners)
    faces.append(tuple(range(start, start + 4)))
    coords.extend((phase + .02 + .96*u, v) for u, v in ((0,0),(1,0),(1,1),(0,1)))

radius = V.PATCH_RADIUS / 100
sheet([(x*radius, y*radius, .012) for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))], 0)
for k in range(17):
    angle = k * 2.399963
    r = radius * .78 * math.sqrt(k/16)
    x,y = r*cos(angle), r*sin(angle)
    w = .24 - .08*r/radius
    h = (.52 + .11*cos(5*k)) * (1 - .55*r/radius)
    dx,dy = w*cos(2*angle), w*sin(2*angle)
    sheet([(x-dx,y-dy,-.015),(x+dx,y+dy,-.015),(x+dx,y+dy,h),(x-dx,y-dy,h)], k+1)
for level, z in enumerate((.065, .145, .245), start=1):
    sheet([(x*radius, y*radius, z) for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))], 17+level)
pool = bpy.data.meshes.new("Pool")
pool.from_pydata(verts, [], faces)
uv = pool.uv_layers.new()
for loop in pool.loops:
    uv.data[loop.index].uv = coords[loop.vertex_index]
ob = bpy.data.objects.new("SM_ID_Pool", pool)
bpy.context.scene.collection.objects.link(ob)
bpy.ops.object.select_all(action="DESELECT"); ob.select_set(True); bpy.context.view_layer.objects.active = ob
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "SM_ID_Pool.fbx"), use_selection=True, bake_space_transform=True, bake_anim=False,
                         mesh_smooth_type="FACE", add_leaf_bones=False)
print("POOL OK", len(faces))
