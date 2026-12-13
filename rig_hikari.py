"""Build VRM 0.x humanoid skeleton, spring bones, and smooth skin weights for Hikari."""

import math
import bpy
from mathutils import Vector


# Standard VRM 0.0 bone mapping: (vrm_bone_name -> armature_bone_name)
VRM0_BONE_MAP = {
    "hips": "hips",
    "spine": "spine",
    "chest": "chest",
    "upperChest": "upperChest",
    "neck": "neck",
    "head": "head",
    "leftEye": "leftEye",
    "rightEye": "rightEye",
    "leftShoulder": "leftShoulder",
    "leftUpperArm": "leftUpperArm",
    "leftLowerArm": "leftLowerArm",
    "leftHand": "leftHand",
    "rightShoulder": "rightShoulder",
    "rightUpperArm": "rightUpperArm",
    "rightLowerArm": "rightLowerArm",
    "rightHand": "rightHand",
    "leftUpperLeg": "leftUpperLeg",
    "leftLowerLeg": "leftLowerLeg",
    "leftFoot": "leftFoot",
    "leftToes": "leftToes",
    "rightUpperLeg": "rightUpperLeg",
    "rightLowerLeg": "rightLowerLeg",
    "rightFoot": "rightFoot",
    "rightToes": "rightToes",
    "leftThumbProximal": "leftThumbProximal",
    "leftThumbIntermediate": "leftThumbIntermediate",
    "leftThumbDistal": "leftThumbDistal",
    "leftIndexProximal": "leftIndexProximal",
    "leftIndexIntermediate": "leftIndexIntermediate",
    "leftIndexDistal": "leftIndexDistal",
    "leftMiddleProximal": "leftMiddleProximal",
    "leftMiddleIntermediate": "leftMiddleIntermediate",
    "leftMiddleDistal": "leftMiddleDistal",
    "leftRingProximal": "leftRingProximal",
    "leftRingIntermediate": "leftRingIntermediate",
    "leftRingDistal": "leftRingDistal",
    "leftLittleProximal": "leftLittleProximal",
    "leftLittleIntermediate": "leftLittleIntermediate",
    "leftLittleDistal": "leftLittleDistal",
    "rightThumbProximal": "rightThumbProximal",
    "rightThumbIntermediate": "rightThumbIntermediate",
    "rightThumbDistal": "rightThumbDistal",
    "rightIndexProximal": "rightIndexProximal",
    "rightIndexIntermediate": "rightIndexIntermediate",
    "rightIndexDistal": "rightIndexDistal",
    "rightMiddleProximal": "rightMiddleProximal",
    "rightMiddleIntermediate": "rightMiddleIntermediate",
    "rightMiddleDistal": "rightMiddleDistal",
    "rightRingProximal": "rightRingProximal",
    "rightRingIntermediate": "rightRingIntermediate",
    "rightRingDistal": "rightRingDistal",
    "rightLittleProximal": "rightLittleProximal",
    "rightLittleIntermediate": "rightLittleIntermediate",
    "rightLittleDistal": "rightLittleDistal",
}


