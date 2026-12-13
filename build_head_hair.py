"""Build Hikari's anime head, elf ears, eyes, facial shape keys, and layered sage-green bob hair."""

import math
import bpy
import bmesh
from mathutils import Vector

from common import create_mesh_object, build_hair_strand, set_smooth


def _head_surface_point(u_ang, v_t):
    """Parametric smooth anime head surface.
    u_ang in [-pi, pi]: 0 is front (-Y), +pi/2 is left (+X), -pi/2 is right (-X), +/-pi is back (+Y).
    v_t in [0, 1]: 0 is bottom of neck/chin, 1 is top of crown.
    Returns Vector(x, y, z).
    """
    # Map v_t -> elevation angle phi in [-0.45*pi, +0.50*pi]
    phi = -0.45 * math.pi + v_t * (0.95 * math.pi)
    z_center = 1.442
    r_z = 0.120
    z = z_center + r_z * math.sin(phi)

    # Smooth anime cranium/cheek envelope (avoid over-shrinking chin into a sharp V)
    c_phi = max(0.08, math.cos(phi))
    rx = 0.082 * (c_phi ** 0.72)
    ry_front = 0.094 * (c_phi ** 0.70)
    ry_back = 0.094 * (c_phi ** 0.82)

    cos_u = math.cos(u_ang)  # +1 front, -1 back
    sin_u = math.sin(u_ang)  # +1 left, -1 right

    # Gentle anime jawline taper (smooth C1 everywhere so there are zero shading creases!)
    if z < 1.425:
        t_jaw = max(0.0, min(1.0, (1.425 - z) / 0.105))
        front_w = max(0.0, cos_u)
        rx *= 1.0 - (0.14 + 0.07 * front_w) * (t_jaw ** 1.6)
        ry_front *= 1.0 - 0.11 * (t_jaw ** 1.8)
        # Smoothly raise back-of-jaw under-chin toward neck (smooth C1 transition across cos_u=0)
        back_t = max(0.0, min(1.0, (-cos_u + 0.15) / 1.15))
        back_smooth = back_t * back_t * (3.0 - 2.0 * back_t)
        z += 0.026 * back_smooth * (t_jaw ** 1.35)

    ry = ry_front if cos_u >= 0.0 else ry_back

    x = rx * sin_u
    y = -ry * cos_u

    # Gently flatten front face plane around eyes/cheeks (anime aesthetic, zero ripples!)
    if cos_u > 0.35 and 1.345 < z < 1.505:
        flat_t = ((cos_u - 0.35) / 0.65) ** 1.2
        z_mid = 1.0 - min(1.0, abs(z - 1.425) / 0.085)
        y += 0.0045 * flat_t * z_mid

    abs_x = abs(x)
    # Cute small pointed anime nose (centered at x=0, z=1.398)
    if cos_u > 0.72 and 1.384 < z < 1.436:
        nx = abs_x / 0.011
        if nx < 1.0:
            nz = (z - 1.398) / 0.022
            if -0.50 < nz < 1.45:
                profile = math.exp(-(nz / 0.55) ** 2) if nz >= 0 else math.exp(-(nz / 0.25) ** 2)
                y -= 0.0105 * ((1.0 - nx * nx) ** 1.6) * profile

    # Subtle cheek fullness around z=1.382, x=+/-0.044
    if cos_u > 0.45:
        for cx in (-0.044, 0.044):
            dcx = (x - cx) / 0.028
            dcz = (z - 1.382) / 0.022
            d2 = dcx * dcx + dcz * dcz
            if d2 < 1.0:
                y -= 0.0040 * ((1.0 - d2) ** 1.6)

    # Chin soft roundness (x=0, z=1.330)
    if cos_u > 0.45 and z < 1.355:
        dcx = abs_x / 0.024
        dcz = (z - 1.330) / 0.016
        d2 = dcx * dcx + dcz * dcz
        if d2 < 1.0:
            y -= 0.0035 * ((1.0 - d2) ** 1.4)

    return Vector((x, y, z))


def _face_uv(co):
    """Map front face coordinates to face_skin.png UV (0..1)."""
    u = max(0.02, min(0.98, 0.5 + co.x * 4.6))
    v = max(0.02, min(0.98, (co.z - 1.305) / 0.265))
    # Back of head maps safely to clean forehead/neutral edge skin
    if co.y > -0.01:
        u = 0.05
        v = 0.92
    return (u, v)


