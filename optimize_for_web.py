# -*- coding: utf-8 -*-
"""把南川楼 .blend 按「楼层 x 材质」合并网格，产出适合手机 WebGL 的轻量 GLB。
原模型 4141 个独立网格（4144 draw call），合并后约 60 个网格，手机可流畅旋转。
运行：blender -b --factory-startup --python optimize_for_web.py
"""
import bpy
import os
import collections

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(BASE), "南川楼模型", "nanchuanlou.blend")
OUT = os.path.join(BASE, "assets", "nanchuanlou.glb")
os.makedirs(os.path.dirname(OUT), exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=SRC)

FLOORS = [
    "台基与广场",
    "首层四出抱厦",
    "二层探歇山平座",
    "三层重檐攒尖",
    "鎏金宝顶",
]


def floor_of(ob):
    """按名称关键词优先、顶点平均高度兜底划分楼层。"""
    n = ob.name
    if "宝顶" in n:
        return "鎏金宝顶"
    if "三层" in n:
        return "三层重檐攒尖"
    if "二层" in n:
        return "二层探歇山平座"
    if "首层" in n or "抱厦" in n:
        return "首层四出抱厦"
    if any(k in n for k in ("台基", "侧阶", "广场", "运河", "地下", "石栏")):
        return "台基与广场"
    me = ob.data
    if not me.vertices:
        return "台基与广场"
    mw = ob.matrix_world
    zs = [(mw @ v.co).z for v in me.vertices]
    z = sum(zs) / len(zs)
    if z >= 32.3:
        return "鎏金宝顶"
    if z >= 22.0:
        return "三层重檐攒尖"
    if z >= 12.0:
        return "二层探歇山平座"
    if z >= 4.5:
        return "首层四出抱厦"
    return "台基与广场"


groups = collections.defaultdict(lambda: {"verts": [], "faces": []})
floor_counts = collections.Counter()
src_count = 0

for ob in list(bpy.data.objects):
    if ob.type != "MESH":
        continue
    src_count += 1
    me = ob.data
    if not me.vertices or not me.polygons:
        continue
    label = floor_of(ob)
    floor_counts[label] += 1
    mat = me.materials[0] if me.materials else None
    mat_name = mat.name if mat else "默认材质"
    key = (label, mat_name)
    g = groups[key]
    offset = len(g["verts"])
    mw = ob.matrix_world
    for v in me.vertices:
        p = mw @ v.co
        g["verts"].append((p.x, p.y, p.z))
    for poly in me.polygons:
        g["faces"].append(tuple(offset + i for i in poly.vertices))

# 删除原对象（保留灯光/相机）
for ob in list(bpy.data.objects):
    if ob.type in ("CAMERA", "LIGHT"):
        continue
    bpy.data.objects.remove(ob, do_unlink=True)

# 建楼层父节点 Empty
roots = {}
for label in FLOORS:
    empty = bpy.data.objects.new("FLOOR__" + label, None)
    bpy.context.scene.collection.objects.link(empty)
    roots[label] = empty

new_meshes = 0
for (label, mat_name), g in sorted(groups.items()):
    if not g["faces"]:
        continue
    me = bpy.data.meshes.new(label + "__" + mat_name)
    me.from_pydata(g["verts"], [], g["faces"])
    me.update()
    mat = bpy.data.materials.get(mat_name)
    if mat:
        me.materials.append(mat)
    ob = bpy.data.objects.new(label + "__" + mat_name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = roots[label]
    new_meshes += 1

for col in list(bpy.data.collections):
    bpy.data.collections.remove(col)

bpy.ops.export_scene.gltf(
    filepath=OUT,
    export_format="GLB",
    export_apply=True,
    export_yup=True,
    export_cameras=False,
    export_lights=False,
    export_materials="EXPORT",
)
print("OPTIMIZE_OK src_meshes=%d merged_meshes=%d floors=%s out=%.2fMB" % (
    src_count, new_meshes, dict(floor_counts), os.path.getsize(OUT) / 1024 / 1024))
