"""Shared Blender mesh, material, and geometry helpers for Hikari."""

import math
import os
import bpy
import bmesh
from mathutils import Vector, Matrix


def clear_scene():
    """Start from a completely clean empty Blender scene without touching user config."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in (bpy.data.meshes, bpy.data.armatures, bpy.data.materials, bpy.data.images, bpy.data.lights, bpy.data.cameras, bpy.data.worlds):
        for item in list(col):
            col.remove(item)


def set_smooth(obj):
    """Mark all polygons smooth."""
    if obj and obj.type == "MESH":
        for p in obj.data.polygons:
            p.use_smooth = True


def create_mesh_object(name, bm, material=None):
    """Convert a BMesh into a linked Blender object and free the BMesh."""
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if material is not None:
        obj.data.materials.append(material)
    set_smooth(obj)
    return obj


def load_image_cached(path):
    """Load an image into bpy.data.images, reusing if already loaded."""
    abs_path = os.path.abspath(path)
    for img in bpy.data.images:
        if os.path.abspath(bpy.path.abspath(img.filepath)) == abs_path:
            return img
    img = bpy.data.images.load(abs_path)
    img.colorspace_settings.name = "sRGB"
    return img


def make_material(name, tex_path, roughness=0.82, metallic=0.0, double_sided=False, alpha_clip=False):
    """Create a clean glTF-compatible Principled BSDF material with soft anime shading."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    mat.use_backface_culling = not double_sided
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.12 if metallic == 0.0 else 0.55

    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = load_image_cached(tex_path)
    tex.extension = "EXTEND"
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if alpha_clip:
        nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def create_all_materials(tex_dir):
    """Create all materials for Hikari matching exact reference colors and MToon mapping."""
    return {
        "face_skin": make_material("Mat_FaceSkin", os.path.join(tex_dir, "face_skin.png"), roughness=0.85),
        "body_skin": make_material("Mat_BodySkin", os.path.join(tex_dir, "body_skin.png"), roughness=0.85),
        "ear_skin": make_material("Mat_EarSkin", os.path.join(tex_dir, "ear_skin.png"), roughness=0.85),
        "iris_amber": make_material("Mat_IrisAmber", os.path.join(tex_dir, "iris_amber.png"), roughness=0.25),
        "sclera": make_material("Mat_Sclera", os.path.join(tex_dir, "sclera.png"), roughness=0.45),
        "lash_dark": make_material("Mat_LashDark", os.path.join(tex_dir, "lash_dark.png"), roughness=0.70, double_sided=True),
        "brow_green": make_material("Mat_BrowGreen", os.path.join(tex_dir, "brow_green.png"), roughness=0.75, double_sided=True),
        "mouth_inner": make_material("Mat_MouthInner", os.path.join(tex_dir, "mouth_inner.png"), roughness=0.90),
        "hair_olive": make_material("Mat_HairOlive", os.path.join(tex_dir, "hair_olive.png"), roughness=0.68, double_sided=True),
        "cloak_cream": make_material("Mat_CloakCream", os.path.join(tex_dir, "cloak_cream.png"), roughness=0.82, double_sided=True),
        "cloak_plain": make_material("Mat_CloakPlain", os.path.join(tex_dir, "cloak_plain.png"), roughness=0.82, double_sided=True),
        "shirt_black": make_material("Mat_ShirtBlack", os.path.join(tex_dir, "shirt_black.png"), roughness=0.80, double_sided=True),
        "skirt_pleated": make_material("Mat_SkirtPleated", os.path.join(tex_dir, "skirt_pleated.png"), roughness=0.80, double_sided=True),
        "stockings": make_material("Mat_Stockings", os.path.join(tex_dir, "stockings_black.png"), roughness=0.78),
        "leather_brown": make_material("Mat_LeatherBrown", os.path.join(tex_dir, "leather_brown.png"), roughness=0.62, double_sided=True),
        "sole_dark": make_material("Mat_SoleDark", os.path.join(tex_dir, "sole_dark.png"), roughness=0.85),
        "gloves": make_material("Mat_Gloves", os.path.join(tex_dir, "gloves_dark.png"), roughness=0.72),
        "gold": make_material("Mat_Gold", os.path.join(tex_dir, "gold_muted.png"), roughness=0.35, metallic=0.75),
    }