def _add_elf_ear(bm, uv_layer, side, mat_index):
    """Add a sculpted long pointed anime elf ear on side (+1=left, -1=right).
    Extends from side of head outward, slightly backward, and slightly upward.
    """
    n_len = 10
    n_ring = 10

    # Centerline spine of elf ear from base inside head wall to sharp tip
    spine = []
    for i in range(n_len):
        t = i / float(n_len - 1)
        x = side * (0.068 + 0.108 * (t ** 0.92))
        y = -0.004 + 0.052 * (t ** 1.15)
        z = 1.422 + 0.036 * (t ** 1.05) - 0.004 * math.sin(t * math.pi)
        spine.append(Vector((x, y, z)))

    rings = []
    for i in range(n_len):
        t = i / float(n_len - 1)
        p = spine[i]
        if i < n_len - 1:
            tang = (spine[i + 1] - p).normalized()
        else:
            tang = (p - spine[i - 1]).normalized()

        # Ear local width (vertical height) and thickness (front-to-back)
        if t < 0.25:
            h_rad = 0.016 * (1.0 - 0.15 * t)
        else:
            h_rad = 0.0155 * ((1.0 - (t - 0.25) / 0.75) ** 0.85)
        h_rad = max(0.0012, h_rad)
        d_rad = 0.0065 * ((1.0 - t) ** 0.75) + 0.0008

        up = Vector((0.0, 0.0, 1.0))
        fwd = tang.cross(up)
        if fwd.length < 1e-5:
            fwd = Vector((0.0, -1.0, 0.0))
        fwd.normalize()
        # Ensure fwd points toward -Y (front of ear)
        if fwd.y > 0:
            fwd = -fwd
        up = fwd.cross(tang).normalized()
        if up.z < 0:
            up = -up

        if i == n_len - 1:
            v_tip = bm.verts.new(p)
            rings.append([v_tip])
        else:
            ring_verts = []
            for k in range(n_ring):
                ang = (k / float(n_ring)) * 2.0 * math.pi
                # Concave front hollow (inner ear channel) on front-facing half (cos(ang) > 0)
                ca = math.cos(ang)
                sa = math.sin(ang)
                local_d = d_rad * ca
                if ca > 0.15 and 0.12 < t < 0.78:
                    # Push front middle inward to create realistic anime ear hollow!
                    hollow = (1.0 - abs(sa) * 0.7) * math.sin(((t - 0.12) / 0.66) * math.pi)
                    local_d -= d_rad * 0.85 * hollow
                co = p + fwd * local_d + up * (h_rad * sa)
                ring_verts.append(bm.verts.new(co))
            rings.append(ring_verts)

    for i in range(n_len - 1):
        ra = rings[i]
        rb = rings[i + 1]
        ua = i / float(n_len - 1)
        ub = (i + 1) / float(n_len - 1)
        if len(rb) == 1:
            tip = rb[0]
            for k in range(n_ring):
                kn = (k + 1) % n_ring
                va = (math.cos((k / float(n_ring)) * 2.0 * math.pi) + 1.0) * 0.5
                vb = (math.cos((kn / float(n_ring)) * 2.0 * math.pi) + 1.0) * 0.5
                verts_tri = (ra[k], ra[kn], tip) if side > 0 else (ra[kn], ra[k], tip)
                f = bm.faces.new(verts_tri)
                f.material_index = mat_index
                f.smooth = True
                f.loops[0][uv_layer].uv = (ua, va)
                f.loops[1][uv_layer].uv = (ua, vb)
                f.loops[2][uv_layer].uv = (ub, 0.5)
        else:
            for k in range(n_ring):
                kn = (k + 1) % n_ring
                va = 0.5 + 0.45 * math.cos((k / float(n_ring)) * 2.0 * math.pi)
                vb = 0.5 + 0.45 * math.cos((kn / float(n_ring)) * 2.0 * math.pi)
                verts_q = (ra[k], ra[kn], rb[kn], rb[k]) if side > 0 else (ra[kn], ra[k], rb[k], rb[kn])
                f = bm.faces.new(verts_q)
                f.material_index = mat_index
                f.smooth = True
                f.loops[0][uv_layer].uv = (ua, va)
                f.loops[1][uv_layer].uv = (ua, vb)
                f.loops[2][uv_layer].uv = (ub, vb)
                f.loops[3][uv_layer].uv = (ub, va)


def _add_curved_strip(bm, uv_layer, pts, widths, depths, mat_index, tag_verts=None):
    """Add a clean 3D curved ribbon/tube strip (4-sided or 3D beveled) for eyelashes/brows/eyelids."""
    n = len(pts)
    rings = []
    for i in range(n):
        p = Vector(pts[i])
        w = widths[i]
        d = depths[i]
        # Simple 4-vertex diamond/box cross section in Z (up/down) and Y (front/back)
        v_top = bm.verts.new(Vector((p.x, p.y - d * 0.5, p.z + w * 0.5)))
        v_bot = bm.verts.new(Vector((p.x, p.y - d * 0.5, p.z - w * 0.5)))
        v_b_bot = bm.verts.new(Vector((p.x, p.y + d * 0.5, p.z - w * 0.4)))
        v_b_top = bm.verts.new(Vector((p.x, p.y + d * 0.5, p.z + w * 0.4)))
        ring = [v_top, v_bot, v_b_bot, v_b_top]
        rings.append(ring)
        if tag_verts is not None:
            tag_verts.append((i, ring))

    for i in range(n - 1):
        ra, rb = rings[i], rings[i + 1]
        ua, ub = i / float(n - 1), (i + 1) / float(n - 1)
        for k in range(4):
            kn = (k + 1) % 4
            f = bm.faces.new((ra[k], ra[kn], rb[kn], rb[k]))
            f.material_index = mat_index
            f.smooth = True
            for lp in f.loops:
                lp[uv_layer].uv = (0.5, 0.5)
    # Cap ends
    for end_ring, rev in ((rings[0], True), (rings[-1], False)):
        f = bm.faces.new(tuple(reversed(end_ring)) if rev else tuple(end_ring))
        f.material_index = mat_index
        f.smooth = True
        for lp in f.loops:
            lp[uv_layer].uv = (0.5, 0.5)