def create_armature():
    """Create Hikari's complete VRM 0.x humanoid + spring bone Armature in Blender T-pose (-Y front)."""
    arm_data = bpy.data.armatures.new("Armature")
    arm_obj = bpy.data.objects.new("Armature", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    eb = arm_data.edit_bones

    def add_bone(name, head, tail, parent=None, connected=False, roll=0.0):
        b = eb.new(name)
        b.head = Vector(head)
        b.tail = Vector(tail)
        if parent is not None:
            b.parent = parent
            b.use_connect = connected
        b.roll = roll
        return b

    # Spine & Head
    b_hips = add_bone("hips", (0, 0, 0.850), (0, 0, 0.925))
    b_spine = add_bone("spine", (0, 0, 0.925), (0, 0, 1.035), b_hips, True)
    b_chest = add_bone("chest", (0, 0, 1.035), (0, 0, 1.150), b_spine, True)
    b_uchest = add_bone("upperChest", (0, 0, 1.150), (0, 0, 1.265), b_chest, True)
    b_neck = add_bone("neck", (0, 0.004, 1.265), (0, 0.004, 1.345), b_uchest, True)
    b_head = add_bone("head", (0, 0.004, 1.345), (0, 0.004, 1.560), b_neck, True)

    # Eyes
    add_bone("leftEye", (+0.0365, -0.072, 1.4268), (+0.0365, -0.095, 1.4268), b_head)
    add_bone("rightEye", (-0.0365, -0.072, 1.4268), (-0.0365, -0.095, 1.4268), b_head)

    # Arms & Fingers (T-pose along +/-X)
    for prefix, s in (("left", +1.0), ("right", -1.0)):
        b_sh = add_bone(f"{prefix}Shoulder", (s * 0.030, 0, 1.234), (s * 0.118, 0, 1.234), b_uchest)
        b_ua = add_bone(f"{prefix}UpperArm", (s * 0.118, 0, 1.234), (s * 0.335, 0, 1.232), b_sh, True)
        b_la = add_bone(f"{prefix}LowerArm", (s * 0.335, 0, 1.232), (s * 0.535, 0, 1.230), b_ua, True)
        b_hd = add_bone(f"{prefix}Hand", (s * 0.535, 0, 1.230), (s * 0.600, 0, 1.230), b_la, True)

        # Thumb
        t0 = add_bone(f"{prefix}ThumbProximal", (s * 0.556, -0.022, 1.226), (s * 0.576, -0.036, 1.221), b_hd)
        t1 = add_bone(f"{prefix}ThumbIntermediate", (s * 0.576, -0.036, 1.221), (s * 0.594, -0.048, 1.217), t0, True)
        add_bone(f"{prefix}ThumbDistal", (s * 0.594, -0.048, 1.217), (s * 0.610, -0.058, 1.214), t1, True)

        # 4 Fingers
        f_defs = [
            ("Index", -0.021, 0.062),
            ("Middle", -0.007, 0.068),
            ("Ring", 0.007, 0.062),
            ("Little", 0.021, 0.050),
        ]
        for fname, fy, flen in f_defs:
            x0 = s * 0.598
            x1 = s * (0.598 + flen * 0.42)
            x2 = s * (0.598 + flen * 0.74)
            x3 = s * (0.598 + flen * 1.02)
            p0 = add_bone(f"{prefix}{fname}Proximal", (x0, fy, 1.229), (x1, fy, 1.228), b_hd)
            p1 = add_bone(f"{prefix}{fname}Intermediate", (x1, fy, 1.228), (x2, fy, 1.227), p0, True)
            add_bone(f"{prefix}{fname}Distal", (x2, fy, 1.227), (x3, fy, 1.225), p1, True)

    # Legs & Feet
    for prefix, s in (("left", +1.0), ("right", -1.0)):
        b_ul = add_bone(f"{prefix}UpperLeg", (s * 0.074, 0, 0.805), (s * 0.070, 0.003, 0.430), b_hips)
        b_ll = add_bone(f"{prefix}LowerLeg", (s * 0.070, 0.003, 0.430), (s * 0.066, 0.0, 0.075), b_ul, True)
        b_ft = add_bone(f"{prefix}Foot", (s * 0.066, 0.0, 0.075), (s * 0.066, -0.085, 0.024), b_ll, True)
        add_bone(f"{prefix}Toes", (s * 0.066, -0.085, 0.024), (s * 0.066, -0.145, 0.024), b_ft, True)

    # Secondary Spring Bones (Hair, Ahoge, Skirt, Cloak, Hood)
    # Hair spring chains (parented to Head)
    hair_chains = {
        "HairFront_L": [(+0.028, -0.085, 1.500), (+0.032, -0.098, 1.460), (+0.034, -0.102, 1.418)],
        "HairFront_R": [(-0.028, -0.085, 1.500), (-0.032, -0.098, 1.460), (-0.034, -0.102, 1.418)],
        "HairSide_L":  [(+0.082, -0.035, 1.475), (+0.095, -0.042, 1.400), (+0.105, -0.045, 1.325)],
        "HairSide_R":  [(-0.082, -0.035, 1.475), (-0.095, -0.042, 1.400), (-0.105, -0.045, 1.325)],
        "HairBack_L":  [(+0.065, +0.075, 1.475), (+0.078, +0.088, 1.395), (+0.085, +0.095, 1.305)],
        "HairBack_C":  [( 0.000, +0.095, 1.475), ( 0.000, +0.108, 1.390), ( 0.000, +0.115, 1.295)],
        "HairBack_R":  [(-0.065, +0.075, 1.475), (-0.078, +0.088, 1.395), (-0.085, +0.095, 1.305)],
        "Ahoge":       [( 0.000,  0.000, 1.564), (+0.020, +0.003, 1.610), (+0.060, +0.012, 1.595)],
    }
    for cname, pts in hair_chains.items():
        b0 = add_bone(f"{cname}_0", pts[0], pts[1], b_head)
        add_bone(f"{cname}_1", pts[1], pts[2], b0, True)

    # Skirt spring bones (parented to hips)
    skirt_chains = {
        "Skirt_F": [( 0.000, -0.088, 0.900), ( 0.000, -0.155, 0.675)],
        "Skirt_B": [( 0.000, +0.088, 0.900), ( 0.000, +0.155, 0.675)],
        "Skirt_L": [(+0.098,  0.000, 0.900), (+0.180,  0.000, 0.675)],
        "Skirt_R": [(-0.098,  0.000, 0.900), (-0.180,  0.000, 0.675)],
    }
    for cname, (p0, p1) in skirt_chains.items():
        add_bone(cname, p0, p1, b_hips)

    # Cloak & Hood spring bones (parented to upperChest)
    cloak_chains = {
        "Cloak_L": [(+0.120, +0.020, 1.150), (+0.210, +0.030, 0.860), (+0.280, +0.040, 0.540)],
        "Cloak_R": [(-0.120, +0.020, 1.150), (-0.210, +0.030, 0.860), (-0.280, +0.040, 0.540)],
        "Cloak_B": [( 0.000, +0.105, 1.150), ( 0.000, +0.165, 0.850), ( 0.000, +0.230, 0.505)],
    }
    for cname, pts in cloak_chains.items():
        b0 = add_bone(f"{cname}_0", pts[0], pts[1], b_uchest)
        add_bone(f"{cname}_1", pts[1], pts[2], b0, True)
    add_bone("Hood_0", (0.0, 0.100, 1.275), (0.0, 0.145, 1.160), b_uchest)

    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj


def _smooth_band(val, a, b):
    """0 below a, 1 above b, smoothstep in between."""
    if val <= a:
        return 0.0
    if val >= b:
        return 1.0
    t = (val - a) / (b - a)
    return t * t * (3.0 - 2.0 * t)


def _set_weights(obj, bone_weights_fn):
    """Assign normalized (max 4 influences) vertex weights to `obj` via `bone_weights_fn(co)`."""
    # Remove any old groups except if we want fresh clean mapping
    obj.vertex_groups.clear()
    vg_cache = {}

    def get_vg(name):
        if name not in vg_cache:
            vg_cache[name] = obj.vertex_groups.new(name=name)
        return vg_cache[name]

    for v in obj.data.vertices:
        w_dict = bone_weights_fn(v.index, v.co)
        # Filter positive weights, keep top 4, normalize to 1.0
        items = sorted([(k, float(val)) for k, val in w_dict.items() if val > 1e-4], key=lambda x: -x[1])[:4]
        total = sum(val for _, val in items)
        if total <= 1e-6:
            items = [("hips", 1.0)]
            total = 1.0
        for bname, val in items:
            get_vg(bname).add([v.index], val / total, "REPLACE")


def _torso_or_limb_weights(co):
    """Smooth weight assignment for Body, InnerShirt, Stockings, Boots, Belt."""
    x, y, z = co.x, co.y, co.z

    # Arms (|X| > 0.112 and Z > 1.15)
    if abs(x) > 0.105 and z > 1.140:
        side = "left" if x > 0 else "right"
        ax = abs(x)
        if ax < 0.145:
            t = _smooth_band(ax, 0.105, 0.145)
            return {f"{side}Shoulder": 1.0 - t, f"{side}UpperArm": t}
        elif ax < 0.315:
            return {f"{side}UpperArm": 1.0}
        elif ax < 0.355:
            t = _smooth_band(ax, 0.315, 0.355)
            return {f"{side}UpperArm": 1.0 - t, f"{side}LowerArm": t}
        elif ax < 0.515:
            return {f"{side}LowerArm": 1.0}
        else:
            t = _smooth_band(ax, 0.515, 0.542)
            return {f"{side}LowerArm": 1.0 - t, f"{side}Hand": t}

    # Legs & Feet (Z < 0.835)
    if z < 0.835:
        side = "left" if x >= 0 else "right"
        if z < 0.055:
            # Foot + Toes
            t_toe = _smooth_band(-y, 0.065, 0.100)
            return {f"{side}Foot": 1.0 - t_toe, f"{side}Toes": t_toe}
        elif z < 0.095:
            t = _smooth_band(z, 0.055, 0.095)
            return {f"{side}Foot": 1.0 - t, f"{side}LowerLeg": t}
        elif z < 0.405:
            return {f"{side}LowerLeg": 1.0}
        elif z < 0.455:
            t = _smooth_band(z, 0.405, 0.455)
            return {f"{side}LowerLeg": 1.0 - t, f"{side}UpperLeg": t}
        elif z < 0.775:
            return {f"{side}UpperLeg": 1.0}
        else:
            t = _smooth_band(z, 0.775, 0.835)
            return {f"{side}UpperLeg": 1.0 - t, "hips": t}

    # Torso & Neck
    if z < 0.910:
        return {"hips": 1.0}
    elif z < 0.945:
        t = _smooth_band(z, 0.910, 0.945)
        return {"hips": 1.0 - t, "spine": t}
    elif z < 1.015:
        return {"spine": 1.0}
    elif z < 1.055:
        t = _smooth_band(z, 1.015, 1.055)
        return {"spine": 1.0 - t, "chest": t}
    elif z < 1.130:
        return {"chest": 1.0}
    elif z < 1.170:
        t = _smooth_band(z, 1.130, 1.170)
        return {"chest": 1.0 - t, "upperChest": t}
    elif z < 1.250:
        # Blend slightly into shoulders near |X| > 0.075
        if abs(x) > 0.075:
            side = "left" if x > 0 else "right"
            ts = _smooth_band(abs(x), 0.075, 0.115) * 0.65
            return {"upperChest": 1.0 - ts, f"{side}Shoulder": ts}
        return {"upperChest": 1.0}
    elif z < 1.280:
        t = _smooth_band(z, 1.250, 1.280)
        return {"upperChest": 1.0 - t, "neck": t}
    elif z < 1.335:
        return {"neck": 1.0}
    else:
        t = _smooth_band(z, 1.335, 1.360)
        return {"neck": 1.0 - t, "head": t}


def _glove_weights(co):
    """Exact articulated hand + 5-finger weights for Gloves mesh."""
    x, y, z = co.x, co.y, co.z
    side = "left" if x >= 0 else "right"
    ax = abs(x)

    if ax < 0.534:
        t = _smooth_band(ax, 0.518, 0.534)
        return {f"{side}LowerArm": 1.0 - t, f"{side}Hand": t}

    # Thumb region (front -Y, ax in [0.548..0.618], y < -0.020)
    if y < -0.022 and ax < 0.618:
        d = (-y - 0.022) + (ax - 0.556) * 0.8
        if d < 0.022:
            t = _smooth_band(d, 0.008, 0.022)
            return {f"{side}Hand": 1.0 - t, f"{side}ThumbProximal": t}
        elif d < 0.044:
            t = _smooth_band(d, 0.022, 0.044)
            return {f"{side}ThumbProximal": 1.0 - t, f"{side}ThumbIntermediate": t}
        else:
            t = _smooth_band(d, 0.044, 0.062)
            return {f"{side}ThumbIntermediate": 1.0 - t, f"{side}ThumbDistal": t}

    if ax < 0.594:
        return {f"{side}Hand": 1.0}

    # 4 main fingers based on Y coordinate
    if y < -0.014:
        fname, flen = "Index", 0.062
    elif y < 0.000:
        fname, flen = "Middle", 0.068
    elif y < 0.014:
        fname, flen = "Ring", 0.062
    else:
        fname, flen = "Little", 0.050

    ft = max(0.0, (ax - 0.596) / flen)
    if ft < 0.38:
        t = _smooth_band(ft, 0.0, 0.15)
        return {f"{side}Hand": 1.0 - t, f"{side}{fname}Proximal": t}
    elif ft < 0.72:
        t = _smooth_band(ft, 0.38, 0.50)
        return {f"{side}{fname}Proximal": 1.0 - t, f"{side}{fname}Intermediate": t}
    else:
        t = _smooth_band(ft, 0.72, 0.82)
        return {f"{side}{fname}Intermediate": 1.0 - t, f"{side}{fname}Distal": t}


def _hair_weights_preserving_groups(hair_obj, arm_obj):
    """Map Hair's pre-tagged spring-bone vertex groups into Armature bone names cleanly."""
    # Pre-existing vertex groups on hair_obj: Head, HairFront_L/R, HairSide_L/R, HairBack_L/C/R, Ahoge
    # Map each vertex's weight in e.g. HairSide_L -> split smoothly across HairSide_L_0 and HairSide_L_1!
    n_verts = len(hair_obj.data.vertices)
    vg_names = [vg.name for vg in hair_obj.vertex_groups]

    # Collect per-vertex existing weights
    per_vert = [{} for _ in range(n_verts)]
    for v in hair_obj.data.vertices:
        for g in v.groups:
            gname = vg_names[g.group]
            per_vert[v.index][gname] = g.weight

    hair_obj.vertex_groups.clear()
    vg_out = {}

    def add_w(vi, bname, w):
        if w <= 1e-4:
            return
        if bname not in vg_out:
            vg_out[bname] = hair_obj.vertex_groups.new(name=bname)
        vg_out[bname].add([vi], w, "REPLACE")

    for v in hair_obj.data.vertices:
        vi = v.index
        src = per_vert[vi]
        w_dict = {}
        for gname, w in src.items():
            if gname == "Head":
                w_dict["head"] = w_dict.get("head", 0.0) + w
            else:
                # Split chain weight between _0 (upper) and _1 (tip)
                if gname == "Ahoge":
                    t_tip = _smooth_band(v.co.z, 1.595, 1.612)
                else:
                    t_tip = _smooth_band(1.400 - v.co.z, 0.0, 0.095)
                w_dict[f"{gname}_0"] = w_dict.get(f"{gname}_0", 0.0) + w * (1.0 - t_tip)
                w_dict[f"{gname}_1"] = w_dict.get(f"{gname}_1", 0.0) + w * t_tip

        items = sorted([(k, val) for k, val in w_dict.items() if val > 1e-4], key=lambda x: -x[1])[:4]
        tot = sum(val for _, val in items) or 1.0
        for bname, val in items:
            add_w(vi, bname, val / tot)


def rig_all(arm_obj, objs_dict):
    """Parent all meshes to Armature, add Armature modifiers, and compute all skin weights."""
    # 1. Head
    _set_weights(objs_dict["Head"], lambda vi, co: (
        {"head": 1.0} if co.z >= 1.338 else {"head": _smooth_band(co.z, 1.318, 1.338), "neck": 1.0 - _smooth_band(co.z, 1.318, 1.338)}
    ))

    # 2. Eyes (100% locked to leftEye / rightEye bones!)
    _set_weights(objs_dict["Eye_L"], lambda vi, co: {"leftEye": 1.0})
    _set_weights(objs_dict["Eye_R"], lambda vi, co: {"rightEye": 1.0})

    # 3. Hair (head + spring chains)
    _hair_weights_preserving_groups(objs_dict["Hair"], arm_obj)

    # 4. Body, InnerShirt, Stockings, Boots, BeltAndGarter
    for key in ("Body", "InnerShirt", "Stockings", "Boots", "BeltAndGarter"):
        _set_weights(objs_dict[key], lambda vi, co: _torso_or_limb_weights(co))

    # 5. Gloves
    _set_weights(objs_dict["Gloves"], lambda vi, co: _glove_weights(co))

    # 6. Skirt (hips + 4 directional skirt spring bones)
    def skirt_w(vi, co):
        sway = _smooth_band(0.915 - co.z, 0.0, 0.220) * 0.85
        if sway < 0.02:
            return {"hips": 1.0}
        ang = math.atan2(co.x, -co.y)  # 0=front, pi=back, +pi/2=left, -pi/2=right
        wf = max(0.0, math.cos(ang))
        wb = max(0.0, -math.cos(ang))
        wl = max(0.0, math.sin(ang))
        wr = max(0.0, -math.sin(ang))
        w = {"hips": 1.0 - sway}
        for bn, bv in (("Skirt_F", wf), ("Skirt_B", wb), ("Skirt_L", wl), ("Skirt_R", wr)):
            if bv > 0.02:
                w[bn] = sway * bv
        return w

    _set_weights(objs_dict["Skirt"], skirt_w)

    # 7. Cloak (upperChest + cloak spring bones + hood)
    def cloak_w(vi, co):
        # Hood region at back upper (z > 1.15, y > 0.065 and |x| < 0.16)
        if co.z > 1.145 and co.y > 0.065 and abs(co.x) < 0.165:
            th = _smooth_band(co.y, 0.065, 0.115) * 0.65
            return {"upperChest": 1.0 - th, "Hood_0": th}
        # Upper collar/shoulders/clasp stay anchored to upperChest
        if co.z >= 1.14:
            return {"upperChest": 1.0}
        # Below Z=1.14, blend smoothly into Cloak_L, Cloak_R, Cloak_B chains
        t_drop = _smooth_band(1.14 - co.z, 0.0, 0.56)
        t_tip = _smooth_band(0.88 - co.z, 0.0, 0.32)
        w_spring = t_drop * 0.88
        w = {"upperChest": 1.0 - w_spring}
        wl = max(0.0, co.x / 0.22)
        wr = max(0.0, -co.x / 0.22)
        wb = max(0.0, co.y / 0.18)
        tot = wl + wr + wb + 1e-5
        for cname, cv in (("Cloak_L", wl / tot), ("Cloak_R", wr / tot), ("Cloak_B", wb / tot)):
            if cv > 0.02:
                w[f"{cname}_0"] = w_spring * cv * (1.0 - t_tip)
                w[f"{cname}_1"] = w_spring * cv * t_tip
        return w

    _set_weights(objs_dict["Cloak"], cloak_w)

    # Parent every mesh to Armature & attach Armature modifier
    for name, obj in objs_dict.items():
        obj.parent = arm_obj
        mod = obj.modifiers.new(name="Armature", type="ARMATURE")
        mod.object = arm_obj
        mod.use_vertex_groups = True
