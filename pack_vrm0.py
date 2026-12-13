"""Package a Blender-exported glTF 2.0 .glb into a spec-compliant VRM 0.x (.vrm) file."""

import json
import os
import struct


def _read_glb(path):
    with open(path, "rb") as f:
        data = f.read()
    magic, version, length = struct.unpack_from("<III", data, 0)
    if magic != 0x46546C67 or version != 2:
        raise ValueError(f"Invalid GLB header in {path}")
    offset = 12
    json_bytes = None
    bin_bytes = b""
    while offset < len(data):
        chunk_len, chunk_type = struct.unpack_from("<II", data, offset)
        offset += 8
        chunk_data = data[offset : offset + chunk_len]
        offset += chunk_len
        if chunk_type == 0x4E4F534A:  # JSON
            json_bytes = chunk_data
        elif chunk_type == 0x004E4942:  # BIN
            bin_bytes = chunk_data
    gltf = json.loads(json_bytes.decode("utf-8"))
    return gltf, bin_bytes


def _write_glb(path, gltf, bin_bytes):
    json_raw = json.dumps(gltf, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    # Pad JSON chunk to 4-byte boundary with spaces (0x20)
    json_pad = (-len(json_raw)) % 4
    json_chunk = json_raw + (b" " * json_pad)

    # Pad BIN chunk to 4-byte boundary with zeros (0x00)
    bin_pad = (-len(bin_bytes)) % 4
    bin_chunk = bin_bytes + (b"\x00" * bin_pad)

    total_len = 12 + 8 + len(json_chunk) + (8 + len(bin_chunk) if len(bin_chunk) > 0 else 0)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total_len))
        f.write(struct.pack("<II", len(json_chunk), 0x4E4F534A))
        f.write(json_chunk)
        if len(bin_chunk) > 0:
            f.write(struct.pack("<II", len(bin_chunk), 0x004E4942))
            f.write(bin_chunk)


def _find_target_names(mesh_obj):
    """Extract morph target names from glTF mesh or primitive extras."""
    if "extras" in mesh_obj and "targetNames" in mesh_obj["extras"]:
        return list(mesh_obj["extras"]["targetNames"])
    for prim in mesh_obj.get("primitives", []):
        if "extras" in prim and "targetNames" in prim["extras"]:
            return list(prim["extras"]["targetNames"])
    return []


def _build_mtoon_material(mat_dict):
    """Create a VRM/MToon materialProperties entry matching a glTF PBR material."""
    name = mat_dict.get("name", "Material")
    pbr = mat_dict.get("pbrMetallicRoughness", {})
    base_tex = pbr.get("baseColorTexture", {})
    tex_idx = base_tex.get("index", None)
    double_sided = bool(mat_dict.get("doubleSided", False))

    # Disable outline on eyes, sclera, lashes, brows, mouth interior; subtle thin outline elsewhere
    no_outline = any(k in name for k in ("Iris", "Sclera", "Lash", "Brow", "Mouth"))
    is_skin = any(k in name for k in ("Skin", "Ear"))

    shade_color = [0.88, 0.80, 0.78, 1.0] if is_skin else (
        [1.0, 1.0, 1.0, 1.0] if no_outline else [0.80, 0.78, 0.76, 1.0]
    )

    tex_props = {}
    if tex_idx is not None:
        tex_props["_MainTex"] = tex_idx
        tex_props["_ShadeTexture"] = tex_idx

    return {
        "name": name,
        "shader": "VRM/MToon",
        "renderQueue": 2000,
        "floatProperties": {
            "_Cutoff": 0.5,
            "_Color": 0.0,
            "_ShadeShift": -0.08,
            "_ShadeToony": 0.78,
            "_LightColorAttenuation": 0.0,
            "_IndirectLightIntensity": 0.20,
            "_RimLightingMix": 0.0,
            "_RimFresnelPower": 1.0,
            "_RimLift": 0.0,
            "_OutlineWidthMode": 0.0 if no_outline else 1.0,
            "_OutlineWidth": 0.0 if no_outline else 0.06,
            "_OutlineScaledMaxDistance": 1.0,
            "_OutlineColorMode": 1.0,
            "_OutlineLightingMix": 0.85,
            "_UvAnimScrollX": 0.0,
            "_UvAnimScrollY": 0.0,
            "_UvAnimRotation": 0.0,
            "_MToonVersion": 38.0,
            "_DebugMode": 0.0,
            "_BlendMode": 0.0,
            "_OutlineCullMode": 1.0,
            "_CullMode": 0.0 if double_sided else 2.0,
            "_SrcBlend": 1.0,
            "_DstBlend": 0.0,
            "_ZWrite": 1.0,
            "_ReceiveShadowRate": 1.0,
            "_ShadingGradeRate": 1.0,
            "_BumpScale": 1.0,
        },
        "vectorProperties": {
            "_Color": [1.0, 1.0, 1.0, 1.0],
            "_ShadeColor": shade_color,
            "_EmissionColor": [0.0, 0.0, 0.0, 1.0],
            "_RimColor": [0.0, 0.0, 0.0, 1.0],
            "_OutlineColor": [0.16, 0.13, 0.11, 1.0],
            "_MainTex_ST": [1.0, 1.0, 0.0, 0.0],
        },
        "textureProperties": tex_props,
        "keywordMap": {
            "_NORMALMAP": False,
            "_ALPHATEST_ON": False,
            "_ALPHABLEND_ON": False,
            "_ALPHAPREMULTIPLY_ON": False,
            "MTOON_OUTLINE_NONE": no_outline,
            "MTOON_OUTLINE_WIDTH_WORLD": not no_outline,
            "MTOON_OUTLINE_WIDTH_SCREEN": False,
            "MTOON_OUTLINE_COLOR_FIXED": False,
            "MTOON_OUTLINE_COLOR_MIXED": not no_outline,
        },
        "tagMap": {
            "RenderType": "Opaque",
        },
    }


