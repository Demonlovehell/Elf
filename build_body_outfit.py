"""Build Hikari's proportional anime female body and full fantasy outfit in T-pose."""

import math
import bpy
import bmesh
from mathutils import Vector

from common import create_mesh_object, add_lofted_tube


def _ellipse_ring(bm, center, rx, ry, n_seg=24, z_tilt=0.0):
    """Create a horizontal elliptical ring of vertices around `center`."""
    verts = []
    for i in range(n_seg):
        ang = (i / float(n_seg)) * 2.0 * math.pi
        # ang=0 is -Y (front), +pi/2 is +X (left)
        x = center.x + rx * math.sin(ang)
        y = center.y - ry * math.cos(ang)
        z = center.z + z_tilt * math.cos(ang)
        verts.append(bm.verts.new(Vector((x, y, z))))
    return verts


def _leg_center_and_radii(z, side):
    """Return (x_center, y_center, rx, ry) for Hikari's slender anime leg at height z."""
    # Slight natural taper from hip (X=+/-0.072) to ankle (X=+/-0.066)
    t_h = max(0.0, min(1.0, (z - 0.08) / 0.72))
    cx = side * (0.066 + 0.008 * t_h)
    cy = 0.004 * math.sin(t_h * math.pi)
    # Profile radii: ankle -> calf bulge -> knee -> thigh
    if z < 0.14:
        t = max(0.0, (z - 0.06) / 0.08)
        rx = 0.028 + 0.004 * t
        ry = 0.030 + 0.004 * t
    elif z < 0.38:
        # Calf muscle curve peaking around z=0.29
        t = (z - 0.14) / 0.24
        calf = math.sin(t * math.pi * 0.85)
        rx = 0.032 + 0.011 * calf
        ry = 0.034 + 0.012 * calf
    elif z < 0.46:
        # Knee
        t = (z - 0.38) / 0.08
        rx = 0.037 + 0.003 * t
        ry = 0.038 + 0.003 * t
    else:
        # Thigh smoothly widening toward hip
        t = min(1.0, (z - 0.46) / 0.34)
        rx = 0.040 + 0.020 * (t ** 0.82)
        ry = 0.041 + 0.022 * (t ** 0.82)
    return cx, cy, rx, ry


def _torso_profile(z):
    """Return (y_offset, rx, ry, bust_boost) for torso at height z in [0.78, 1.35]."""
    if z < 0.88:
        # Pelvis / hips
        t = max(0.0, (z - 0.78) / 0.10)
        rx = 0.102 + 0.006 * math.sin(t * math.pi)
        ry = 0.072 + 0.004 * math.sin(t * math.pi)
        return 0.004, rx, ry, 0.0
    elif z < 0.97:
        # Narrowing into anime waist (z=0.96)
        t = (z - 0.88) / 0.09
        s = t * t * (3.0 - 2.0 * t)
        rx = 0.102 * (1.0 - s) + 0.078 * s
        ry = 0.072 * (1.0 - s) + 0.056 * s
        return 0.002 * (1.0 - s), rx, ry, 0.0
    elif z < 1.15:
        # Ribcage + gentle anime bust peaking around z=1.12
        t = (z - 0.97) / 0.18
        s = t * t * (3.0 - 2.0 * t)
        rx = 0.078 * (1.0 - s) + 0.104 * s
        ry = 0.056 * (1.0 - s) + 0.072 * s
        bust = math.exp(-((z - 1.115) / 0.052) ** 2) * 0.020
        return -0.002 * s, rx, ry, bust
    elif z < 1.265:
        # Upper chest tapering into shoulders/base of neck
        t = (z - 1.15) / 0.115
        s = t * t * (3.0 - 2.0 * t)
        rx = 0.104 * (1.0 - s) + 0.046 * s
        ry = 0.072 * (1.0 - s) + 0.040 * s
        bust = math.exp(-((z - 1.115) / 0.052) ** 2) * 0.020
        return -0.002 * (1.0 - s), rx, ry, bust
    else:
        # Slender anime neck (z=1.265..1.355)
        t = min(1.0, (z - 1.265) / 0.09)
        rx = 0.034 - 0.002 * math.sin(t * math.pi)
        ry = 0.034 - 0.002 * math.sin(t * math.pi)
        return 0.004, rx, ry, 0.0