def build_head_and_ears(mats):
    """Build Hikari's Head mesh (with face, mouth pocket, sclera, eyelid flaps, lashes, brows, elf ears)
    and Eye_L / Eye_R amber iris discs, plus all VRM facial shape keys.
    Returns (head_obj, eye_l_obj, eye_r_obj).
    """
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # Material slots on Head:
    # 0: face_skin, 1: ear_skin, 2: sclera, 3: lash_dark, 4: brow_green, 5: mouth_inner
    head_mats = [
        mats["face_skin"],
        mats["ear_skin"],
        mats["sclera"],
        mats["lash_dark"],
        mats["brow_green"],
        mats["mouth_inner"],
    ]

    # 1. Head base grid
    n_u = 48
    n_v = 34
    grid = []
    # Track mouth vertex indices on front center for clean mouth opening & lip morphing
    # Let's place mouth center at row j_mouth = 7 (around z=1.368) and columns around front (i=0)
    j_mouth = 7

    for j in range(n_v):
        v_t = j / float(n_v - 1)
        row = []
        for i in range(n_u):
            # u_ang from -pi to +pi (excluding duplicate at +pi)
            u_ang = -math.pi + (i / float(n_u)) * (2.0 * math.pi)
            co = _head_surface_point(u_ang, v_t)
            v = bm.verts.new(co)
            row.append((v, u_ang, v_t))
        grid.append(row)

    # Identify front mouth opening columns (where u_ang is closest to 0, i.e. i in [23, 24, 25] since i=24 is u_ang=0)
    # Wait: i=0 -> -pi, i=24 -> 0! Let's double-check: -pi + 24/48 * 2*pi = 0!
    mouth_cols = [23, 24, 25]  # spans width +/- 0.011 m around x=0
    mouth_lip_upper = []
    mouth_lip_lower = []

    for j in range(n_v - 1):
        for i in range(n_u):
            inext = (i + 1) % n_u
            v00 = grid[j][i][0]
            v10 = grid[j][inext][0]
            v11 = grid[j + 1][inext][0]
            v01 = grid[j + 1][i][0]

            # Leave a 2-quad slit at j == j_mouth between cols 23..25 for the recessed mouth pocket!
            if j == j_mouth and i in (23, 24):
                continue

            f = bm.faces.new((v00, v10, v11, v01))
            f.material_index = 0
            f.smooth = True
            for lp in f.loops:
                lp[uv_layer].uv = _face_uv(lp.vert.co)

    # Cap top crown pole cleanly
    crown_center = bm.verts.new(Vector((0.0, 0.002, 1.564)))
    for i in range(n_u):
        inext = (i + 1) % n_u
        f = bm.faces.new((grid[-1][i][0], grid[-1][inext][0], crown_center))
        f.material_index = 0
        f.smooth = True
        for lp in f.loops:
            lp[uv_layer].uv = (0.5, 0.95)

    # Cap bottom neck-attach ring (connect bottom of head cleanly inside neck)
    neck_center = bm.verts.new(Vector((0.0, 0.010, 1.320)))
    for i in range(n_u):
        inext = (i + 1) % n_u
        f = bm.faces.new((grid[0][inext][0], grid[0][i][0], neck_center))
        f.material_index = 0
        f.smooth = True
        for lp in f.loops:
            lp[uv_layer].uv = (0.5, 0.05)

    # Build recessed anime mouth pocket at j_mouth (lower lip = row j_mouth, upper lip = row j_mouth+1)
    # In Neutral, gently pinch upper & lower lip rows close together with cute upturned mouth corners!
    upper_lip_verts = [grid[j_mouth + 1][c][0] for c in mouth_cols]
    lower_lip_verts = [grid[j_mouth][c][0] for c in mouth_cols]
    for idx, c in enumerate(mouth_cols):
        uv_v = upper_lip_verts[idx]
        lv_v = lower_lip_verts[idx]
        mid_z = 0.5 * (uv_v.co.z + lv_v.co.z)
        # Cute subtle anime smile line: center slightly lower, corners slightly upturned
        corner_lift = 0.0018 if idx != 1 else -0.0005
        uv_v.co.z = mid_z + 0.0006 + corner_lift
        lv_v.co.z = mid_z - 0.0006 + corner_lift
        uv_v.co.y -= 0.0012
        lv_v.co.y -= 0.0008

    # Extrude inner mouth pocket backward (+Y by 0.022 m)
    mid_ring = []
    back_ring = []
    # Ring order around mouth opening: upper[0], upper[1], upper[2], lower[2], lower[1], lower[0]
    lip_loop = [upper_lip_verts[0], upper_lip_verts[1], upper_lip_verts[2],
                lower_lip_verts[2], lower_lip_verts[1], lower_lip_verts[0]]
    for k, lv in enumerate(lip_loop):
        is_up = k < 3
        dz = 0.003 if is_up else -0.004
        vm = bm.verts.new(Vector((lv.co.x * 0.9, lv.co.y + 0.009, lv.co.z + dz)))
        vb = bm.verts.new(Vector((lv.co.x * 0.75, lv.co.y + 0.022, lv.co.z + dz * 1.4)))
        mid_ring.append(vm)
        back_ring.append(vb)

    for k in range(6):
        kn = (k + 1) % 6
        f1 = bm.faces.new((lip_loop[kn], lip_loop[k], mid_ring[k], mid_ring[kn]))
        f1.material_index = 5
        f1.smooth = True
        v_uv = 0.85 if k < 3 else 0.25
        for lp in f1.loops:
            lp[uv_layer].uv = (0.5, v_uv)
        f2 = bm.faces.new((mid_ring[kn], mid_ring[k], back_ring[k], back_ring[kn]))
        f2.material_index = 5
        f2.smooth = True
        for lp in f2.loops:
            lp[uv_layer].uv = (0.5, 0.5)

    # Cap back of mouth pocket
    f_back = bm.faces.new(tuple(reversed(back_ring)))
    f_back.material_index = 5
    f_back.smooth = True
    for lp in f_back.loops:
        lp[uv_layer].uv = (0.5, 0.5)

    # 2. Elf Ears (left & right)
    _add_elf_ear(bm, uv_layer, side=+1, mat_index=1)
    _add_elf_ear(bm, uv_layer, side=-1, mat_index=1)

    # 3. Curved Almond/Oval Sclera shells (tuck cleanly behind face skin at corners—no rectangular corners!)
    for side in (-1, +1):
        cx = side * 0.0365
        cz = 1.4272
        cy = -0.0856
        n_ring = 24
        v_center = bm.verts.new(Vector((cx, cy, cz)))
        outer_ring = []
        for k in range(n_ring):
            ang = (k / float(n_ring)) * 2.0 * math.pi
            ca = math.cos(ang)
            sa = math.sin(ang)
            # Soft rounded almond sclera tucked inside lash frame
            x = cx + ca * 0.0158
            z = cz + sa * 0.0122
            # Curve edges smoothly back into face socket; pull lower half inward so zero cheek graze
            extra_back = 0.0040 * max(0.0, -sa)
            y = cy + 0.0095 * (ca * ca + 0.85 * sa * sa) + extra_back
            outer_ring.append((bm.verts.new(Vector((x, y, z))), ca, sa))

        for k in range(n_ring):
            kn = (k + 1) % n_ring
            v1, ca1, sa1 = outer_ring[k]
            v2, ca2, sa2 = outer_ring[kn]
            f = bm.faces.new((v_center, v2, v1))
            f.material_index = 2
            f.smooth = True
            f.loops[0][uv_layer].uv = (0.5, 0.5)
            f.loops[1][uv_layer].uv = (0.5 + ca2 * 0.45, 0.5 + sa2 * 0.45)
            f.loops[2][uv_layer].uv = (0.5 + ca1 * 0.45, 0.5 + sa1 * 0.45)

    # 4. Sculpted Eyelid Flaps (skin-colored upper lid curtains that lower smoothly on Blink/Joy!)
    # Plus 3D Dark Upper Eyelashes, Subtle Lower Lash Accent, and Olive-Green Eyebrows!
    # We keep references to vertex lists so our Shape Keys deform them with millimeter precision!
    lid_flap_verts = {-1: [], +1: []}   # list of (row_idx_0_top_to_1_bot, col_idx, vert, base_co)
    upper_lash_verts = {-1: [], +1: []}
    lower_lash_verts = {-1: [], +1: []}
    brow_verts = {-1: [], +1: []}

    for side in (-1, +1):
        cx = side * 0.0365
        cz = 1.428
        n_col = 9

        # Upper Eyelid Flap (curved oval edge tucking cleanly into cheek/socket on sides so zero boxy edge!)
        flap_rows = []
        for r in range(3):
            row = []
            tr = r / 2.0  # 0=top anchor (stationary), 1=bottom mobile eyelid margin
            for i in range(n_col):
                u = i / float(n_col - 1)  # 0=inner, 1=outer
                s = u * 2.0 - 1.0  # -1..+1
                x = cx + side * s * 0.0170
                arch = 0.0042 * (1.0 - s * s)
                z_top = 1.4485 + arch * 0.4
                z_bot = 1.4395 + arch - 0.0020 * max(0.0, s)
                z = z_top * (1.0 - tr) + z_bot * tr
                # Tuck side edges smoothly backward into head skin
                y = -0.0912 + 0.0075 * (s * s) + 0.0018 * (1.0 - tr)
                v = bm.verts.new(Vector((x, y, z)))
                row.append(v)
                lid_flap_verts[side].append((r, i, u, s, v, v.co.copy()))
            flap_rows.append(row)

        for r in range(2):
            for i in range(n_col - 1):
                v00 = flap_rows[r][i]
                v10 = flap_rows[r][i + 1]
                v11 = flap_rows[r + 1][i + 1]
                v01 = flap_rows[r + 1][i]
                f = bm.faces.new((v01, v11, v10, v00) if side > 0 else (v00, v10, v11, v01))
                f.material_index = 0
                f.smooth = True
                for lp in f.loops:
                    lp[uv_layer].uv = _face_uv(lp.vert.co)

        # Upper Eyelash Curve (follows bottom edge of upper eyelid flap, slightly proud in -Y)
        lash_pts = []
        lash_w = []
        lash_d = []
        for i in range(n_col):
            u = i / float(n_col - 1)
            s = u * 2.0 - 1.0
            x = cx + side * s * 0.0185
            arch = 0.0042 * (1.0 - s * s)
            z = 1.4395 + arch - 0.0022 * max(0.0, s)
            # Outer wing flick slightly outward & up at very last point
            if i == n_col - 1:
                x += side * 0.0022
                z += 0.0012
            y = -0.0928 + 0.0052 * (s * s)
            lash_pts.append((x, y, z))
            # Thicker in middle/outer, tapered at inner corner
            lash_w.append(0.0012 + 0.0020 * math.sin(u * math.pi) + (0.0008 if u > 0.6 else 0.0))
            lash_d.append(0.0024)

        lash_tags = []
        _add_curved_strip(bm, uv_layer, lash_pts, lash_w, lash_d, mat_index=3, tag_verts=lash_tags)
        for idx_pt, ring in lash_tags:
            u = idx_pt / float(n_col - 1)
            s = u * 2.0 - 1.0
            for v in ring:
                upper_lash_verts[side].append((idx_pt, u, s, v, v.co.copy()))

        # Subtle Lower Lash Accent (delicate dark line along outer-lower rim)
        low_pts = []
        low_w = []
        low_d = []
        for i in range(5):
            u = i / 4.0
            s = -0.45 + u * 1.45
            x = cx + side * s * 0.0165
            z = 1.4145 - 0.0016 * (1.0 - s * s)
            y = -0.0920 + 0.0048 * (s * s)
            low_pts.append((x, y, z))
            low_w.append(0.0007 + 0.0006 * math.sin(u * math.pi))
            low_d.append(0.0018)
        low_tags = []
        _add_curved_strip(bm, uv_layer, low_pts, low_w, low_d, mat_index=3, tag_verts=low_tags)
        for idx_pt, ring in low_tags:
            for v in ring:
                lower_lash_verts[side].append((idx_pt, v, v.co.copy()))

        # Olive-Green Eyebrow (curved gentle anime arch above eye)
        brow_pts = []
        brow_w = []
        brow_d = []
        for i in range(7):
            u = i / 6.0
            x = side * (0.020 + u * 0.035)
            z = 1.4545 + 0.0040 * math.sin(u * math.pi) - 0.0015 * u
            y = -0.0940 + 0.0052 * (u ** 1.6)
            brow_pts.append((x, y, z))
            brow_w.append(0.0014 + 0.0012 * math.sin(u * math.pi))
            brow_d.append(0.0020)
        b_tags = []
        _add_curved_strip(bm, uv_layer, brow_pts, brow_w, brow_d, mat_index=4, tag_verts=b_tags)
        for idx_pt, ring in b_tags:
            u = idx_pt / 6.0
            for v in ring:
                brow_verts[side].append((idx_pt, u, v, v.co.copy()))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()

    # Extract integer vertex indices BEFORE bm.free() inside create_mesh_object!
    lip_upper_idx = [v.index for v in upper_lip_verts]
    lip_lower_idx = [v.index for v in lower_lip_verts]
    mid_ring_idx = [v.index for v in mid_ring]
    back_ring_idx = [v.index for v in back_ring]

    lid_flap_idx = {
        s: [(r, i, u, s_par, v.index, base_co) for (r, i, u, s_par, v, base_co) in lst]
        for s, lst in lid_flap_verts.items()
    }
    upper_lash_idx = {
        s: [(idx_pt, u, s_par, v.index, base_co) for (idx_pt, u, s_par, v, base_co) in lst]
        for s, lst in upper_lash_verts.items()
    }
    lower_lash_idx = {
        s: [(idx_pt, v.index, base_co) for (idx_pt, v, base_co) in lst]
        for s, lst in lower_lash_verts.items()
    }
    brow_idx = {
        s: [(idx_pt, u, v.index, base_co) for (idx_pt, u, v, base_co) in lst]
        for s, lst in brow_verts.items()
    }

    head_obj = create_mesh_object("Head", bm, None)
    for m in head_mats:
        head_obj.data.materials.append(m)

    # 5. Build Left & Right Amber Iris Discs (`Eye_L`, `Eye_R`)
    # Separate curved slightly convex discs placed cleanly in front of sclera and behind eyelid flap
    eye_objs = {}
    for side_name, side in (("Eye_L", +1), ("Eye_R", -1)):
        ebm = bmesh.new()
        e_uv = ebm.loops.layers.uv.new("UVMap")
        cx = side * 0.0365
        cz = 1.4272
        cy = -0.0870
        rx = 0.0122
        rz = 0.0142
        n_ring = 24
        center_v = ebm.verts.new(Vector((cx, cy - 0.0014, cz)))
        outer_vs = []
        for k in range(n_ring):
            ang = (k / float(n_ring)) * 2.0 * math.pi
            ca = math.cos(ang)
            sa = math.sin(ang)
            x = cx + rx * ca
            z = cz + rz * sa
            y = cy + 0.0022 * (ca * ca + sa * sa)
            outer_vs.append((ebm.verts.new(Vector((x, y, z))), ca, sa))

        for k in range(n_ring):
            kn = (k + 1) % n_ring
            v1, ca1, sa1 = outer_vs[k]
            v2, ca2, sa2 = outer_vs[kn]
            # Winding (center_v, v2, v1) faces -Y (toward viewer!)
            f = ebm.faces.new((center_v, v2, v1))
            f.smooth = True
            f.loops[0][e_uv].uv = (0.5, 0.5)
            f.loops[1][e_uv].uv = (0.5 + ca2 * 0.46, 0.5 + sa2 * 0.46)
            f.loops[2][e_uv].uv = (0.5 + ca1 * 0.46, 0.5 + sa1 * 0.46)

        bmesh.ops.recalc_face_normals(ebm, faces=ebm.faces)
        # Ensure normal points forward (-Y)
        for f in ebm.faces:
            if f.normal.y > 0:
                f.normal_flip()
        e_obj = create_mesh_object(side_name, ebm, mats["iris_amber"])
        eye_objs[side_name] = e_obj

    # Also add Joy / Blink hide shape keys on Eye_L & Eye_R (all initialized to 0.0!)
    for eye_name, eye_obj in eye_objs.items():
        ebasis = eye_obj.shape_key_add(name="Basis", from_mix=False)
        ebasis.interpolation = "KEY_LINEAR"
        for sk_name in ("Blink", "Blink_L", "Blink_R", "Joy"):
            do_hide = (
                sk_name in ("Blink", "Joy")
                or (sk_name == "Blink_L" and eye_name == "Eye_L")
                or (sk_name == "Blink_R" and eye_name == "Eye_R")
            )
            esk = eye_obj.shape_key_add(name=sk_name, from_mix=False)
            esk.value = 0.0
            if do_hide:
                for vi, v in enumerate(eye_obj.data.vertices):
                    # Tuck iris cleanly behind head skin when eyes are closed or happy ^_^
                    esk.data[vi].co = Vector((v.co.x, v.co.y + 0.014, v.co.z))

    # 6. Create Comprehensive VRM 0.x Facial Shape Keys on `Head`
    basis = head_obj.shape_key_add(name="Basis", from_mix=False)
    basis.interpolation = "KEY_LINEAR"

    # Collect cheek/chin vertices near mouth for smooth jaw drop during A/O/Joy
    chin_jaw_verts = []
    for v in head_obj.data.vertices:
        if v.co.y < -0.02 and v.co.z < 1.366 and abs(v.co.x) < 0.048:
            # Smooth weight below mouth
            w = max(0.0, (1.366 - v.co.z) / 0.045) * max(0.0, 1.0 - abs(v.co.x) / 0.048)
            if v.index not in lip_upper_idx and v.index not in lip_lower_idx and w > 0.01:
                chin_jaw_verts.append((v.index, min(1.0, w)))

    def apply_eye_close(sk, close_left=True, close_right=True, happy_arc=False):
        sides = []
        if close_left:
            sides.append(+1)
        if close_right:
            sides.append(-1)
        for s in sides:
            # Lower upper eyelid flap rows (r=1 half, r=2 full) down to lower lid Z=1.414
            for r, i, u, s_par, vi, base_co in lid_flap_idx[s]:
                if r == 0:
                    continue
                target_z = 1.4125 - 0.0012 * (1.0 - s_par * s_par)
                if happy_arc:
                    target_z = 1.4255 + 0.0065 * (1.0 - s_par * s_par)
                dz = target_z - (1.4395 + 0.0042 * (1.0 - s_par * s_par) - 0.0020 * max(0.0, s_par))
                factor = 0.55 if r == 1 else 1.0
                if happy_arc:
                    # Cover ENTIRE sclera cleanly with skin flap (down to Z=1.411) so zero white sclera leaks under ^ ^ lashes!
                    lid_target_z = 1.4110 - 0.0010 * (1.0 - s_par * s_par)
                    dz_joy = lid_target_z - (1.4395 + 0.0042 * (1.0 - s_par * s_par) - 0.0020 * max(0.0, s_par))
                    sk.data[vi].co.z = base_co.z + dz_joy * factor
                    sk.data[vi].co.y = base_co.y - 0.0012 * factor * (1.0 - s_par * s_par)
                else:
                    sk.data[vi].co.z = base_co.z + dz * factor
                    sk.data[vi].co.y = base_co.y - 0.0015 * factor * (1.0 - s_par * s_par)

            # Lower upper eyelash to match
            for idx_pt, u, s_par, vi, base_co in upper_lash_idx[s]:
                target_z = 1.4125 - 0.0012 * (1.0 - s_par * s_par)
                if happy_arc:
                    target_z = 1.4220 + 0.0085 * (1.0 - s_par * s_par)
                dz = target_z - (1.4395 + 0.0042 * (1.0 - s_par * s_par) - 0.0022 * max(0.0, s_par))
                sk.data[vi].co.z = base_co.z + dz
                sk.data[vi].co.y = base_co.y - (0.0030 if happy_arc else 0.0020)

            # Tuck lower lash behind skin in happy_arc
            if happy_arc:
                for idx_pt, vi, base_co in lower_lash_idx[s]:
                    sk.data[vi].co.y = base_co.y + 0.0060

    def apply_mouth(sk, open_drop=0.0, width_scale=1.0, corner_dz=0.0, upper_lift=0.0):
        # Upper lip (3 verts: left/right/center -> cols 23, 24, 25 -> x = -0.011, 0, +0.011)
        for idx, vi in enumerate(lip_upper_idx):
            b = basis.data[vi].co
            is_center = (idx == 1)
            sk.data[vi].co.x = b.x * width_scale
            sk.data[vi].co.z = b.z + (upper_lift if is_center else upper_lift * 0.4 + corner_dz)
        for idx, vi in enumerate(lip_lower_idx):
            b = basis.data[vi].co
            is_center = (idx == 1)
            sk.data[vi].co.x = b.x * width_scale
            sk.data[vi].co.z = b.z - (open_drop if is_center else open_drop * 0.55 - corner_dz)
            sk.data[vi].co.y = b.y + open_drop * 0.25
        # Open inner pocket slightly
        for k, vi in enumerate(mid_ring_idx):
            b = basis.data[vi].co
            is_up = k < 3
            sk.data[vi].co.x = b.x * width_scale
            if not is_up:
                sk.data[vi].co.z = b.z - open_drop * 0.7
        for vi, w in chin_jaw_verts:
            b = basis.data[vi].co
            sk.data[vi].co.z = b.z - open_drop * 0.55 * w

    # Create standard VRM 0.x shape keys + reference expressions (all initialized to value=0.0!)
    sk_blink = head_obj.shape_key_add(name="Blink", from_mix=False)
    sk_blink.value = 0.0
    apply_eye_close(sk_blink, True, True, happy_arc=False)

    sk_blink_l = head_obj.shape_key_add(name="Blink_L", from_mix=False)
    sk_blink_l.value = 0.0
    apply_eye_close(sk_blink_l, True, False, happy_arc=False)

    sk_blink_r = head_obj.shape_key_add(name="Blink_R", from_mix=False)
    sk_blink_r.value = 0.0
    apply_eye_close(sk_blink_r, False, True, happy_arc=False)

    # Joy (cheerful laughing face from top-right portrait: ^ ^ eyes + happy open mouth!)
    sk_joy = head_obj.shape_key_add(name="Joy", from_mix=False)
    sk_joy.value = 0.0
    apply_eye_close(sk_joy, True, True, happy_arc=True)
    apply_mouth(sk_joy, open_drop=0.011, width_scale=1.18, corner_dz=0.0032, upper_lift=0.0022)
    for s in (-1, +1):
        for idx_pt, u, vi, base_co in brow_idx[s]:
            sk_joy.data[vi].co.z = base_co.z + 0.0040

    # Fun (gentle bright smile)
    sk_fun = head_obj.shape_key_add(name="Fun", from_mix=False)
    sk_fun.value = 0.0
    apply_mouth(sk_fun, open_drop=0.0035, width_scale=1.14, corner_dz=0.0030, upper_lift=0.0010)
    for s in (-1, +1):
        for idx_pt, u, vi, base_co in brow_idx[s]:
            sk_fun.data[vi].co.z = base_co.z + 0.0022

    # Sorrow / Shy (gentle worried/shy eyes & soft brow tilt from middle-right portrait)
    sk_sorrow = head_obj.shape_key_add(name="Sorrow", from_mix=False)
    sk_sorrow.value = 0.0
    for s in (-1, +1):
        for r, i, u, s_par, vi, base_co in lid_flap_idx[s]:
            if r == 2:
                sk_sorrow.data[vi].co.z = base_co.z - 0.0045
        for idx_pt, u, s_par, vi, base_co in upper_lash_idx[s]:
            sk_sorrow.data[vi].co.z = base_co.z - 0.0045
        for idx_pt, u, vi, base_co in brow_idx[s]:
            # Inner corner lifts, outer dips slightly
            sk_sorrow.data[vi].co.z = base_co.z + 0.0045 * (1.0 - u) - 0.0022 * u
    apply_mouth(sk_sorrow, open_drop=0.001, width_scale=0.88, corner_dz=-0.0018, upper_lift=0.0)

    # Angry
    sk_angry = head_obj.shape_key_add(name="Angry", from_mix=False)
    sk_angry.value = 0.0
    for s in (-1, +1):
        for r, i, u, s_par, vi, base_co in lid_flap_idx[s]:
            if r == 2:
                sk_angry.data[vi].co.z = base_co.z - 0.0035 * (1.0 - u * 0.5)
        for idx_pt, u, s_par, vi, base_co in upper_lash_idx[s]:
            sk_angry.data[vi].co.z = base_co.z - 0.0035 * (1.0 - u * 0.5)
        for idx_pt, u, vi, base_co in brow_idx[s]:
            # Inner corner lowers sharply
            sk_angry.data[vi].co.z = base_co.z - 0.0055 * (1.0 - u) + 0.0022 * u
    apply_mouth(sk_angry, open_drop=0.002, width_scale=0.92, corner_dz=-0.0025, upper_lift=0.0)

    # Lip-sync vowels: A, I, U, E, O
    sk_a = head_obj.shape_key_add(name="A", from_mix=False)
    sk_a.value = 0.0
    apply_mouth(sk_a, open_drop=0.0125, width_scale=1.02, corner_dz=0.0, upper_lift=0.0025)

    sk_i = head_obj.shape_key_add(name="I", from_mix=False)
    sk_i.value = 0.0
    apply_mouth(sk_i, open_drop=0.0055, width_scale=1.22, corner_dz=0.0015, upper_lift=0.0012)

    sk_u = head_obj.shape_key_add(name="U", from_mix=False)
    sk_u.value = 0.0
    apply_mouth(sk_u, open_drop=0.0060, width_scale=0.65, corner_dz=-0.0005, upper_lift=0.0015)

    sk_e = head_obj.shape_key_add(name="E", from_mix=False)
    sk_e.value = 0.0
    apply_mouth(sk_e, open_drop=0.0082, width_scale=1.15, corner_dz=0.0012, upper_lift=0.0018)

    sk_o = head_obj.shape_key_add(name="O", from_mix=False)
    sk_o.value = 0.0
    apply_mouth(sk_o, open_drop=0.0110, width_scale=0.72, corner_dz=-0.0005, upper_lift=0.0022)

    return head_obj, eye_objs["Eye_L"], eye_objs["Eye_R"]