def add_lofted_tube(bm, uv_layer, rings_data, closed_ring=True, cap_start=False, cap_end=False, mat_index=0):
    """Loft a sequence of rings [(verts, v_coord), ...] where each ring has equal vertex count.
    Assigns clean cylindrical UVs (u around ring, v along rings).
    """
    n_rings = len(rings_data)
    if n_rings < 2:
        return []
    n_seg = len(rings_data[0][0])
    faces = []

    for j in range(n_rings - 1):
        r0, v0 = rings_data[j]
        r1, v1 = rings_data[j + 1]
        count = n_seg if closed_ring else (n_seg - 1)
        for i in range(count):
            inext = (i + 1) % n_seg
            u0 = i / float(n_seg if closed_ring else max(1, n_seg - 1))
            u1 = (i + 1) / float(n_seg if closed_ring else max(1, n_seg - 1))
            f = bm.faces.new((r0[i], r0[inext], r1[inext], r1[i]))
            f.material_index = mat_index
            f.smooth = True
            f.loops[0][uv_layer].uv = (u0, v0)
            f.loops[1][uv_layer].uv = (u1, v0)
            f.loops[2][uv_layer].uv = (u1, v1)
            f.loops[3][uv_layer].uv = (u0, v1)
            faces.append(f)

    if cap_start and closed_ring:
        r0, v0 = rings_data[0]
        c = sum((v.co for v in r0), Vector()) / float(n_seg)
        vc = bm.verts.new(c)
        for i in range(n_seg):
            inext = (i + 1) % n_seg
            f = bm.faces.new((r0[inext], r0[i], vc))
            f.material_index = mat_index
            f.smooth = True
            for lp in f.loops:
                lp[uv_layer].uv = (0.5, v0)
            faces.append(f)

    if cap_end and closed_ring:
        rn, vn = rings_data[-1]
        c = sum((v.co for v in rn), Vector()) / float(n_seg)
        vc = bm.verts.new(c)
        for i in range(n_seg):
            inext = (i + 1) % n_seg
            f = bm.faces.new((rn[i], rn[inext], vc))
            f.material_index = mat_index
            f.smooth = True
            for lp in f.loops:
                lp[uv_layer].uv = (0.5, vn)
            faces.append(f)

    return faces


def build_hair_strand(bm, uv_layer, pts, widths, thicknesses, mat_index=0, ridge=0.4):
    """Build a sculpted 3D faceted-diamond anime hair lock along 3D curve `pts`.
    6-vertex cross section (front-ridge, front-left, back-left, back-ridge, back-right, front-right)
    tapering cleanly to a sharp tip at pts[-1].
    v=1 at root (pts[0]), v=0 at tip (pts[-1]) to match hair_olive.png.
    """
    n = len(pts)
    if n < 2:
        return

    rings = []
    head_center = Vector((0.0, 0.005, 1.44))

    for i in range(n):
        p = Vector(pts[i])
        if i == 0:
            tang = (Vector(pts[1]) - p).normalized()
        elif i == n - 1:
            tang = (p - Vector(pts[n - 2])).normalized()
        else:
            tang = (Vector(pts[i + 1]) - Vector(pts[i - 1])).normalized()

        out_dir = (p - head_center)
        if out_dir.length < 1e-4:
            out_dir = Vector((0.0, -1.0, 0.0))
        out_dir.normalize()

        # Make side_dir perpendicular to tang and out_dir
        side_dir = tang.cross(out_dir)
        if side_dir.length < 1e-4:
            side_dir = tang.cross(Vector((0.0, 1.0, 0.0)))
        side_dir.normalize()
        out_dir = side_dir.cross(tang).normalized()

        w = widths[i]
        th = thicknesses[i]
        v_uv = 1.0 - (i / float(n - 1))

        if i == n - 1 and w < 0.002:
            # Sharp tip single vertex
            v_tip = bm.verts.new(p)
            rings.append(([v_tip], v_uv))
        else:
            # 6-sided diamond cross-section for crisp anime strand volume
            offsets = [
                out_dir * (th * (1.0 + ridge)),              # 0: outer center ridge
                side_dir * w + out_dir * (th * 0.25),         # 1: side +
                side_dir * (w * 0.65) - out_dir * (th * 0.7), # 2: inner +
                -out_dir * (th * 0.85),                       # 3: inner center
                -side_dir * (w * 0.65) - out_dir * (th * 0.7),# 4: inner -
                -side_dir * w + out_dir * (th * 0.25),        # 5: side -
            ]
            ring_verts = [bm.verts.new(p + off) for off in offsets]
            rings.append((ring_verts, v_uv))

    # Connect rings
    for i in range(len(rings) - 1):
        ra, va = rings[i]
        rb, vb = rings[i + 1]
        if len(rb) == 1:
            tip = rb[0]
            for k in range(len(ra)):
                kn = (k + 1) % len(ra)
                f = bm.faces.new((ra[k], ra[kn], tip))
                f.material_index = mat_index
                f.smooth = True
                f.loops[0][uv_layer].uv = (k / 6.0, va)
                f.loops[1][uv_layer].uv = ((k + 1) / 6.0, va)
                f.loops[2][uv_layer].uv = (0.5, vb)
        else:
            for k in range(len(ra)):
                kn = (k + 1) % len(ra)
                f = bm.faces.new((ra[k], ra[kn], rb[kn], rb[k]))
                f.material_index = mat_index
                f.smooth = True
                u0, u1 = k / 6.0, (k + 1) / 6.0
                f.loops[0][uv_layer].uv = (u0, va)
                f.loops[1][uv_layer].uv = (u1, va)
                f.loops[2][uv_layer].uv = (u1, vb)
                f.loops[3][uv_layer].uv = (u0, vb)

    # Cap root
    r0, v0 = rings[0]
    if len(r0) >= 3:
        f = bm.faces.new(tuple(reversed(r0)))
        f.material_index = mat_index
        f.smooth = True
        for lp in f.loops:
            lp[uv_layer].uv = (0.5, v0)