def build_body(mats):
    """Build Hikari's clean anime female body (legs, pelvis, torso, neck, T-pose arms)."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # 1. Torso + Neck (Z = 0.785 .. 1.355)
    torso_zs = [
        0.785, 0.815, 0.850, 0.885, 0.925, 0.960, 1.005, 1.055,
        1.105, 1.145, 1.190, 1.235, 1.265, 1.295, 1.325, 1.355,
    ]
    n_seg = 28
    torso_rings = []
    for j, z in enumerate(torso_zs):
        yc, rx, ry, bust = _torso_profile(z)
        ring = []
        for i in range(n_seg):
            ang = (i / float(n_seg)) * 2.0 * math.pi
            sx, cy_dir = math.sin(ang), -math.cos(ang)
            x = rx * sx
            y = yc + ry * cy_dir
            # Gentle twin bust mounds on front (-Y)
            if bust > 0.001 and cy_dir < -0.2:
                b_l = math.exp(-((x - 0.044) / 0.038) ** 2)
                b_r = math.exp(-((x + 0.044) / 0.038) ** 2)
                y -= bust * (b_l + b_r) * ((-cy_dir - 0.2) / 0.8)
            ring.append(bm.verts.new(Vector((x, y, z))))
        torso_rings.append((ring, j / float(len(torso_zs) - 1)))

    add_lofted_tube(bm, uv_layer, torso_rings, closed_ring=True, cap_start=True, cap_end=True, mat_index=0)

    # 2. Legs (Z = 0.065 .. 0.820) — thighs + knees + calves cleanly tucked into pelvis
    leg_zs = [0.065, 0.110, 0.180, 0.260, 0.340, 0.380, 0.415, 0.455, 0.520, 0.590, 0.650, 0.720, 0.785, 0.820]
    for side in (-1, +1):
        rings = []
        for j, z in enumerate(leg_zs):
            cx, cy, rx, ry = _leg_center_and_radii(z, side)
            ring = _ellipse_ring(bm, Vector((cx, cy, z)), rx, ry, n_seg=22)
            rings.append((ring, j / float(len(leg_zs) - 1)))
        add_lofted_tube(bm, uv_layer, rings, closed_ring=True, cap_start=True, cap_end=True, mat_index=0)

    # 3. T-Pose Arms (|X| = 0.105 .. 0.538, Z = 1.238) — covered by sleeves down to wrist
    arm_xs = [0.095, 0.135, 0.195, 0.265, 0.335, 0.395, 0.460, 0.525]
    for side in (-1, +1):
        rings = []
        for j, ax in enumerate(arm_xs):
            x = side * ax
            # Radius tapers gently from shoulder (0.037) -> elbow (0.028) -> wrist (0.021)
            t = (ax - 0.095) / (0.525 - 0.095)
            rad = 0.038 * (1.0 - 0.44 * t)
            z_c = 1.236 - 0.006 * t
            ring = []
            for k in range(16):
                ang = (k / 16.0) * 2.0 * math.pi
                vy = math.cos(ang) * rad
                vz = math.sin(ang) * rad * 0.94
                ring.append(bm.verts.new(Vector((x, vy, z_c + vz))))
            rings.append((ring, t))
        add_lofted_tube(bm, uv_layer, rings, closed_ring=True, cap_start=True, cap_end=True, mat_index=0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return create_mesh_object("Body", bm, mats["body_skin"])


def build_inner_shirt(mats):
    """Build Hikari's near-black high-neck fantasy shirt with long sleeves, gold collar trim & chest diamond."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    # Slot 0: shirt_black, Slot 1: gold

    # 1. Torso + High Turtleneck Collar (Z = 0.910 .. 1.320, fitted +3.5mm over body)
    zs = [
        0.910, 0.945, 0.985, 1.040, 1.100, 1.150, 1.200, 1.245,
        1.268, 1.286, 1.304, 1.320,
    ]
    n_seg = 30
    rings = []
    for j, z in enumerate(zs):
        yc, rx, ry, bust = _torso_profile(z)
        clear = 0.0042 if z < 1.26 else 0.0032
        rx += clear
        ry += clear
        ring = []
        for i in range(n_seg):
            ang = (i / float(n_seg)) * 2.0 * math.pi
            sx, cy_dir = math.sin(ang), -math.cos(ang)
            x = rx * sx
            y = yc + ry * cy_dir
            if bust > 0.001 and cy_dir < -0.2:
                b_l = math.exp(-((x - 0.044) / 0.039) ** 2)
                b_r = math.exp(-((x + 0.044) / 0.039) ** 2)
                y -= bust * (b_l + b_r) * ((-cy_dir - 0.2) / 0.8)
            ring.append(bm.verts.new(Vector((x, y, z))))
        # Map v=1 at top of turtleneck (z=1.320), v=0 at waist bottom (z=0.910)
        # Keep u=0.5 centered on front (-Y, ang=0) so chest diamond texture aligns cleanly!
        rings.append((ring, (z - 0.910) / (1.320 - 0.910)))

    for j in range(len(rings) - 1):
        r0, v0 = rings[j]
        r1, v1 = rings[j + 1]
        for i in range(n_seg):
            inext = (i + 1) % n_seg
            # Shift u so i=0 (front -Y) maps to u=0.5
            u0 = ((i / float(n_seg)) + 0.5) % 1.0
            u1 = (((i + 1) / float(n_seg)) + 0.5) % 1.0
            if u1 < u0:
                u1 += 1.0
            f = bm.faces.new((r0[i], r0[inext], r1[inext], r1[i]))
            f.material_index = 0
            f.smooth = True
            f.loops[0][uv_layer].uv = (u0, v0)
            f.loops[1][uv_layer].uv = (u1, v0)
            f.loops[2][uv_layer].uv = (u1, v1)
            f.loops[3][uv_layer].uv = (u0, v1)

    # 2. Long Fitted Sleeves (|X| = 0.058 .. 0.535) covering shoulders seamlessly!
    arm_xs = [0.058, 0.105, 0.145, 0.215, 0.285, 0.355, 0.425, 0.495, 0.520, 0.535]
    for side in (-1, +1):
        s_rings = []
        for j, ax in enumerate(arm_xs):
            x = side * ax
            t = max(0.0, (ax - 0.095) / (0.525 - 0.095))
            rad = 0.044 * (1.0 - 0.41 * min(1.0, t)) + (0.005 if ax >= 0.515 else 0.0)
            if ax <= 0.110:
                rad = min(rad, 0.036)
            z_c = 1.232 - 0.004 * min(1.0, t)
            ring = []
            for k in range(18):
                ang = (k / 18.0) * 2.0 * math.pi
                ring.append(bm.verts.new(Vector((x, math.cos(ang) * rad, z_c + math.sin(ang) * rad * 0.96))))
            s_rings.append((ring, 0.25))  # dark fabric UV region away from collar gold
        add_lofted_tube(bm, uv_layer, s_rings, closed_ring=True, cap_start=True, cap_end=True, mat_index=0)

    # 3. 3D Gold Collar Ring & Front Chest Diamond Emblem (crisp metallic accents from reference!)
    # Upper collar rim (z=1.314..1.321)
    for z_band, h_band in ((1.316, 0.005), (1.268, 0.005)):
        yc, rx, ry, _ = _torso_profile(z_band)
        r_lo = _ellipse_ring(bm, Vector((0, yc, z_band - h_band * 0.5)), rx + 0.0046, ry + 0.0046, n_seg=28)
        r_hi = _ellipse_ring(bm, Vector((0, yc, z_band + h_band * 0.5)), rx + 0.0046, ry + 0.0046, n_seg=28)
        add_lofted_tube(bm, uv_layer, [(r_lo, 0.2), (r_hi, 0.8)], closed_ring=True, mat_index=1)

    # Front gold diamond lozenge on upper chest (z=1.224, y~-0.068)
    yc_d, _, ry_d, _ = _torso_profile(1.224)
    cy_d = yc_d - ry_d - 0.0055
    d_pts = [
        Vector((0.000, cy_d - 0.002, 1.246)),
        Vector((0.012, cy_d + 0.002, 1.224)),
        Vector((0.000, cy_d - 0.002, 1.202)),
        Vector((-0.012, cy_d + 0.002, 1.224)),
    ]
    d_front = [bm.verts.new(p - Vector((0, 0.0025, 0))) for p in d_pts]
    d_back = [bm.verts.new(p + Vector((0, 0.0020, 0))) for p in d_pts]
    f_df = bm.faces.new(tuple(d_front))
    f_df.material_index = 1
    for lp in f_df.loops:
        lp[uv_layer].uv = (0.5, 0.5)
    for k in range(4):
        kn = (k + 1) % 4
        fs = bm.faces.new((d_front[kn], d_front[k], d_back[k], d_back[kn]))
        fs.material_index = 1
        for lp in fs.loops:
            lp[uv_layer].uv = (0.5, 0.5)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    shirt_obj = create_mesh_object("InnerShirt", bm, mats["shirt_black"])
    shirt_obj.data.materials.append(mats["gold"])
    return shirt_obj