def build_hair(mats):
    """Build Hikari's messy, layered olive/sage-green anime bob haircut + curved ahoge."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # 1. Inner scalp volume cap (covers cranium cleanly from brow-hairline to nape, leaving face & ears clear)
    n_u = 32
    n_v = 16
    cap_grid = []
    for j in range(n_v):
        vt = j / float(n_v - 1)  # 0=lower edge, 1=crown
        row = []
        for i in range(n_u):
            u_ang = -math.pi + (i / float(n_u)) * 2.0 * math.pi
            cos_u = math.cos(u_ang)
            # Hairline height varies around head: high over forehead (vt_start=0.58), lower at back nape (vt_start=0.14)
            front_cut = max(0.0, cos_u) ** 1.2
            # Also leave clean notch around elf ears (u_ang near +/- pi/2)
            ear_notch = math.exp(-((abs(abs(u_ang) - 1.52)) / 0.35) ** 2) * 0.14
            v_start = 0.16 + 0.44 * front_cut + ear_notch
            v_mapped = v_start + vt * (1.0 - v_start)
            base_co = _head_surface_point(u_ang, v_mapped)
            # Inflate outward slightly for hair volume
            head_c = Vector((0.0, 0.004, 1.448))
            radial = (base_co - head_c)
            if radial.length > 1e-5:
                radial.normalize()
            vol = 0.012 + 0.009 * math.sin(vt * math.pi)
            co = base_co + radial * vol
            row.append((bm.verts.new(co), i / float(n_u), 1.0 - vt))
        cap_grid.append(row)

    for j in range(n_v - 1):
        for i in range(n_u):
            inext = (i + 1) % n_u
            v00, u0, vv0 = cap_grid[j][i]
            v10, u1, _ = cap_grid[j][inext]
            v11, _, vv1 = cap_grid[j + 1][inext]
            v01, _, _ = cap_grid[j + 1][i]
            f = bm.faces.new((v00, v10, v11, v01))
            f.smooth = True
            f.loops[0][uv_layer].uv = (u0, vv0)
            f.loops[1][uv_layer].uv = (u1, vv0)
            f.loops[2][uv_layer].uv = (u1, vv1)
            f.loops[3][uv_layer].uv = (u0, vv1)

    crown_v = bm.verts.new(Vector((0.0, 0.004, 1.573)))
    for i in range(n_u):
        inext = (i + 1) % n_u
        f = bm.faces.new((cap_grid[-1][i][0], cap_grid[-1][inext][0], crown_v))
        f.smooth = True
        for lp in f.loops:
            lp[uv_layer].uv = (0.5, 0.95)

    # Track strand root/tip vertices for spring bone weight assignment
    strand_groups = {}

    def add_strand(group_name, pts, widths, thicknesses, ridge=0.35):
        v_before = len(bm.verts)
        build_hair_strand(bm, uv_layer, pts, widths, thicknesses, mat_index=0, ridge=ridge)
        bm.verts.ensure_lookup_table()
        added = list(bm.verts)[v_before:]
        strand_groups.setdefault(group_name, []).extend(added)

    def make_arc_strand(
        theta0, z0, r_offset0,
        theta1, z1, r_offset1,
        flick_out=0.0, curl_x=0.0,
        w_root=0.018, w_mid=0.022, th_root=0.009,
        steps=10, mid_bulge=0.010
    ):
        pts = []
        ws = []
        ths = []
        for k in range(steps):
            t = k / float(steps - 1)
            th = theta0 * (1.0 - t) + theta1 * t
            z = z0 * (1.0 - t) + z1 * t
            surf = _head_surface_point(th, max(0.05, min(0.98, (z - 1.320) / 0.242)))
            radial = Vector((math.sin(th), -math.cos(th), 0.14)).normalized()
            # Full rounded dome silhouette across upper crown (t=0.08..0.55)
            crown_round = 0.015 * math.sin(min(1.0, t * 1.6) * math.pi)
            r_off = r_offset0 * (1.0 - t) + r_offset1 * t + mid_bulge * math.sin(t * math.pi) + crown_round
            if t > 0.65:
                r_off += flick_out * (((t - 0.65) / 0.35) ** 1.4)
            co = surf + radial * r_off
            co.x += curl_x * (t ** 1.6)
            co.z = z
            pts.append(co)
            w = w_root * (1.0 - t * 0.22) + w_mid * math.sin(t * math.pi) * 0.55
            if t > 0.62:
                w *= max(0.05, 1.0 - ((t - 0.62) / 0.38) ** 1.3)
            ws.append(w)
            ths.append(th_root * (1.0 - 0.65 * t))
        return pts, ws, ths

    # 2. Front Bangs (airier messy center-parted bangs so eyebrows & forehead show clearly)
    bang_specs = [
        (-0.05, 1.565, 0.015, -0.02, 1.460, 0.016, 0.001,  0.004, 0.014, 0.015),
        ( 0.05, 1.565, 0.015,  0.04, 1.464, 0.016, 0.001, -0.003, 0.014, 0.015),
        (-0.20, 1.564, 0.015, -0.17, 1.454, 0.017, 0.002, -0.002, 0.016, 0.018),
        ( 0.21, 1.564, 0.015,  0.18, 1.458, 0.017, 0.002,  0.002, 0.016, 0.018),
        (-0.37, 1.562, 0.016, -0.41, 1.438, 0.019, 0.004, -0.004, 0.018, 0.021),
        ( 0.38, 1.562, 0.016,  0.42, 1.442, 0.019, 0.004,  0.004, 0.018, 0.021),
        (-0.55, 1.560, 0.016, -0.62, 1.412, 0.020, 0.005, -0.005, 0.020, 0.023),
        ( 0.56, 1.560, 0.016,  0.63, 1.416, 0.020, 0.005,  0.005, 0.020, 0.023),
        ( 0.00, 1.566, 0.016,  0.05, 1.474, 0.017, 0.001,  0.004, 0.011, 0.012),
    ]
    for idx, sp in enumerate(bang_specs):
        pts, ws, ths = make_arc_strand(*sp, th_root=0.007, mid_bulge=0.008)
        grp = "HairFront_L" if sp[0] >= 0 else "HairFront_R"
        add_strand(grp, pts, ws, ths)

    # 3. Cheek & Temple Framing Locks (in front of elf ears, reaching jawline with outward tips!)
    for side in (-1, +1):
        grp = "HairSide_L" if side > 0 else "HairSide_R"
        side_specs = [
            # Long cheek framing strand
            (side * 0.72, 1.560, 0.014, side * 0.78, 1.334, 0.020, 0.012, side * 0.008, 0.022, 0.024),
            # Secondary wispy cheek lock
            (side * 0.88, 1.558, 0.014, side * 0.96, 1.352, 0.022, 0.016, side * 0.012, 0.020, 0.022),
            # Upper temple flare lock (above ear!)
            (side * 1.05, 1.560, 0.014, side * 1.22, 1.448, 0.026, 0.018, side * 0.014, 0.021, 0.023),
            # Mid-crown messy wing tip (just above/behind ear)
            (side * 1.30, 1.560, 0.014, side * 1.42, 1.456, 0.028, 0.022, side * 0.016, 0.021, 0.024),
            # Behind-ear jaw-length bob lock
            (side * 1.68, 1.558, 0.014, side * 1.66, 1.338, 0.026, 0.018, side * 0.015, 0.024, 0.027),
            # Lower behind-ear messy flare
            (side * 1.88, 1.555, 0.014, side * 1.84, 1.320, 0.024, 0.015, side * 0.010, 0.025, 0.028),
        ]
        for sp in side_specs:
            pts, ws, ths = make_arc_strand(*sp, th_root=0.009, mid_bulge=0.012)
            add_strand(grp, pts, ws, ths)

    # 4. Back Layered Bob Strands (staggered lengths down to nape Z=1.298..1.345, matching Back View!)
    back_specs = [
        ( 2.08, 1.558, 0.014,  2.05, 1.312, 0.024, 0.012,  0.006, 0.028, 0.030),
        (-2.08, 1.558, 0.014, -2.05, 1.315, 0.024, 0.012, -0.006, 0.028, 0.030),
        ( 2.32, 1.560, 0.014,  2.28, 1.302, 0.025, 0.010,  0.004, 0.029, 0.031),
        (-2.32, 1.560, 0.014, -2.28, 1.306, 0.025, 0.010, -0.004, 0.029, 0.031),
        ( 2.58, 1.562, 0.014,  2.55, 1.296, 0.024, 0.008,  0.003, 0.028, 0.030),
        (-2.58, 1.562, 0.014, -2.55, 1.298, 0.024, 0.008, -0.003, 0.028, 0.030),
        ( 2.86, 1.564, 0.014,  2.84, 1.304, 0.022, 0.007,  0.002, 0.026, 0.028),
        (-2.86, 1.564, 0.014, -2.84, 1.300, 0.022, 0.007, -0.002, 0.026, 0.028),
        ( 3.12, 1.565, 0.014,  3.10, 1.294, 0.023, 0.009,  0.000, 0.026, 0.028),
        # Upper-back overlapping shorter layer for airy messy volume
        ( 2.22, 1.564, 0.016,  2.20, 1.368, 0.030, 0.016,  0.006, 0.024, 0.026),
        (-2.22, 1.564, 0.016, -2.20, 1.372, 0.030, 0.016, -0.006, 0.024, 0.026),
        ( 2.68, 1.566, 0.016,  2.66, 1.356, 0.028, 0.014,  0.004, 0.024, 0.026),
        (-2.68, 1.566, 0.016, -2.66, 1.360, 0.028, 0.014, -0.004, 0.024, 0.026),
        ( 3.05, 1.566, 0.016,  3.08, 1.348, 0.028, 0.012, -0.003, 0.024, 0.026),
    ]
    for sp in back_specs:
        pts, ws, ths = make_arc_strand(*sp, th_root=0.010, mid_bulge=0.012)
        grp = "HairBack_L" if sp[0] > 0.2 else ("HairBack_R" if sp[0] < -0.2 else "HairBack_C")
        add_strand(grp, pts, ws, ths)

    # 5. Top Curved Ahoge (iconic sprout on crown!)
    ahoge_pts = [
        Vector((-0.004, -0.004, 1.564)),
        Vector((-0.002, -0.002, 1.584)),
        Vector(( 0.006,  0.000, 1.602)),
        Vector(( 0.020,  0.003, 1.613)),
        Vector(( 0.036,  0.006, 1.614)),
        Vector(( 0.050,  0.009, 1.606)),
        Vector(( 0.060,  0.012, 1.594)),
    ]
    ahoge_w = [0.0060, 0.0068, 0.0062, 0.0052, 0.0038, 0.0022, 0.0006]
    ahoge_th = [0.0045, 0.0048, 0.0042, 0.0034, 0.0024, 0.0014, 0.0005]
    add_strand("Ahoge", ahoge_pts, ahoge_w, ahoge_th)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    strand_group_indices = {
        grp_name: [v.index for v in verts_list]
        for grp_name, verts_list in strand_groups.items()
    }
    hair_obj = create_mesh_object("Hair", bm, mats["hair_olive"])

    # Assign vertex groups for Hair Spring Bones + Head bone fallback
    vg_head = hair_obj.vertex_groups.new(name="Head")
    for v in hair_obj.data.vertices:
        vg_head.add([v.index], 1.0, "REPLACE")

    for grp_name, idx_list in strand_group_indices.items():
        vg = hair_obj.vertex_groups.new(name=grp_name)
        for vi in idx_list:
            co = hair_obj.data.vertices[vi].co
            # Weight increases smoothly toward strand tips (below z=1.48 or ahoge height)
            if grp_name == "Ahoge":
                w = max(0.0, min(1.0, (co.z - 1.572) / 0.038))
            else:
                w = max(0.0, min(1.0, (1.475 - co.z) / 0.145))
            if w > 0.02:
                vg.add([vi], w, "REPLACE")
                vg_head.add([vi], 1.0 - w, "REPLACE")

    return hair_obj