def convert_glb_to_vrm0(glb_path, vrm_path, bone_map):
    """Inject complete VRM 0.x extension block into a Blender-exported .glb and save as .vrm."""
    gltf, bin_bytes = _read_glb(glb_path)

    nodes = gltf.get("nodes", [])
    meshes = gltf.get("meshes", [])
    materials = gltf.get("materials", [])

    node_by_name = {n.get("name"): i for i, n in enumerate(nodes) if "name" in n}
    mesh_by_node_name = {}
    for n in nodes:
        if "mesh" in n and "name" in n:
            mesh_by_node_name[n["name"]] = n["mesh"]

    # 1. Humanoid Bones
    human_bones = []
    for vrm_bone, arm_bone in bone_map.items():
        if arm_bone not in node_by_name:
            raise KeyError(f"Armature bone '{arm_bone}' missing from exported glTF nodes!")
        human_bones.append({
            "bone": vrm_bone,
            "node": node_by_name[arm_bone],
            "useDefaultValues": True,
        })

    # 2. FirstPerson & MeshAnnotations
    mesh_annotations = []
    for node_name, mesh_idx in mesh_by_node_name.items():
        flag = "ThirdPersonOnly" if any(k in node_name for k in ("Head", "Hair", "Eye_")) else "Auto"
        mesh_annotations.append({
            "mesh": mesh_idx,
            "firstPersonFlag": flag,
        })

    std_curve = [0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0, 0.0]
    first_person = {
        "firstPersonBone": node_by_name["head"],
        "firstPersonBoneOffset": {"x": 0.0, "y": 0.082, "z": -0.065},
        "meshAnnotations": mesh_annotations,
        "lookAtTypeName": "Bone",
        "lookAtHorizontalInner": {"curve": std_curve, "xRange": 90.0, "yRange": 8.0},
        "lookAtHorizontalOuter": {"curve": std_curve, "xRange": 90.0, "yRange": 10.0},
        "lookAtVerticalDown": {"curve": std_curve, "xRange": 90.0, "yRange": 8.0},
        "lookAtVerticalUp": {"curve": std_curve, "xRange": 90.0, "yRange": 8.0},
    }

    # 3. BlendShapeMaster (map Head & Eye shape keys to VRM 0.x presets)
    head_mesh_idx = mesh_by_node_name["Head"]
    eye_l_mesh_idx = mesh_by_node_name["Eye_L"]
    eye_r_mesh_idx = mesh_by_node_name["Eye_R"]

    head_targets = {name: i for i, name in enumerate(_find_target_names(meshes[head_mesh_idx]))}
    eyel_targets = {name: i for i, name in enumerate(_find_target_names(meshes[eye_l_mesh_idx]))}
    eyer_targets = {name: i for i, name in enumerate(_find_target_names(meshes[eye_r_mesh_idx]))}

    def make_group(display_name, preset_name, sk_name=None, is_binary=False):
        binds = []
        if sk_name:
            if sk_name in head_targets:
                binds.append({"mesh": head_mesh_idx, "index": head_targets[sk_name], "weight": 100})
            if sk_name in eyel_targets:
                binds.append({"mesh": eye_l_mesh_idx, "index": eyel_targets[sk_name], "weight": 100})
            if sk_name in eyer_targets:
                binds.append({"mesh": eye_r_mesh_idx, "index": eyer_targets[sk_name], "weight": 100})
        return {
            "name": display_name,
            "presetName": preset_name,
            "binds": binds,
            "materialValues": [],
            "isBinary": is_binary,
        }

    blend_shape_groups = [
        make_group("Neutral", "neutral", None),
        make_group("A", "a", "A"),
        make_group("I", "i", "I"),
        make_group("U", "u", "U"),
        make_group("E", "e", "E"),
        make_group("O", "o", "O"),
        make_group("Blink", "blink", "Blink"),
        make_group("Blink_L", "blink_l", "Blink_L"),
        make_group("Blink_R", "blink_r", "Blink_R"),
        make_group("Joy", "joy", "Joy"),
        make_group("Angry", "angry", "Angry"),
        make_group("Sorrow", "sorrow", "Sorrow"),
        make_group("Fun", "fun", "Fun"),
    ]

    # 4. SecondaryAnimation (Spring Bones + Body Colliders)
    collider_groups = []
    collider_specs = [
        ("head", [{"offset": {"x": 0.0, "y": 0.095, "z": 0.0}, "radius": 0.095}]),
        ("upperChest", [{"offset": {"x": 0.0, "y": 0.04, "z": 0.0}, "radius": 0.098}]),
        ("hips", [{"offset": {"x": 0.0, "y": 0.02, "z": 0.0}, "radius": 0.102}]),
        ("leftUpperLeg", [{"offset": {"x": 0.0, "y": -0.14, "z": 0.0}, "radius": 0.062}]),
        ("rightUpperLeg", [{"offset": {"x": 0.0, "y": -0.14, "z": 0.0}, "radius": 0.062}]),
    ]
    for bname, colls in collider_specs:
        if bname in node_by_name:
            collider_groups.append({"node": node_by_name[bname], "colliders": colls})

    def spring_group(comment, root_bones, stiff=1.1, grav=0.18, drag=0.45, hit=0.02, col_idxs=None):
        bones = [node_by_name[b] for b in root_bones if b in node_by_name]
        if not bones:
            return None
        return {
            "comment": comment,
            "stiffiness": stiff,
            "gravityPower": grav,
            "gravityDir": {"x": 0.0, "y": -1.0, "z": 0.0},
            "dragForce": drag,
            "center": -1,
            "hitRadius": hit,
            "bones": bones,
            "colliderGroups": col_idxs if col_idxs is not None else [],
        }

    bone_groups = [
        spring_group("Hair_Front_Side", ["HairFront_L_0", "HairFront_R_0", "HairSide_L_0", "HairSide_R_0"], 1.3, 0.12, 0.45, 0.02, [0, 1]),
        spring_group("Hair_Back", ["HairBack_L_0", "HairBack_C_0", "HairBack_R_0"], 1.1, 0.18, 0.45, 0.02, [0, 1]),
        spring_group("Ahoge", ["Ahoge_0"], 1.5, 0.05, 0.42, 0.015, []),
        spring_group("Skirt", ["Skirt_F", "Skirt_B", "Skirt_L", "Skirt_R"], 1.4, 0.25, 0.50, 0.03, [2, 3, 4]),
        spring_group("Cloak", ["Cloak_L_0", "Cloak_R_0", "Cloak_B_0", "Hood_0"], 0.95, 0.30, 0.48, 0.03, [1, 2, 3, 4]),
    ]
    bone_groups = [bg for bg in bone_groups if bg is not None]

    # 5. MaterialProperties (VRM/MToon)
    mat_props = [_build_mtoon_material(m) for m in materials]

    # 6. Assemble VRM 0.0 Root Extension
    vrm_ext = {
        "exporterVersion": "HikariBlenderVRM0-1.0",
        "specVersion": "0.0",
        "meta": {
            "title": "Hikari",
            "version": "1.0",
            "author": "Udita Gupta / Antigravity",
            "contactInformation": "",
            "reference": "",
            "allowedUserName": "Everyone",
            "violentUssageName": "Disallow",
            "sexualUssageName": "Disallow",
            "commercialUssageName": "Allow",
            "otherPermissionUrl": "",
            "licenseName": "Other",
            "otherLicenseUrl": "",
        },
        "humanoid": {
            "humanBones": human_bones,
            "armStretch": 0.05,
            "legStretch": 0.05,
            "upperArmTwist": 0.5,
            "lowerArmTwist": 0.5,
            "upperLegTwist": 0.5,
            "lowerLegTwist": 0.5,
            "feetSpacing": 0.0,
            "hasTranslationDoF": False,
        },
        "firstPerson": first_person,
        "blendShapeMaster": {
            "blendShapeGroups": blend_shape_groups,
        },
        "secondaryAnimation": {
            "boneGroups": bone_groups,
            "colliderGroups": collider_groups,
        },
        "materialProperties": mat_props,
    }

    gltf.setdefault("extensionsUsed", [])
    if "VRM" not in gltf["extensionsUsed"]:
        gltf["extensionsUsed"].append("VRM")
    gltf.setdefault("extensions", {})["VRM"] = vrm_ext

    _write_glb(vrm_path, gltf, bin_bytes)
    print(f"Successfully packaged VRM 0.x -> {vrm_path} ({os.path.getsize(vrm_path)} bytes)")