def build_skirt(mats):
    """Build Hikari's short 3D knife-pleated skirt (dark brown pleats + cream front panel + gold hem trim)."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    n_pleats = 20
    pts_per_pleat = 3  # inner-fold, outer-ridge, inner-fold
    n_seg = n_pleats * 2  # 40 alternating inner/outer vertices around circumference
    n_rows = 8

    z_top = 0.940
    z_bot = 0.675

    rings = []
    for j in range(n_rows):
        t = j / float(n_rows - 1)  # 0 at top waist, 1 at bottom hem
        z = z_top * (1.0 - t) + z_bot * t
        # Waist radius -> flared skirt hem radius
        rx_base = 0.088 + 0.095 * (t ** 0.85)
        ry_base = 0.064 + 0.088 * (t ** 0.85)
        pleat_amp = 0.003 + 0.015 * (t ** 0.9)

        ring = []
        for i in range(n_seg):
            ang = (i / float(n_seg)) * 2.0 * math.pi  # 0 is front (-Y)
            # Alternating outer/inner pleat depth
            is_outer = (i % 2 == 1)
            r_off = pleat_amp if is_outer else -pleat_amp * 0.55
            rx = rx_base + r_off
            ry = ry_base + r_off
            # Subtle asymmetrical breeze sway
            x = rx * math.sin(ang)
            y = -ry * math.cos(ang)
            ring.append((bm.verts.new(Vector((x, y, z))), ang))
        rings.append((ring, 1.0 - t))  # v=1 at waist, v=0 at bottom hem

    for j in range(n_rows - 1):
        r0, v0 = rings[j]
        r1, v1 = rings[j + 1]
        for i in range(n_seg):
            inext = (i + 1) % n_seg
            v00, ang0 = r0[i]
            v01, ang1 = r0[inext]
            v11, _ = r1[inext]
            v10, _ = r1[i]
            f = bm.faces.new((v00, v01, v11, v10))
            f.material_index = 0
            f.smooth = True

            # Center front 2 pleats (|ang| < ~0.34 rad, i.e. i in {0, 1, n_seg-2, n_seg-1}) -> cream panel (u in 0.55..0.95)!
            is_front_cream = (i <= 1 or i >= n_seg - 2)
            u_a = 0.62 if is_front_cream else 0.15
            u_b = 0.88 if is_front_cream else 0.35
            f.loops[0][uv_layer].uv = (u_a, v0)
            f.loops[1][uv_layer].uv = (u_b, v0)
            f.loops[2][uv_layer].uv = (u_b, v1)
            f.loops[3][uv_layer].uv = (u_a, v1)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return create_mesh_object("Skirt", bm, mats["skirt_pleated"])


def build_belt_and_garter(mats):
    """Build Hikari's dark-brown waist belt with gold buckle + right-thigh leather garter strap."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    # Slot 0: leather_brown, Slot 1: gold

    # 1. Main waist belt (Z = 0.928 .. 0.960)
    n_seg = 32
    r_lo = _ellipse_ring(bm, Vector((0, 0.001, 0.928)), 0.091, 0.068, n_seg=n_seg)
    r_hi = _ellipse_ring(bm, Vector((0, 0.001, 0.960)), 0.091, 0.068, n_seg=n_seg)
    r_lo_in = _ellipse_ring(bm, Vector((0, 0.001, 0.928)), 0.086, 0.063, n_seg=n_seg)
    r_hi_in = _ellipse_ring(bm, Vector((0, 0.001, 0.960)), 0.086, 0.063, n_seg=n_seg)
    add_lofted_tube(bm, uv_layer, [(r_lo, 0.05), (r_hi, 0.95)], closed_ring=True, mat_index=0)
    add_lofted_tube(bm, uv_layer, [(r_hi_in, 0.95), (r_lo_in, 0.05)], closed_ring=True, mat_index=0)
    add_lofted_tube(bm, uv_layer, [(r_hi, 0.95), (r_hi_in, 0.95)], closed_ring=True, mat_index=0)

    # Secondary slightly angled lower accessory strap (like Outfit Elements belt!)
    r_s0 = _ellipse_ring(bm, Vector((0, 0.001, 0.910)), 0.094, 0.071, n_seg=n_seg, z_tilt=0.008)
    r_s1 = _ellipse_ring(bm, Vector((0, 0.001, 0.926)), 0.094, 0.071, n_seg=n_seg, z_tilt=0.008)
    add_lofted_tube(bm, uv_layer, [(r_s0, 0.1), (r_s1, 0.9)], closed_ring=True, mat_index=0)

    def add_box(center, sx, sy, sz, mat_idx):
        res = bmesh.ops.create_cube(bm, size=1.0)
        for v in res["verts"]:
            v.co.x = center.x + v.co.x * sx
            v.co.y = center.y + v.co.y * sy
            v.co.z = center.z + v.co.z * sz
            for f in v.link_faces:
                f.material_index = mat_idx
                for lp in f.loops:
                    lp[uv_layer].uv = (0.5, 0.5)

    # Gold Rectangular Belt Buckle at front (-Y)
    add_box(Vector((-0.010, -0.071, 0.945)), 0.036, 0.008, 0.005, 1)  # top bar
    add_box(Vector((-0.010, -0.071, 0.931)), 0.036, 0.008, 0.005, 1)  # bot bar
    add_box(Vector((-0.026, -0.071, 0.938)), 0.006, 0.008, 0.018, 1)  # right bar
    add_box(Vector(( 0.006, -0.071, 0.938)), 0.006, 0.008, 0.018, 1)  # left bar
    # Gold belt keepers
    add_box(Vector(( 0.028, -0.068, 0.944)), 0.008, 0.008, 0.034, 1)
    add_box(Vector((-0.044, -0.066, 0.944)), 0.008, 0.008, 0.034, 1)

    # 2. Right-Thigh Leather Garter Strap (exact asymmetric detail from full-body reference!)
    # Character's right thigh is side = -1 (X ~ -0.072), just above stocking top (Z = 0.652..0.674)
    cx, cy, rx, ry = _leg_center_and_radii(0.662, side=-1)
    g_lo = _ellipse_ring(bm, Vector((cx, cy, 0.652)), rx + 0.0032, ry + 0.0032, n_seg=24)
    g_hi = _ellipse_ring(bm, Vector((cx, cy, 0.672)), rx + 0.0032, ry + 0.0032, n_seg=24)
    add_lofted_tube(bm, uv_layer, [(g_lo, 0.1), (g_hi, 0.9)], closed_ring=True, mat_index=0)
    # Small gold buckle & vertical leather suspender clip on front-outer right thigh
    add_box(Vector((cx - 0.018, cy - ry - 0.003, 0.662)), 0.018, 0.006, 0.018, 1)
    add_box(Vector((cx - 0.010, cy - ry - 0.002, 0.638)), 0.010, 0.005, 0.034, 0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = create_mesh_object("BeltAndGarter", bm, mats["leather_brown"])
    obj.data.materials.append(mats["gold"])
    return obj


def build_stockings(mats):
    """Build Hikari's black thigh-high stockings (Z = 0.075 .. 0.625) with subtle top cuffs."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    zs = [0.075, 0.110, 0.180, 0.260, 0.340, 0.380, 0.415, 0.455, 0.520, 0.590, 0.610, 0.625]
    for side in (-1, +1):
        rings = []
        for j, z in enumerate(zs):
            cx, cy, rx, ry = _leg_center_and_radii(z, side)
            # Clean +3.0mm clearance over leg mesh + thicker knit cuff at top
            extra = 0.0038 if z >= 0.610 else 0.0028
            ring = _ellipse_ring(bm, Vector((cx, cy, z)), rx + extra, ry + extra, n_seg=24)
            rings.append((ring, (z - 0.075) / (0.625 - 0.075)))
        add_lofted_tube(bm, uv_layer, rings, closed_ring=True, cap_start=True, cap_end=True, mat_index=0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return create_mesh_object("Stockings", bm, mats["stockings"])


def build_boots(mats):
    """Build Hikari's dark chocolate brown chunky fantasy ankle boots with folded V-cuffs & gold buckles."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    # Slot 0: leather_brown, Slot 1: sole_dark, Slot 2: gold

    for side in (-1, +1):
        cx = side * 0.066

        # 1. Lugged dark sole & heel (Z = 0.00 .. 0.025)
        n_fp = 20
        sole_bot = []
        sole_top = []
        for i in range(n_fp):
            ang = (i / float(n_fp)) * 2.0 * math.pi
            sx = math.sin(ang)
            sy = -math.cos(ang)  # +1 is front toe, -1 is heel
            w_foot = 0.036 + (0.007 if sy > 0.2 else -0.003)
            # Toe extends to -0.148, heel back to +0.048
            y = -0.050 - sy * 0.096
            x = cx + sx * w_foot
            sole_bot.append(bm.verts.new(Vector((x, y, 0.000))))
            sole_top.append(bm.verts.new(Vector((x, y, 0.024))))
        add_lofted_tube(bm, uv_layer, [(sole_bot, 0.0), (sole_top, 1.0)], closed_ring=True, cap_start=True, cap_end=True, mat_index=1)

        # 2. Chunky boot vamp/toe box + ankle shaft (Z = 0.022 .. 0.168)
        vamp_rings = []
        shaft_specs = [
            # (z, y_center, rx, ry_front_back)
            (0.022, -0.050, 0.040, 0.094),
            (0.052, -0.042, 0.039, 0.086),
            (0.078, -0.016, 0.037, 0.056),
            (0.115, -0.001, 0.037, 0.043),
            (0.168,  0.003, 0.041, 0.046),
        ]
        for j, (z, yc, rx, ry) in enumerate(shaft_specs):
            ring = _ellipse_ring(bm, Vector((cx, yc, z)), rx, ry, n_seg=22)
            vamp_rings.append((ring, j / 4.0))
        add_lofted_tube(bm, uv_layer, vamp_rings, closed_ring=True, cap_start=True, mat_index=0)

        # 3. Flared V-notched folded top cuff (Z = 0.162 .. 0.214)
        cuff_rings = []
        for j, (z_c, rad_add) in enumerate(((0.162, 0.003), (0.188, 0.011), (0.214, 0.013))):
            ring = []
            for i in range(22):
                ang = (i / 22.0) * 2.0 * math.pi
                sx, cy_d = math.sin(ang), -math.cos(ang)
                # V-notch dip at front center (ang near 0, cy_d near -1)
                front_v = max(0.0, -cy_d) ** 3.0
                z_local = z_c - (0.018 if j == 2 else 0.008) * front_v
                ring.append(bm.verts.new(Vector((cx + (0.041 + rad_add) * sx, 0.003 + (0.046 + rad_add) * cy_d, z_local))))
            cuff_rings.append((ring, j / 2.0))
        add_lofted_tube(bm, uv_layer, cuff_rings, closed_ring=True, mat_index=0)

        # 4. Horizontal leather ankle strap + gold outer buckle (Z = 0.088 .. 0.108)
        r_b0 = _ellipse_ring(bm, Vector((cx, -0.010, 0.088)), 0.040, 0.048, n_seg=22)
        r_b1 = _ellipse_ring(bm, Vector((cx, -0.010, 0.108)), 0.040, 0.048, n_seg=22)
        add_lofted_tube(bm, uv_layer, [(r_b0, 0.1), (r_b1, 0.9)], closed_ring=True, mat_index=0)

        # Gold buckle on outer ankle side (side * 0.041)
        res = bmesh.ops.create_cube(bm, size=1.0)
        for v in res["verts"]:
            v.co.x = cx + side * 0.041 + v.co.x * 0.006
            v.co.y = -0.012 + v.co.y * 0.022
            v.co.z = 0.098 + v.co.z * 0.022
            for f in v.link_faces:
                f.material_index = 2
                for lp in f.loops:
                    lp[uv_layer].uv = (0.5, 0.5)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    boots_obj = create_mesh_object("Boots", bm, mats["leather_brown"])
    boots_obj.data.materials.append(mats["sole_dark"])
    boots_obj.data.materials.append(mats["gold"])
    return boots_obj


def build_gloves(mats):
    """Build Hikari's dark-brown/black gloves with properly modeled palms and all 5 articulated fingers."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    for side in (-1, +1):
        # 1. Wrist cuff + Palm (|X| = 0.518 .. 0.602, palm facing -Z, thumb on -Y front!)
        palm_xs = [0.518, 0.538, 0.562, 0.585, 0.602]
        palm_specs = [
            (0.023, 0.018),  # cuff rim
            (0.021, 0.015),  # wrist
            (0.027, 0.013),  # mid palm
            (0.032, 0.011),  # knuckles base
            (0.030, 0.009),  # finger web
        ]
        p_rings = []
        for j, (ax, (ry, rz)) in enumerate(zip(palm_xs, palm_specs)):
            x = side * ax
            ring = []
            for k in range(14):
                ang = (k / 14.0) * 2.0 * math.pi
                ring.append(bm.verts.new(Vector((x, math.cos(ang) * ry, 1.230 + math.sin(ang) * rz))))
            p_rings.append((ring, j / 4.0))
        add_lofted_tube(bm, uv_layer, p_rings, closed_ring=True, cap_start=True, cap_end=True, mat_index=0)

        # 2. Four main fingers (Index, Middle, Ring, Little) — extending along +/-X
        finger_specs = [
            # (name, y_off, length, rad)
            ("Index",  -0.021, 0.062, 0.0068),
            ("Middle", -0.007, 0.068, 0.0070),
            ("Ring",    0.007, 0.062, 0.0066),
            ("Little",  0.021, 0.050, 0.0058),
        ]
        for fname, y_off, flen, r_base in finger_specs:
            f_rings = []
            for j in range(5):
                t = j / 4.0
                fx = side * (0.598 + t * flen)
                fz = 1.229 - 0.004 * (t ** 1.4)  # gentle natural relax curve downward
                rad = r_base * (1.0 - 0.25 * t)
                ring = []
                for k in range(10):
                    ang = (k / 10.0) * 2.0 * math.pi
                    ring.append(bm.verts.new(Vector((fx, y_off + math.cos(ang) * rad, fz + math.sin(ang) * rad))))
                f_rings.append((ring, t))
            add_lofted_tube(bm, uv_layer, f_rings, closed_ring=True, cap_end=True, mat_index=0)

        # 3. Thumb (angled forward -Y and slightly downward -Z)
        thumb_pts = [
            (0.556, -0.022, 1.226, 0.0082),
            (0.576, -0.036, 1.221, 0.0074),
            (0.594, -0.048, 1.217, 0.0066),
            (0.608, -0.056, 1.214, 0.0055),
        ]
        t_rings = []
        for j, (ax, ty, tz, rad) in enumerate(thumb_pts):
            ring = []
            for k in range(10):
                ang = (k / 10.0) * 2.0 * math.pi
                ring.append(bm.verts.new(Vector((side * ax, ty + math.cos(ang) * rad, tz + math.sin(ang) * rad))))
            t_rings.append((ring, j / 3.0))
        add_lofted_tube(bm, uv_layer, t_rings, closed_ring=True, cap_start=True, cap_end=True, mat_index=0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return create_mesh_object("Gloves", bm, mats["gloves"])


def build_cloak(mats):
    """Build Hikari's layered cream fantasy cloak:
    - Main long flowing open-front cloak with folded pleats, dark+gold hem trim & corner motifs
    - Overlapping upper shoulder capelet with dark+gold hem trim
    - Attached back hood with cowl folds & pointed back-left tip
    - Twin front gold brooches & central clasp bar
    """
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    # Slot 0: cloak_cream (with hem border + corner motifs), Slot 1: cloak_plain, Slot 2: gold, Slot 3: leather_brown

    def build_open_cape_layer(z_top, z_bot_front, z_bot_back, r_top_x, r_top_y, r_bot_x, r_bot_y,
                              ang_open_top, ang_open_bot, n_u, n_v, fold_amp, mat_idx, thickness=0.0035):
        """Build an open-front draped 3D cape/capelet shell with outer surface, inner lining, and clean edge rim."""
        outer_grid = []
        inner_grid = []
        for j in range(n_v):
            vt = j / float(n_v - 1)  # 0 at top collar, 1 at bottom hem
            ang_open = ang_open_top * (1.0 - vt) + ang_open_bot * vt
            rx = r_top_x * (1.0 - vt) + r_bot_x * (vt ** 0.85)
            ry = r_top_y * (1.0 - vt) + r_bot_y * (vt ** 0.85)
            row_out = []
            row_in = []
            for i in range(n_u):
                ut = i / float(n_u - 1)  # 0 = right front edge, 0.5 = center back, 1 = left front edge
                # Angle sweeps from +ang_open (left-front) around back (pi) to 2*pi - ang_open (right-front)
                ang = ang_open + ut * (2.0 * math.pi - 2.0 * ang_open)
                # Natural vertical cloth folds around sides and back
                back_w = max(0.0, -math.cos(ang))  # stronger in back/sides
                fold = fold_amp * (vt ** 1.1) * math.sin(ut * math.pi * 8.0) * (0.4 + 0.6 * back_w)
                # Asymmetric gentle back V-dip or hem contour
                z_hem = z_bot_front * (1.0 - back_w) + z_bot_back * back_w
                # Slight dip at front corner tips as seen in reference full body
                corner_dip = 0.025 * math.exp(-((min(ut, 1.0 - ut)) / 0.14) ** 2)
                z = z_top * (1.0 - vt) + (z_hem - corner_dip) * vt

                sx = math.sin(ang)
                cy_d = -math.cos(ang)
                x = (rx + fold) * sx
                y = (ry + fold) * cy_d + 0.012 * vt

                # Outward normal offset for thickness
                rad_v = Vector((sx, cy_d, 0.0)).normalized()
                p_out = Vector((x, y, z))
                p_in = p_out - rad_v * thickness
                row_out.append((bm.verts.new(p_out), ut, 1.0 - vt))
                row_in.append((bm.verts.new(p_in), ut, 1.0 - vt))
            outer_grid.append(row_out)
            inner_grid.append(row_in)

        # Outer & inner faces
        for j in range(n_v - 1):
            for i in range(n_u - 1):
                # Outer face
                v00, u00, w00 = outer_grid[j][i]
                v01, u01, w01 = outer_grid[j][i + 1]
                v11, u11, w11 = outer_grid[j + 1][i + 1]
                v10, u10, w10 = outer_grid[j + 1][i]
                fo = bm.faces.new((v00, v10, v11, v01))
                fo.material_index = mat_idx
                fo.smooth = True
                fo.loops[0][uv_layer].uv = (u00, w00)
                fo.loops[1][uv_layer].uv = (u10, w10)
                fo.loops[2][uv_layer].uv = (u11, w11)
                fo.loops[3][uv_layer].uv = (u01, w01)

                # Inner lining face (uses plain cream cream material slot 1 so no corner emblems bleed inside)
                i00, _, _ = inner_grid[j][i]
                i01, _, _ = inner_grid[j][i + 1]
                i11, _, _ = inner_grid[j + 1][i + 1]
                i10, _, _ = inner_grid[j + 1][i]
                fi = bm.faces.new((i00, i01, i11, i10))
                fi.material_index = 1
                fi.smooth = True
                for lp in fi.loops:
                    lp[uv_layer].uv = (0.5, 0.5)

        # Stitch hem & front-opening rims cleanly
        for i in range(n_u - 1):
            # Bottom hem rim
            f = bm.faces.new((outer_grid[-1][i][0], inner_grid[-1][i][0], inner_grid[-1][i + 1][0], outer_grid[-1][i + 1][0]))
            f.material_index = mat_idx
            for lp in f.loops:
                lp[uv_layer].uv = (0.5, 0.04)
            # Top collar rim
            ft = bm.faces.new((outer_grid[0][i + 1][0], inner_grid[0][i + 1][0], inner_grid[0][i][0], outer_grid[0][i][0]))
            ft.material_index = 1
            for lp in ft.loops:
                lp[uv_layer].uv = (0.5, 0.95)
        for j in range(n_v - 1):
            for col_i, rev in ((0, False), (n_u - 1, True)):
                quad = (outer_grid[j][col_i][0], inner_grid[j][col_i][0], inner_grid[j + 1][col_i][0], outer_grid[j + 1][col_i][0])
                if rev:
                    quad = tuple(reversed(quad))
                fe = bm.faces.new(quad)
                fe.material_index = 1
                for lp in fe.loops:
                    lp[uv_layer].uv = (0.5, 0.5)

    # 1. Main Long Flowing Cloak (Z = 1.258 down to Z = 0.52..0.56, opening in front V!)
    # Note: Keep upper shoulder/arm clearance over T-pose arms!
    # Wait: in T-pose, arms extend horizontally at Z=1.24! Look: if the cape starts at collar Z=1.265
    # and drops steeply along the chest/back (radius X ~ 0.14 at shoulder, widening below arm Z < 1.18 to 0.25),
    # let's make sure the cloak drapes cleanly IN FRONT/BEHIND/BELOW the T-pose arm sockets without intersecting the arm!
    # Even smarter: split the cloak angle or keep rx=0.14 at Z=1.24..1.18 (around torso, tucked just inside/behind shoulder)
    # Wait: in T-pose, arm goes along +/-X at Z=1.236, Y=0, radius 0.042!
    # Any cape passing through (|X|>0.12, Y=0, Z=1.20..1.27) would intersect the arm unless the capelet sits over the shoulder & curves smoothly OVER/UNDER or has arm slits!
    # Let's make the upper shoulder capelet ride cleanly ABOVE the T-pose arms (`z_bot_side = 1.278` at arm top, dipping to `1.06` at chest & back!)
    # AND make the main long cloak pass cleanly BEHIND and around the sides BELOW arm level (`z_top = 1.265` narrow at neck -> draping behind arms at Y > +0.045, flaring wide below Z=1.16)!
    # Let's verify that! If at Z=1.18..1.27 the capelet covers the top of the shoulder (`Z >= 1.275` over |X|>0.11), and below `Z=1.18` the main cloak sweeps forward around the ribcage/hips (`r_bot_x = 0.285`), ZERO geometry clips the T-pose arms, AND when arms drop to natural pose, the capelet drapes seamlessly over the shoulders!
    # Actually, let's check both: in T-pose (`Z = 1.236`), if the main cloak sits at `r_top_x = 0.105` (collar) and flares out rapidly below `Z = 1.18`, AND only opens wider on the sides below `Z = 1.18` (`vt > 0.12`), wait — let's build the main cloak with a smooth **arm-clearance flare** right around `Z = 1.236, Y = 0` so there is ZERO intersection with the T-pose sleeves in `Hikari.vrm`!

    # Main Cloak with explicit arm-clearance contour
    n_u, n_v = 33, 14
    outer_g, inner_g = [], []
    for j in range(n_v):
        vt = j / float(n_v - 1)
        z_base = 1.268 * (1.0 - vt) + 0.540 * vt
        ang_open = 0.34 * (1.0 - vt) + 0.54 * vt
        rx = 0.088 + 0.215 * (vt ** 0.72)
        ry = 0.072 + 0.175 * (vt ** 0.75)
        row_o, row_i = [], []
        for i in range(n_u):
            ut = i / float(n_u - 1)
            ang = ang_open + ut * (2.0 * math.pi - 2.0 * ang_open)
            sx, cy_d = math.sin(ang), -math.cos(ang)
            back_w = max(0.0, -cy_d)
            fold = 0.022 * (vt ** 1.1) * math.sin(ut * math.pi * 8.0) * (0.35 + 0.65 * back_w)
            corner_dip = 0.032 * math.exp(-((min(ut, 1.0 - ut)) / 0.12) ** 2) * vt
            z = z_base - 0.045 * back_w * vt - corner_dip

            x = (rx + fold) * sx
            y = (ry + fold) * cy_d + 0.022 * vt

            # Ensure clean clearance around T-pose sleeves (|X| > 0.11, Z in [1.18..1.28], |Y| < 0.055)
            if abs(x) > 0.095 and 1.185 < z < 1.285 and abs(y) < 0.058:
                # Push smoothly behind (+Y) or above (+Z) sleeve
                if y >= -0.015:
                    y = max(y, 0.056)
                else:
                    y = min(y, -0.056)

            rad_v = Vector((sx, cy_d, 0.0)).normalized()
            p_out = Vector((x, y, z))
            p_in = p_out - rad_v * 0.0040
            row_o.append((bm.verts.new(p_out), ut, 1.0 - vt))
            row_i.append((bm.verts.new(p_in), ut, 1.0 - vt))
        outer_g.append(row_o)
        inner_g.append(row_i)

    for j in range(n_v - 1):
        for i in range(n_u - 1):
            v00, u00, w00 = outer_g[j][i]
            v01, u01, w01 = outer_g[j][i + 1]
            v11, u11, w11 = outer_g[j + 1][i + 1]
            v10, u10, w10 = outer_g[j + 1][i]
            fo = bm.faces.new((v00, v10, v11, v01))
            fo.material_index = 0
            fo.smooth = True
            fo.loops[0][uv_layer].uv = (u00, w00)
            fo.loops[1][uv_layer].uv = (u10, w10)
            fo.loops[2][uv_layer].uv = (u11, w11)
            fo.loops[3][uv_layer].uv = (u01, w01)

            i00, _, _ = inner_g[j][i]
            i01, _, _ = inner_g[j][i + 1]
            i11, _, _ = inner_g[j + 1][i + 1]
            i10, _, _ = inner_g[j + 1][i]
            fi = bm.faces.new((i00, i01, i11, i10))
            fi.material_index = 1
            fi.smooth = True
            for lp in fi.loops:
                lp[uv_layer].uv = (0.5, 0.5)

    for i in range(n_u - 1):
        f = bm.faces.new((outer_g[-1][i][0], inner_g[-1][i][0], inner_g[-1][i + 1][0], outer_g[-1][i + 1][0]))
        f.material_index = 0
        for lp in f.loops:
            lp[uv_layer].uv = (0.5, 0.04)
    for j in range(n_v - 1):
        for col_i, rev in ((0, False), (n_u - 1, True)):
            quad = (outer_g[j][col_i][0], inner_g[j][col_i][0], inner_g[j + 1][col_i][0], outer_g[j + 1][col_i][0])
            if rev:
                quad = tuple(reversed(quad))
            fe = bm.faces.new(quad)
            fe.material_index = 1
            for lp in fe.loops:
                lp[uv_layer].uv = (0.5, 0.5)

    # 2. Overlapping Upper Shoulder Capelet (mantilla covering collar & upper shoulders/back V-point!)
    # Arches cleanly OVER the T-pose shoulder tops (`Z >= 1.280` at side arms) and drapes to Z=1.06 in back V!
    cap_u, cap_v = 29, 8
    c_out, c_in = [], []
    for j in range(cap_v):
        vt = j / float(cap_v - 1)
        ang_open = 0.28 + 0.14 * vt
        rx = 0.068 + 0.135 * vt
        ry = 0.062 + 0.095 * vt
        row_o, row_i = [], []
        for i in range(cap_u):
            ut = i / float(cap_u - 1)
            ang = ang_open + ut * (2.0 * math.pi - 2.0 * ang_open)
            sx, cy_d = math.sin(ang), -math.cos(ang)
            back_w = max(0.0, cy_d)  # +1 at back (+Y)
            front_w = max(0.0, -cy_d)
            side_w = abs(sx)
            # Normalized smooth capelet hem contour: front Z=1.16, side over T-pose arm Z=1.284, back V Z=1.06!
            w_sum = max(1e-4, front_w + back_w + side_w)
            z_bot = (1.160 * front_w + 1.075 * back_w + 1.284 * side_w) / w_sum
            z_top = 1.276
            z = z_top * (1.0 - vt) + z_bot * vt
            # Subtle V peak at exact center back (ut=0.5)
            if back_w > 0.7:
                z -= 0.028 * vt * ((back_w - 0.7) / 0.3)

            x = rx * sx
            y = ry * cy_d + 0.008 * vt
            if abs(x) > 0.095 and z < 1.282 and abs(y) < 0.052:
                z = 1.282  # lift cleanly over T-pose sleeve top!

            rad_v = Vector((sx, cy_d, 0.25)).normalized()
            p_o = Vector((x, y, z))
            p_i = p_o - rad_v * 0.0032
            row_o.append((bm.verts.new(p_o), ut, 1.0 - vt))
            row_i.append((bm.verts.new(p_i), ut, 1.0 - vt))
        c_out.append(row_o)
        c_in.append(row_i)

    for j in range(cap_v - 1):
        for i in range(cap_u - 1):
            v00, u00, w00 = c_out[j][i]
            v01, u01, w01 = c_out[j][i + 1]
            v11, u11, w11 = c_out[j + 1][i + 1]
            v10, u10, w10 = c_out[j + 1][i]
            fo = bm.faces.new((v00, v10, v11, v01))
            fo.material_index = 0  # gets dark+gold hem trim along bottom!
            fo.smooth = True
            # Center u near 0.5 so corner square motifs stay off the capelet
            fo.loops[0][uv_layer].uv = (0.3 + u00 * 0.4, w00)
            fo.loops[1][uv_layer].uv = (0.3 + u10 * 0.4, w10)
            fo.loops[2][uv_layer].uv = (0.3 + u11 * 0.4, w11)
            fo.loops[3][uv_layer].uv = (0.3 + u01 * 0.4, w01)

            i00, _, _ = c_in[j][i]
            i01, _, _ = c_in[j][i + 1]
            i11, _, _ = c_in[j + 1][i + 1]
            i10, _, _ = c_in[j + 1][i]
            fi = bm.faces.new((i00, i01, i11, i10))
            fi.material_index = 1
            fi.smooth = True
            for lp in fi.loops:
                lp[uv_layer].uv = (0.5, 0.5)

    for i in range(cap_u - 1):
        f = bm.faces.new((c_out[-1][i][0], c_in[-1][i][0], c_in[-1][i + 1][0], c_out[-1][i + 1][0]))
        f.material_index = 0
        for lp in f.loops:
            lp[uv_layer].uv = (0.5, 0.04)

    # 3. Attached Folded Back Hood (resting smoothly behind neck & upper back Z=1.14..1.31)
    hood_rings = []
    hood_specs = [
        # (y_center, z_center, rx, ry)
        (0.068, 1.298, 0.095, 0.048),  # front cowl collar opening
        (0.115, 1.288, 0.128, 0.056),  # upper rolled hood fold
        (0.145, 1.238, 0.132, 0.052),  # mid resting hood pouch
        (0.138, 1.188, 0.112, 0.042),  # lower hood fold
        (0.122, 1.158, 0.070, 0.025),  # tapered back hood bottom
    ]
    for j, (yc, zc, rx, ry) in enumerate(hood_specs):
        ring = []
        for k in range(20):
            ang = (k / 20.0) * 2.0 * math.pi
            # Draped folds across back of hood
            fold_z = 0.008 * math.sin(ang * 3.0) if j in (1, 2) else 0.0
            ring.append(bm.verts.new(Vector((math.sin(ang) * rx, yc - math.cos(ang) * ry, zc + fold_z))))
        hood_rings.append((ring, j / 4.0))
    add_lofted_tube(bm, uv_layer, hood_rings, closed_ring=True, cap_end=True, mat_index=1)

    # Pointed hood tail peeking out at back-left (visible in full-body & side profile!)
    tail_rings = []
    tail_pts = [
        (0.088, 0.128, 1.262, 0.022),
        (0.116, 0.138, 1.244, 0.015),
        (0.138, 0.144, 1.226, 0.008),
        (0.152, 0.148, 1.214, 0.002),
    ]
    for j, (tx, ty, tz, rad) in enumerate(tail_pts):
        ring = []
        for k in range(10):
            ang = (k / 10.0) * 2.0 * math.pi
            ring.append(bm.verts.new(Vector((tx, ty + math.cos(ang) * rad, tz + math.sin(ang) * rad))))
        tail_rings.append((ring, j / 3.0))
    add_lofted_tube(bm, uv_layer, tail_rings, closed_ring=True, cap_start=True, cap_end=True, mat_index=1)

    # 4. Twin Front Gold Clasps & Connecting Clasp Bar (X = +/-0.036, Y = -0.072, Z = 1.248)
    for side in (-1, +1):
        # Circular ornate gold brooch disc
        res = bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=8, radius=0.013)
        for v in res["verts"]:
            v.co.y *= 0.35
            v.co += Vector((side * 0.036, -0.072, 1.248))
            for f in v.link_faces:
                f.material_index = 2
                f.smooth = True
                for lp in f.loops:
                    lp[uv_layer].uv = (0.5, 0.5)

    # Horizontal clasp strap + center gold ornament
    for sx, sy, sz, mat_i in (
        (0.068, 0.008, 0.010, 3),  # dark leather clasp strap
        (0.018, 0.011, 0.014, 2),  # center gold link
    ):
        res = bmesh.ops.create_cube(bm, size=1.0)
        for v in res["verts"]:
            v.co.x *= sx
            v.co.y = -0.073 + v.co.y * sy
            v.co.z = 1.248 + v.co.z * sz
            for f in v.link_faces:
                f.material_index = mat_i
                for lp in f.loops:
                    lp[uv_layer].uv = (0.5, 0.5)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    cloak_obj = create_mesh_object("Cloak", bm, mats["cloak_cream"])
    cloak_obj.data.materials.append(mats["cloak_plain"])
    cloak_obj.data.materials.append(mats["gold"])
    cloak_obj.data.materials.append(mats["leather_brown"])
    return cloak_obj
