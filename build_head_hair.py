"""Build Hikari's anime head, elf ears, eyes, lashes, eyebrows, mouth, shape keys, and layered messy bob hair."""

import math
import os
import bpy
import bmesh
from mathutils import Vector


def create_anime_material(name, tex_path, roughness=0.78, metallic=0.0, double_sided=False):
    """Create clean Principled shader material for Blender preview and glTF export."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    if hasattr(mat, "use_backface_culling"):
        mat.use_backface_culling = not double_sided
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.12

    if tex_path and os.path.exists(tex_path):
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(tex_path, check_existing=True)
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _smooth_step(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def build_head_and_face(tex_dir):
    """Build the anime Head mesh with recessed eye sockets, nose, mouth pocket, elf ears,
    eyes, 3D eyelashes, eyebrows, and complete VRM facial shape keys.
    Returns (head_obj, eye_L, eye_R, materials_dict).
    """
    mat_skin = create_anime_material("Mat_Skin", os.path.join(tex_dir, "tex_skin.png"), roughness=0.84)
    mat_eye = create_anime_material("Mat_Eye", os.path.join(tex_dir, "tex_eye.png"), roughness=0.25)
    mat_brow = create_anime_material("Mat_Brow", os.path.join(tex_dir, "tex_hair.png"), roughness=0.75)

    # ------------------------------------------------------------------
    # 1. HEAD SKULL & FACE (high-res smooth anime head grid)
    # ------------------------------------------------------------------
    head_mesh = bpy.data.meshes.new("HeadMesh")
    head_obj = bpy.data.objects.new("Head", head_mesh)
    bpy.context.collection.objects.link(head_obj)

    head_obj.data.materials.append(mat_skin)   # slot 0
    head_obj.data.materials.append(mat_eye)    # slot 1 (lashes, crease, mouth interior)
    head_obj.data.materials.append(mat_brow)   # slot 2 (eyebrows)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    z_center = 1.442
    n_rings = 34
    n_segs = 48

    rings = []
    for ir in range(n_rings + 1):
        v_t = ir / float(n_rings)
        phi = -math.pi * 0.5 + v_t * math.pi
        cos_p = math.cos(phi)
        sin_p = math.sin(phi)

        rx_base = 0.088
        ry_base = 0.095
        rz_base = 0.116

        if sin_p < 0.0:
            low_t = -sin_p
            taper = 1.0 - 0.44 * (low_t ** 1.38)
            rx = rx_base * taper
            ry = ry_base * (1.0 - 0.36 * (low_t ** 1.32))
        else:
            rx = rx_base * (1.0 + 0.04 * math.sin(sin_p * math.pi))
            ry = ry_base * (1.0 + 0.03 * math.sin(sin_p * math.pi))

        z = z_center + rz_base * sin_p

        ring_verts = []
        for iseg in range(n_segs):
            theta = (iseg / float(n_segs)) * 2.0 * math.pi
            sx = math.sin(theta)
            sy = -math.cos(theta)

            x = rx * cos_p * sx
            y = ry * cos_p * sy

            if sy <= 0.0:
                front_w = (-sy) ** 1.2
                # Soft anime cheek contour & chin forward point
                y += 0.007 * front_w * (1.0 - abs(sin_p))
                if sin_p < -0.22:
                    chin_f = _smooth_step((-sin_p - 0.22) / 0.78)
                    y -= 0.011 * front_w * chin_f
                    x *= 1.0 - 0.18 * chin_f * front_w

                # Cute small anime nose protrusion at z=1.384, x=0
                dz_nose = (z - 1.384) / 0.015
                dx_nose = x / 0.011
                r2_nose = dx_nose * dx_nose + dz_nose * dz_nose
                if r2_nose < 1.0 and sy < -0.6:
                    bump = (1.0 - r2_nose) ** 1.6
                    y -= 0.0105 * bump

                # Cleanly recessed almond eye sockets so the eyeballs sit INSIDE the face cleanly!
                for side in (-1.0, 1.0):
                    dx_eye = (x - side * 0.036) / 0.0225
                    dz_eye = (z - 1.414) / 0.0185
                    r2_eye = dx_eye * dx_eye + dz_eye * dz_eye
                    if r2_eye < 1.0 and sy < -0.45:
                        recess = _smooth_step(1.0 - r2_eye)
                        y += 0.022 * recess

            # Tuck skull underside cleanly above neck join
            if sin_p < -0.78 and sy > -0.1:
                z += 0.014 * ((-sin_p - 0.78) / 0.22) * ((sy + 0.1) / 1.1)

            v = bm.verts.new((x, y, z))
            ring_verts.append(v)
        rings.append(ring_verts)

    for ir in range(n_rings):
        for iseg in range(n_segs):
            inext = (iseg + 1) % n_segs
            f = bm.faces.new((
                rings[ir][iseg],
                rings[ir][inext],
                rings[ir + 1][inext],
                rings[ir + 1][iseg],
            ))
            f.material_index = 0
            f.smooth = True

    for pole_ring, rev in ((rings[0], True), (rings[-1], False)):
        cx = sum(v.co.x for v in pole_ring) / len(pole_ring)
        cy = sum(v.co.y for v in pole_ring) / len(pole_ring)
        cz = sum(v.co.z for v in pole_ring) / len(pole_ring)
        vp = bm.verts.new((cx, cy, cz))
        for iseg in range(n_segs):
            inext = (iseg + 1) % n_segs
            verts_p = (pole_ring[inext], pole_ring[iseg], vp) if rev else (pole_ring[iseg], pole_ring[inext], vp)
            f = bm.faces.new(verts_p)
            f.material_index = 0
            f.smooth = True

    for f in bm.faces:
        for loop in f.loops:
            co = loop.vert.co
            if co.y < 0.01:
                u = 0.30 + co.x * 2.55
                v = 0.71 + (co.z - 1.404) * 2.05
                loop[uv_layer].uv = (max(0.03, min(0.56, u)), max(0.53, min(0.96, v)))
            else:
                loop[uv_layer].uv = (0.25, 0.25)

    # ------------------------------------------------------------------
    # 2. LONG POINTED ELF EARS (graceful curved blade silhouette)
    # ------------------------------------------------------------------
    def add_elf_ear(side_sign):
        n_len = 10
        n_prof = 14
        ear_rings = []
        for il in range(n_len + 1):
            t = il / float(n_len)
            ex = side_sign * (0.075 + 0.098 * t)
            ey = 0.005 + 0.044 * (t ** 1.15)
            ez = 1.408 + 0.040 * (t ** 1.25) - 0.006 * math.sin(t * math.pi)

            if t < 0.24:
                w_rad = 0.014 + 0.0085 * math.sin((t / 0.24) * math.pi * 0.5)
            else:
                w_rad = 0.0225 * ((1.0 - (t - 0.24) / 0.76) ** 0.78) + 0.001

            thick_rad = max(0.0012, 0.0085 * (1.0 - t * 0.85))
            ring = []
            for ip in range(n_prof):
                ang = (ip / float(n_prof)) * 2.0 * math.pi
                ly = -math.cos(ang) * thick_rad
                lz = math.sin(ang) * w_rad
                if math.cos(ang) > 0.30 and 0.12 < t < 0.84:
                    conc = math.sin((t - 0.12) / 0.72 * math.pi) * (math.cos(ang) - 0.30) / 0.70
                    ly += 0.0052 * conc
                tilt_y = ly * 0.92 - lz * 0.14
                tilt_z = lz * 0.96
                v = bm.verts.new((ex, ey + tilt_y, ez + tilt_z))
                ring.append(v)
            ear_rings.append((t, ring))

        for il in range(n_len):
            _, r0 = ear_rings[il]
            _, r1 = ear_rings[il + 1]
            for ip in range(n_prof):
                ipn = (ip + 1) % n_prof
                verts_e = (r0[ip], r0[ipn], r1[ipn], r1[ip])
                if side_sign < 0:
                    verts_e = (r0[ipn], r0[ip], r1[ip], r1[ipn])
                f = bm.faces.new(verts_e)
                f.material_index = 0
                f.smooth = True
                for loop in f.loops:
                    is_front = loop.vert in [r0[k] for k in (0, 1, n_prof - 1)] or loop.vert in [r1[k] for k in (0, 1, n_prof - 1)]
                    loop[uv_layer].uv = (0.79, 0.76) if is_front else (0.25, 0.25)

        _, last_r = ear_rings[-1]
        vtip = bm.verts.new((side_sign * 0.177, 0.051, 1.451))
        for ip in range(n_prof):
            ipn = (ip + 1) % n_prof
            verts_t = (last_r[ip], last_r[ipn], vtip) if side_sign > 0 else (last_r[ipn], last_r[ip], vtip)
            f = bm.faces.new(verts_t)
            f.material_index = 0
            f.smooth = True
            for loop in f.loops:
                loop[uv_layer].uv = (0.25, 0.25)

    add_elf_ear(1.0)
    add_elf_ear(-1.0)

    # ------------------------------------------------------------------
    # 3. 3D EYELASHES, UPPER LID CREASE, LOWER LASHES, AND EYEBROWS
    # ------------------------------------------------------------------
    def add_3d_ribbon(points_3d, widths, thickness, mat_idx, uv_coord):
        rings_r = []
        n_p = len(points_3d)
        for idx, pt in enumerate(points_3d):
            if idx == 0:
                tang = (points_3d[1] - pt).normalized()
            elif idx == n_p - 1:
                tang = (pt - points_3d[-2]).normalized()
            else:
                tang = (points_3d[idx + 1] - points_3d[idx - 1]).normalized()
            normal_f = Vector((0.0, -1.0, 0.0))
            up_dir = tang.cross(normal_f).normalized()
            if up_dir.length < 1e-5:
                up_dir = Vector((0.0, 0.0, 1.0))
            w = widths[idx] * 0.5
            th = thickness * 0.5
            ring = [
                bm.verts.new(pt + up_dir * w - normal_f * th),
                bm.verts.new(pt - up_dir * w - normal_f * th),
                bm.verts.new(pt - up_dir * w + normal_f * th),
                bm.verts.new(pt + up_dir * w + normal_f * th),
            ]
            rings_r.append(ring)

        for i in range(n_p - 1):
            r0, r1 = rings_r[i], rings_r[i + 1]
            for k in range(4):
                kn = (k + 1) % 4
                f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
                f.material_index = mat_idx
                f.smooth = True
                for loop in f.loops:
                    loop[uv_layer].uv = uv_coord
        for end_ring, flip in ((rings_r[0], True), (rings_r[-1], False)):
            verts_c = (end_ring[3], end_ring[2], end_ring[1], end_ring[0]) if flip else tuple(end_ring)
            f = bm.faces.new(verts_c)
            f.material_index = mat_idx
            for loop in f.loops:
                loop[uv_layer].uv = uv_coord

    for side in (-1.0, 1.0):
        ex = side * 0.036
        # Upper lash arc hugs the front of the eye dome cleanly
        n_pts = 13
        u_pts = []
        u_widths = []
        for i in range(n_pts):
            t = i / float(n_pts - 1)
            ang = math.pi * (0.88 - t * 0.84)
            lx = ex - side * 0.0195 * math.cos(ang)
            if t > 0.85:
                lx += side * 0.0048 * ((t - 0.85) / 0.15)
            lz = 1.414 + 0.0175 * math.sin(ang)
            if t > 0.88:
                lz += 0.0022 * ((t - 0.88) / 0.12)
            # Match curved eye dome front surface
            dx_local = (lx - ex) / 0.021
            ly = -0.0912 + 0.0095 * min(1.3, dx_local * dx_local)
            u_pts.append(Vector((lx, ly, lz)))
            w = 0.0014 + 0.0030 * (math.sin(t * math.pi) ** 0.7)
            if t > 0.88:
                w *= 0.45
            u_widths.append(w)

        add_3d_ribbon(u_pts, u_widths, 0.0026, 1, (0.75, 0.75))

        # Delicate upper eyelid crease line
        c_pts = [Vector((p.x, p.y - 0.0005, p.z + 0.0055)) for p in u_pts[1:-2]]
        add_3d_ribbon(c_pts, [0.00055] * len(c_pts), 0.0012, 1, (0.75, 0.75))

        # Subtle lower lash arc
        l_pts = []
        l_widths = []
        for i in range(7):
            t = i / 6.0
            lx = ex + side * (-0.009 + 0.025 * t)
            lz = 1.397 - 0.0020 * math.sin(t * math.pi)
            dx_local = (lx - ex) / 0.021
            ly = -0.0895 + 0.0095 * min(1.3, dx_local * dx_local)
            l_pts.append(Vector((lx, ly, lz)))
            l_widths.append(0.00075 * (0.4 + 0.6 * math.sin(t * math.pi)))
        add_3d_ribbon(l_pts, l_widths, 0.0016, 1, (0.75, 0.75))

        # Soft green anime eyebrows cleanly in front of forehead
        b_pts = []
        b_widths = []
        for i in range(9):
            t = i / 8.0
            bx = ex + side * (-0.017 + 0.036 * t)
            bz = 1.442 + 0.0040 * math.sin(t * math.pi * 0.85) - 0.0015 * t
            by = -0.0905 + 0.012 * ((bx / 0.065) ** 2)
            b_pts.append(Vector((bx, by, bz)))
            b_widths.append(0.0018 * (1.0 - 0.55 * t) + 0.0006)
        add_3d_ribbon(b_pts, b_widths, 0.0020, 2, (0.95, 0.50))

    # ------------------------------------------------------------------
    # 4. ANIME MOUTH LINE + CONCEALED INNER MOUTH POCKET
    # ------------------------------------------------------------------
    n_m = 9
    lip_top_ring = []
    lip_bot_ring = []
    inner_top_ring = []
    inner_bot_ring = []
    for i in range(n_m):
        t = (i / float(n_m - 1)) * 2.0 - 1.0
        mx = t * 0.0110
        mz_u = 1.3565 + 0.0018 * (t * t)
        mz_l = mz_u - 0.0004
        my = -0.0885 + 0.0045 * (t * t)

        lip_top_ring.append(bm.verts.new((mx, my - 0.0012, mz_u + 0.00045)))
        lip_bot_ring.append(bm.verts.new((mx, my - 0.0012, mz_l - 0.00045)))
        inner_top_ring.append(bm.verts.new((mx * 0.82, my + 0.007, mz_u + 0.0001)))
        inner_bot_ring.append(bm.verts.new((mx * 0.82, my + 0.007, mz_l - 0.0001)))

    for i in range(n_m - 1):
        # Upper inner mouth wall
        f1 = bm.faces.new((lip_top_ring[i], lip_top_ring[i + 1], inner_top_ring[i + 1], inner_top_ring[i]))
        f1.material_index = 1
        for loop in f1.loops:
            loop[uv_layer].uv = (0.62, 0.38)

        # Lower inner wall / tongue tint
        f2 = bm.faces.new((inner_bot_ring[i], inner_bot_ring[i + 1], lip_bot_ring[i + 1], lip_bot_ring[i]))
        f2.material_index = 1
        for loop in f2.loops:
            loop[uv_layer].uv = (0.87, 0.38)

        # Back wall
        f3 = bm.faces.new((inner_top_ring[i], inner_top_ring[i + 1], inner_bot_ring[i + 1], inner_bot_ring[i]))
        f3.material_index = 1
        for loop in f3.loops:
            loop[uv_layer].uv = (0.62, 0.38)

        # Crisp front smile line (collapses to zero height in Basis, separates cleanly when open)
        f4 = bm.faces.new((lip_top_ring[i], lip_bot_ring[i], lip_bot_ring[i + 1], lip_top_ring[i + 1]))
        f4.material_index = 1
        for loop in f4.loops:
            loop[uv_layer].uv = (0.75, 0.75)

    for idx, flip in ((0, True), (n_m - 1, False)):
        quad = (lip_top_ring[idx], inner_top_ring[idx], inner_bot_ring[idx], lip_bot_ring[idx])
        if flip:
            quad = (quad[0], quad[3], quad[2], quad[1])
        fc = bm.faces.new(quad)
        fc.material_index = 1
        for loop in fc.loops:
            loop[uv_layer].uv = (0.62, 0.38)

    bm.to_mesh(head_mesh)
    bm.free()
    head_mesh.update()

    # ------------------------------------------------------------------
    # 5. BUILD EYES (Left/Right curved anime eye domes sitting cleanly inside sockets)
    # ------------------------------------------------------------------
    def create_eye_obj(name, side_sign):
        emesh = bpy.data.meshes.new(name + "Mesh")
        eobj = bpy.data.objects.new(name, emesh)
        bpy.context.collection.objects.link(eobj)
        eobj.data.materials.append(mat_eye)

        ebm = bmesh.new()
        euv = ebm.loops.layers.uv.new("UVMap")

        ex = side_sign * 0.036
        ey = -0.0750
        ez = 1.412

        nu, nv = 18, 18
        grid = []
        for iv in range(nv + 1):
            vt = iv / float(nv)
            lat = (vt - 0.5) * math.pi * 0.86
            row = []
            for iu in range(nu + 1):
                ut = iu / float(nu)
                lon = (ut - 0.5) * math.pi * 0.90
                x = ex + 0.0205 * math.cos(lat) * math.sin(lon)
                y = ey - 0.0160 * math.cos(lat) * math.cos(lon)
                z = ez + 0.0175 * math.sin(lat)
                v = ebm.verts.new((x, y, z))
                row.append((v, ut, vt))
            grid.append(row)

        for iv in range(nv):
            for iu in range(nu):
                v00, u00, w00 = grid[iv][iu]
                v10, u10, w10 = grid[iv][iu + 1]
                v11, u11, w11 = grid[iv + 1][iu + 1]
                v01, u01, w01 = grid[iv + 1][iu]
                f = ebm.faces.new((v00, v10, v11, v01))
                f.material_index = 0
                f.smooth = True
                for loop, (lu, lw) in zip(f.loops, ((u00, w00), (u10, w10), (u11, w11), (u01, w01))):
                    loop[euv].uv = (0.02 + lu * 0.46, 0.08 + lw * 0.84)

        ebm.to_mesh(emesh)
        ebm.free()
        return eobj

    eye_L = create_eye_obj("Eye_L", 1.0)
    eye_R = create_eye_obj("Eye_R", -1.0)

    # ------------------------------------------------------------------
    # 6. SHAPE KEYS (WITH VALUE INITIALIZED TO 0.0!)
    # ------------------------------------------------------------------
    verts = head_mesh.vertices
    mat_by_vert = {}
    for p in head_mesh.polygons:
        for vi in p.vertices:
            mat_by_vert.setdefault(vi, set()).add(p.material_index)

    def is_lash(v):
        return 1 in mat_by_vert.get(v.index, ()) and v.co.z > 1.385

    def is_brow(v):
        return 2 in mat_by_vert.get(v.index, ())

    def is_mouth(v):
        return 1 in mat_by_vert.get(v.index, ()) and v.co.z <= 1.372

    head_obj.shape_key_add(name="Basis", from_mix=False)

    def add_head_sk(name, fn):
        sk = head_obj.shape_key_add(name=name, from_mix=False)
        sk.value = 0.0  # CRITICAL: Blender 5.x defaults new shape keys to 1.0 otherwise!
        for i, v in enumerate(verts):
            sk.data[i].co = fn(v, verts[i].co.copy())
        return sk

    def blink_transform(v, co, do_L=True, do_R=True):
        side_ok = (co.x > 0 and do_L) or (co.x < 0 and do_R)
        if not side_ok:
            return co
        if is_lash(v) and co.z > 1.400:
            ex = 0.036 if co.x > 0 else -0.036
            t_x = min(1.0, abs(co.x - ex) / 0.022)
            target_z = 1.4005 - 0.0022 * (1.0 - t_x * t_x)
            co.z = (target_z + 0.003) if co.z > 1.425 else target_z
        return co

    add_head_sk("Blink", lambda v, co: blink_transform(v, co, True, True))
    add_head_sk("Blink_L", lambda v, co: blink_transform(v, co, True, False))
    add_head_sk("Blink_R", lambda v, co: blink_transform(v, co, False, True))

    def joy_transform(v, co):
        if is_lash(v) and co.z > 1.400:
            ex = 0.036 if co.x > 0 else -0.036
            dx = min(1.0, abs(co.x - ex) / 0.022)
            co.z = 1.406 + 0.0085 * (1.0 - dx * dx)
        if is_brow(v):
            co.z += 0.005
        if is_mouth(v):
            tx = min(1.0, abs(co.x) / 0.0115)
            if co.z >= 1.3563:
                co.z += 0.0020 + 0.0020 * (tx * tx)
            else:
                co.z -= 0.0110 * max(0.20, 1.0 - 0.65 * tx * tx)
            co.x *= 1.15
        return co

    add_head_sk("Joy", joy_transform)

    def fun_transform(v, co):
        if is_brow(v):
            co.z += 0.004
        if is_mouth(v):
            tx = min(1.0, abs(co.x) / 0.0115)
            if co.z >= 1.3563:
                co.z += 0.0018 * (tx * tx)
            else:
                co.z -= 0.0065 * (1.0 - 0.5 * tx * tx)
            co.x *= 1.10
        return co

    add_head_sk("Fun", fun_transform)

    def angry_transform(v, co):
        if is_brow(v):
            inner_t = max(0.0, min(1.0, 1.0 - (abs(co.x) - 0.016) / 0.035))
            co.z -= 0.0085 * inner_t - 0.002 * (1.0 - inner_t)
        if is_lash(v) and co.z > 1.402:
            inner_t = max(0.0, 1.0 - (abs(co.x) - 0.016) / 0.035)
            co.z -= 0.005 * inner_t
        if is_mouth(v):
            tx = min(1.0, abs(co.x) / 0.0115)
            co.z -= 0.003 * (tx * tx)
            co.x *= 0.85
        return co

    add_head_sk("Angry", angry_transform)

    def sorrow_transform(v, co):
        if is_brow(v):
            inner_t = max(0.0, min(1.0, 1.0 - (abs(co.x) - 0.016) / 0.035))
            co.z += 0.0055 * inner_t - 0.0045 * (1.0 - inner_t)
        if is_lash(v) and co.z > 1.402:
            outer_t = max(0.0, min(1.0, (abs(co.x) - 0.024) / 0.032))
            co.z -= 0.004 * outer_t
        if is_mouth(v):
            tx = min(1.0, abs(co.x) / 0.0115)
            co.z -= 0.0032 * (tx * tx) + 0.001
            co.x *= 0.78
        return co

    add_head_sk("Sorrow", sorrow_transform)

    def shy_transform(v, co):
        if is_brow(v):
            inner_t = max(0.0, min(1.0, 1.0 - (abs(co.x) - 0.016) / 0.035))
            co.z += 0.003 * inner_t - 0.002
        if is_lash(v) and co.z > 1.402:
            co.z -= 0.0045
        if is_mouth(v):
            co.x *= 0.65
            if co.z < 1.3563:
                co.z -= 0.0035 * max(0.0, 1.0 - (abs(co.x) / 0.008) ** 2)
        return co

    add_head_sk("Shy", shy_transform)

    def vowel_transform(v, co, width_scale, drop_z, upper_lift=0.0012):
        if is_mouth(v):
            tx = min(1.0, abs(co.x) / 0.0115)
            co.x *= width_scale
            if co.z >= 1.3563:
                co.z += upper_lift * (1.0 - 0.5 * tx * tx)
            else:
                co.z -= drop_z * max(0.15, 1.0 - 0.72 * tx * tx)
        return co

    add_head_sk("A", lambda v, co: vowel_transform(v, co, 0.92, 0.0140, 0.0018))
    add_head_sk("I", lambda v, co: vowel_transform(v, co, 1.22, 0.0055, 0.0016))
    add_head_sk("U", lambda v, co: vowel_transform(v, co, 0.55, 0.0075, 0.0008))
    add_head_sk("E", lambda v, co: vowel_transform(v, co, 1.10, 0.0090, 0.0015))
    add_head_sk("O", lambda v, co: vowel_transform(v, co, 0.72, 0.0120, 0.0014))

    for eye_obj in (eye_L, eye_R):
        eye_obj.shape_key_add(name="Basis", from_mix=False)
        for sk_name in ("Blink", "Blink_L", "Blink_R", "Joy"):
            sk = eye_obj.shape_key_add(name=sk_name, from_mix=False)
            sk.value = 0.0
            do_hide = (
                sk_name in ("Blink", "Joy")
                or (sk_name == "Blink_L" and eye_obj == eye_L)
                or (sk_name == "Blink_R" and eye_obj == eye_R)
            )
            for i, v in enumerate(eye_obj.data.vertices):
                co = v.co.copy()
                if do_hide:
                    co.y += 0.015
                    co.z = 1.402 + (co.z - 1.402) * 0.12
                sk.data[i].co = co

    return head_obj, eye_L, eye_R, {"skin": mat_skin, "eye": mat_eye, "brow": mat_brow}


def _add_hair_strand(bm, uv_layer, ctrl_pts, widths, thicknesses, n_sides=6):
    """Create a 3D tapered curved hair lock along Catmull-Rom-interpolated ctrl_pts."""
    pts = [Vector(p) for p in ctrl_pts]
    dense_pts = []
    steps_per_seg = 4
    n = len(pts)
    for i in range(n - 1):
        p0 = pts[max(0, i - 1)]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[min(n - 1, i + 2)]
        for s in range(steps_per_seg):
            t = s / float(steps_per_seg)
            t2, t3 = t * t, t * t * t
            pos = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            dense_pts.append((pos, (i + t) / float(n - 1)))
    dense_pts.append((pts[-1], 1.0))

    rings = []
    m = len(dense_pts)
    for idx, (pos, gt) in enumerate(dense_pts):
        if idx == 0:
            tang = (dense_pts[1][0] - pos).normalized()
        elif idx == m - 1:
            tang = (pos - dense_pts[-2][0]).normalized()
        else:
            tang = (dense_pts[idx + 1][0] - dense_pts[idx - 1][0]).normalized()

        radial = Vector((pos.x, pos.y, (pos.z - 1.442) * 0.45))
        if radial.length < 1e-4:
            radial = Vector((0.0, -1.0, 0.0))
        radial.normalize()

        side_dir = tang.cross(radial)
        if side_dir.length < 1e-4:
            side_dir = Vector((1.0, 0.0, 0.0))
        side_dir.normalize()
        out_dir = side_dir.cross(tang).normalized()

        w_root, w_mid, w_tip = widths
        th_root, th_mid, th_tip = thicknesses
        if gt < 0.5:
            lt = gt / 0.5
            w = w_root * (1.0 - lt) + w_mid * lt
            th = th_root * (1.0 - lt) + th_mid * lt
        else:
            lt = (gt - 0.5) / 0.5
            w = w_mid * (1.0 - lt) + w_tip * lt
            th = th_mid * (1.0 - lt) + th_tip * lt
        if gt > 0.80:
            tip_t = (gt - 0.80) / 0.20
            scale_t = max(0.06, 1.0 - tip_t * 0.94)
            w *= scale_t
            th *= scale_t

        ring = []
        for k in range(n_sides):
            ang = (k / float(n_sides)) * 2.0 * math.pi
            offset = side_dir * (math.cos(ang) * w * 0.5) + out_dir * (math.sin(ang) * th * 0.5)
            v = bm.verts.new(pos + offset)
            ring.append((v, k / float(n_sides), 1.0 - gt))
        rings.append(ring)

    for i in range(m - 1):
        r0, r1 = rings[i], rings[i + 1]
        for k in range(n_sides):
            kn = (k + 1) % n_sides
            v00, u00, v_00 = r0[k]
            v01, u01, v_01 = r0[kn]
            v11, u11, v_11 = r1[kn]
            v10, u10, v_10 = r1[k]
            f = bm.faces.new((v00, v01, v11, v10))
            f.material_index = 0
            f.smooth = True
            for loop, (lu, lv) in zip(f.loops, ((u00, v_00), (u01, v_01), (u11, v_11), (u10, v_10))):
                loop[uv_layer].uv = (0.04 + lu * 0.82, max(0.02, min(0.98, lv)))

    tip_pos = dense_pts[-1][0] + (dense_pts[-1][0] - dense_pts[-2][0]).normalized() * 0.005
    vtip = bm.verts.new(tip_pos)
    last_r = rings[-1]
    for k in range(n_sides):
        kn = (k + 1) % n_sides
        f = bm.faces.new((last_r[k][0], last_r[kn][0], vtip))
        f.material_index = 0
        f.smooth = True
        for loop in f.loops:
            loop[uv_layer].uv = (0.45, 0.02)

    first_r = rings[0]
    fcap = bm.faces.new(tuple(r[0] for r in reversed(first_r)))
    fcap.material_index = 0
    for loop in fcap.loops:
        loop[uv_layer].uv = (0.45, 0.98)


def build_hair(tex_dir):
    """Build Hikari's messy olive/sage-green layered anime bob hairstyle + ahoge."""
    mat_hair = create_anime_material("Mat_Hair", os.path.join(tex_dir, "tex_hair.png"), roughness=0.72, double_sided=True)
    hair_mesh = bpy.data.meshes.new("HairMesh")
    hair_obj = bpy.data.objects.new("Hair", hair_mesh)
    bpy.context.collection.objects.link(hair_obj)
    hair_obj.data.materials.append(mat_hair)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # 1. Soft rounded inner scalp cap (wider rounded dome so silhouette isn't pointy)
    n_rings, n_segs = 14, 28
    cap_rings = []
    for ir in range(n_rings + 1):
        vt = ir / float(n_rings)
        phi = -0.15 + vt * (math.pi * 0.65)
        ring = []
        for iseg in range(n_segs):
            theta = (iseg / float(n_segs)) * 2.0 * math.pi
            sx, sy = math.sin(theta), -math.cos(theta)
            z_lift = 0.044 * max(0.0, -sy) ** 1.2 * (1.0 - vt)
            rx = 0.097 * math.cos(phi)
            ry = 0.104 * math.cos(phi)
            z = 1.448 + 0.114 * math.sin(phi) + z_lift
            if sy > 0.2 and vt < 0.35:
                z -= 0.032 * (0.35 - vt) / 0.35 * sy
            v = bm.verts.new((rx * sx, ry * sy, z))
            ring.append((v, iseg / float(n_segs), vt))
        cap_rings.append(ring)

    for ir in range(n_rings):
        for iseg in range(n_segs):
            inext = (iseg + 1) % n_segs
            v00, u00, w00 = cap_rings[ir][iseg]
            v01, u01, w01 = cap_rings[ir][inext]
            v11, u11, w11 = cap_rings[ir + 1][inext]
            v10, u10, w10 = cap_rings[ir + 1][iseg]
            f = bm.faces.new((v00, v01, v11, v10))
            f.material_index = 0
            f.smooth = True
            for loop, (lu, lv) in zip(f.loops, ((u00, w00), (u01, w01), (u11, w11), (u10, w10))):
                loop[uv_layer].uv = (0.05 + lu * 0.80, 0.15 + lv * 0.80)

    # 2. Front Bangs (fluffy soft rounded crown curve, wispy asymmetric points)
    front_strands = [
        ([(0.005, -0.022, 1.564), (0.010, -0.078, 1.542), (0.008, -0.104, 1.476), (0.004, -0.105, 1.425)],
         (0.024, 0.020, 0.005), (0.015, 0.011, 0.005)),
        ([(-0.005, -0.022, 1.564), (-0.012, -0.078, 1.540), (-0.013, -0.104, 1.472), (-0.009, -0.104, 1.422)],
         (0.024, 0.020, 0.005), (0.015, 0.011, 0.005)),
        ([(0.018, -0.018, 1.562), (0.036, -0.074, 1.538), (0.034, -0.101, 1.468), (0.028, -0.102, 1.424)],
         (0.028, 0.023, 0.006), (0.015, 0.011, 0.005)),
        ([(-0.018, -0.018, 1.562), (-0.038, -0.074, 1.538), (-0.036, -0.100, 1.466), (-0.029, -0.101, 1.422)],
         (0.028, 0.023, 0.006), (0.015, 0.011, 0.005)),
        ([(0.030, -0.010, 1.558), (0.062, -0.062, 1.526), (0.072, -0.088, 1.448), (0.066, -0.092, 1.384)],
         (0.034, 0.026, 0.007), (0.017, 0.012, 0.005)),
        ([(-0.030, -0.010, 1.558), (-0.062, -0.062, 1.526), (-0.072, -0.088, 1.448), (-0.066, -0.092, 1.382)],
         (0.034, 0.026, 0.007), (0.017, 0.012, 0.005)),
        ([(0.000, -0.028, 1.561), (-0.002, -0.084, 1.534), (0.002, -0.107, 1.466), (0.008, -0.107, 1.430)],
         (0.016, 0.013, 0.004), (0.011, 0.008, 0.004)),
    ]
    for pts, ws, ths in front_strands:
        _add_hair_strand(bm, uv_layer, pts, ws, ths)

    # 3. Side Locks & Cheek Framing (curved inward around chin with flared tips, leaving elf ears exposed!)
    for side in (-1.0, 1.0):
        # Forward cheek lock hugging jawline with soft outward-flicking tip
        _add_hair_strand(
            bm, uv_layer,
            [
                (side * 0.038, -0.002, 1.554),
                (side * 0.088, -0.042, 1.506),
                (side * 0.095, -0.060, 1.412),
                (side * 0.080, -0.056, 1.345),
                (side * 0.090, -0.050, 1.308),
            ],
            (0.040, 0.032, 0.007), (0.020, 0.015, 0.006),
        )
        # Inner cheek wisp
        _add_hair_strand(
            bm, uv_layer,
            [
                (side * 0.046, -0.014, 1.546),
                (side * 0.090, -0.054, 1.486),
                (side * 0.090, -0.064, 1.398),
                (side * 0.072, -0.058, 1.334),
            ],
            (0.028, 0.022, 0.006), (0.015, 0.011, 0.005),
        )
        # Upper-ear messy flick above ear root
        _add_hair_strand(
            bm, uv_layer,
            [
                (side * 0.036, 0.014, 1.555),
                (side * 0.092, 0.004, 1.512),
                (side * 0.108, -0.006, 1.454),
                (side * 0.125, 0.004, 1.434),
            ],
            (0.034, 0.026, 0.006), (0.017, 0.012, 0.005),
        )
        # Behind-ear lower jaw lock
        _add_hair_strand(
            bm, uv_layer,
            [
                (side * 0.040, 0.026, 1.550),
                (side * 0.095, 0.032, 1.494),
                (side * 0.096, 0.026, 1.392),
                (side * 0.106, 0.020, 1.326),
            ],
            (0.040, 0.032, 0.008), (0.018, 0.014, 0.006),
        )
        # Short spiky flare below ear
        _add_hair_strand(
            bm, uv_layer,
            [
                (side * 0.048, 0.012, 1.536),
                (side * 0.100, 0.018, 1.472),
                (side * 0.108, 0.014, 1.384),
                (side * 0.124, 0.018, 1.354),
            ],
            (0.028, 0.022, 0.006), (0.015, 0.011, 0.005),
        )

    # 4. Back Messy Layered Bob (2 tiers)
    n_back_main = 11
    for i in range(n_back_main):
        t = i / float(n_back_main - 1)
        ang = math.pi * (0.66 + t * 0.68)
        sx = math.sin(ang)
        sy = -math.cos(ang)
        flare = 0.014 if (i % 2 == 0) else 0.005
        drop_z = 1.300 if (i % 3 == 0) else (1.320 if i % 2 == 0 else 1.338)
        pts = [
            (0.026 * sx, 0.016 + 0.026 * sy, 1.558),
            (0.094 * sx, 0.098 * sy, 1.504),
            (0.098 * sx, 0.104 * sy, 1.402),
            ((0.098 + flare) * sx, (0.104 + flare) * sy, drop_z),
        ]
        _add_hair_strand(bm, uv_layer, pts, (0.044, 0.036, 0.008), (0.020, 0.016, 0.006))

    n_back_upper = 9
    for i in range(n_back_upper):
        t = i / float(n_back_upper - 1)
        ang = math.pi * (0.60 + t * 0.80)
        sx = math.sin(ang)
        sy = -math.cos(ang)
        flare = 0.018 if (i % 2 == 1) else 0.008
        drop_z = 1.350 + 0.018 * ((i % 3) - 1)
        pts = [
            (0.022 * sx, 0.012 + 0.022 * sy, 1.564),
            (0.100 * sx, 0.104 * sy, 1.512),
            (0.108 * sx, 0.114 * sy, 1.418),
            ((0.108 + flare) * sx, (0.114 + flare) * sy, drop_z),
        ]
        _add_hair_strand(bm, uv_layer, pts, (0.038, 0.030, 0.007), (0.017, 0.013, 0.005))

    # 5. Signature Curved Ahoge
    _add_hair_strand(
        bm, uv_layer,
        [
            (0.002, 0.012, 1.560),
            (0.012, 0.008, 1.596),
            (0.036, 0.012, 1.622),
            (0.068, 0.018, 1.610),
            (0.082, 0.022, 1.588),
        ],
        (0.014, 0.012, 0.003), (0.009, 0.008, 0.003),
    )

    bm.to_mesh(hair_mesh)
    bm.free()
    hair_mesh.update()
    return hair_obj, {"hair": mat_hair}


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    base_dir = os.path.dirname(os.path.abspath(__file__))
    tex_dir = os.path.join(base_dir, "textures")
    head_obj, eye_L, eye_R, _ = build_head_and_face(tex_dir)
    hair_obj, _ = build_hair(tex_dir)

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in [e.identifier for e in scene.render.bl_rna.properties["engine"].enum_items] else "CYCLES"
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512

    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.88, 0.87, 0.85, 1.0)
        bg.inputs["Strength"].default_value = 1.1

    # Soft studio key + fill sun light without harsh cast shadow acne on face
    light_data = bpy.data.lights.new("KeyLight", type="SUN")
    light_data.energy = 1.8
    light_data.use_shadow = False
    light_obj = bpy.data.objects.new("KeyLight", light_data)
    bpy.context.collection.objects.link(light_obj)
    light_obj.rotation_euler = (math.radians(55), 0.0, math.radians(25))

    cam_data = bpy.data.cameras.new("Cam")
    cam_data.lens = 65
    cam_obj = bpy.data.objects.new("Cam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    scratch = r"C:\Users\Udita Gupta\.gemini\antigravity\brain\fbbbd119-1ed2-43de-963c-a229931d6d8a\scratch"
    os.makedirs(scratch, exist_ok=True)

    def render_view(name, loc, target):
        cam_obj.location = loc
        cam_obj.rotation_euler = (target - loc).normalized().to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = os.path.join(scratch, f"{name}.png")
        bpy.ops.render.render(write_still=True)

    render_view("head_front", Vector((0.0, -0.62, 1.43)), Vector((0.0, 0.0, 1.43)))
    render_view("head_3q", Vector((0.40, -0.50, 1.44)), Vector((0.0, 0.0, 1.43)))
    render_view("head_side", Vector((0.62, -0.05, 1.43)), Vector((0.0, 0.0, 1.43)))
    render_view("head_back", Vector((0.0, 0.62, 1.43)), Vector((0.0, 0.0, 1.43)))

    # Expression test: Joy!
    head_obj.data.shape_keys.key_blocks["Joy"].value = 1.0
    eye_L.data.shape_keys.key_blocks["Joy"].value = 1.0
    eye_R.data.shape_keys.key_blocks["Joy"].value = 1.0
    render_view("head_joy", Vector((0.0, -0.62, 1.43)), Vector((0.0, 0.0, 1.43)))

    print("Head test renders complete.")
