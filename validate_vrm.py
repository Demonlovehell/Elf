"""Automated VRM 0.x compliance and integrity validator for Hikari.vrm."""

import json
import math
import os
import struct
import sys


REQUIRED_VRM0_BONES = [
    "hips", "spine", "chest", "neck", "head",
    "leftUpperArm", "leftLowerArm", "leftHand",
    "rightUpperArm", "rightLowerArm", "rightHand",
    "leftUpperLeg", "leftLowerLeg", "leftFoot",
    "rightUpperLeg", "rightLowerLeg", "rightFoot",
]

RECOMMENDED_VRM0_BONES = [
    "upperChest", "leftShoulder", "rightShoulder", "leftEye", "rightEye", "leftToes", "rightToes",
    "leftThumbProximal", "leftThumbIntermediate", "leftThumbDistal",
    "leftIndexProximal", "leftIndexIntermediate", "leftIndexDistal",
    "leftMiddleProximal", "leftMiddleIntermediate", "leftMiddleDistal",
    "leftRingProximal", "leftRingIntermediate", "leftRingDistal",
    "leftLittleProximal", "leftLittleIntermediate", "leftLittleDistal",
    "rightThumbProximal", "rightThumbIntermediate", "rightThumbDistal",
    "rightIndexProximal", "rightIndexIntermediate", "rightIndexDistal",
    "rightMiddleProximal", "rightMiddleIntermediate", "rightMiddleDistal",
    "rightRingProximal", "rightRingIntermediate", "rightRingDistal",
    "rightLittleProximal", "rightLittleIntermediate", "rightLittleDistal",
]


def read_vrm(path):
    with open(path, "rb") as f:
        data = f.read()
    assert len(data) >= 20, "File too small"
    magic, version, total_len = struct.unpack_from("<III", data, 0)
    assert magic == 0x46546C67, f"Bad GLB magic: {hex(magic)}"
    assert version == 2, f"Bad GLB version: {version}"
    assert total_len == len(data), f"Length mismatch: {total_len} != {len(data)}"

    offset = 12
    json_chunk = None
    bin_chunk = b""
    while offset < len(data):
        clen, ctype = struct.unpack_from("<II", data, offset)
        offset += 8
        cdata = data[offset : offset + clen]
        offset += clen
        if ctype == 0x4E4F534A:
            json_chunk = cdata
        elif ctype == 0x004E4942:
            bin_chunk = cdata
    assert json_chunk is not None, "Missing JSON chunk"
    return json.loads(json_chunk.decode("utf-8")), bin_chunk


def _quat_rotate(q, v):
    """Rotate 3D vector v by glTF quaternion q=[x, y, z, w]."""
    qx, qy, qz, qw = q
    vx, vy, vz = v
    # t = 2 * cross(q.xyz, v)
    tx = 2.0 * (qy * vz - qz * vy)
    ty = 2.0 * (qz * vx - qx * vz)
    tz = 2.0 * (qx * vy - qy * vx)
    return (
        vx + qw * tx + (qy * tz - qz * ty),
        vy + qw * ty + (qz * tx - qx * tz),
        vz + qw * tz + (qx * ty - qy * tx),
    )


def _quat_mul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
        aw * bw - ax * bx - ay * by - az * bz,
    )


def compute_node_world_positions(gltf):
    nodes = gltf.get("nodes", [])
    parents = {}
    for idx, n in enumerate(nodes):
        for ch in n.get("children", []):
            parents[ch] = idx

    cache = {}

    def world_xform(idx):
        if idx in cache:
            return cache[idx]
        n = nodes[idx]
        t = tuple(n.get("translation", [0.0, 0.0, 0.0]))
        r = tuple(n.get("rotation", [0.0, 0.0, 0.0, 1.0]))
        s = tuple(n.get("scale", [1.0, 1.0, 1.0]))
        if idx in parents:
            pt, pr = world_xform(parents[idx])
            st = (t[0], t[1], t[2])
            rt = _quat_rotate(pr, st)
            wt = (pt[0] + rt[0], pt[1] + rt[1], pt[2] + rt[2])
            wr = _quat_mul(pr, r)
        else:
            wt, wr = t, r
        cache[idx] = (wt, wr)
        return wt, wr

    return {i: world_xform(i)[0] for i in range(len(nodes))}


def validate(vrm_path):
    gltf, bin_chunk = read_vrm(vrm_path)
    print(f"Loaded {vrm_path} ({os.path.getsize(vrm_path) / (1024*1024):.2f} MB)")

    assert "VRM" in gltf.get("extensionsUsed", []), "Missing 'VRM' in extensionsUsed"
    vrm = gltf.get("extensions", {}).get("VRM")
    assert vrm is not None, "Missing extensions.VRM"
    assert vrm.get("specVersion") == "0.0", f"Expected specVersion 0.0, got {vrm.get('specVersion')}"

    # Meta check
    meta = vrm.get("meta", {})
    assert meta.get("title") == "Hikari", f"Unexpected title: {meta.get('title')}"
    for k in ("allowedUserName", "violentUssageName", "sexualUssageName", "commercialUssageName", "licenseName"):
        assert k in meta, f"Missing meta.{k}"

    # Humanoid check
    hb_list = vrm.get("humanoid", {}).get("humanBones", [])
    hb_map = {item["bone"]: item["node"] for item in hb_list}
    nodes = gltf.get("nodes", [])
    for b in REQUIRED_VRM0_BONES:
        assert b in hb_map, f"Missing required bone: {b}"
        assert 0 <= hb_map[b] < len(nodes), f"Invalid node index for {b}"
    for b in RECOMMENDED_VRM0_BONES:
        assert b in hb_map, f"Missing recommended bone: {b}"

    # Coordinate orientation check (VRM 0.0: +Y up, -Z forward, -X left, +X right)
    wpos = compute_node_world_positions(gltf)
    hips_p = wpos[hb_map["hips"]]
    head_p = wpos[hb_map["head"]]
    lua_p = wpos[hb_map["leftUpperArm"]]
    rua_p = wpos[hb_map["rightUpperArm"]]
    leye_p = wpos[hb_map["leftEye"]]
    ltoes_p = wpos[hb_map["leftToes"]]
    print(f"World coords check: hips={hips_p}, head={head_p}, leftUpperArm={lua_p}, rightUpperArm={rua_p}, leftEye={leye_p}, leftToes={ltoes_p}")
    assert head_p[1] > hips_p[1], "Head must be above hips (+Y up)"
    assert lua_p[0] < 0 and rua_p[0] > 0, "In VRM 0.0 (-Z forward), leftUpperArm must be at X<0 and rightUpperArm at X>0!"
    assert leye_p[2] < head_p[2], "In VRM 0.0 (-Z forward), eyes must be forward (-Z) relative to head center!"
    assert ltoes_p[2] < 0, "In VRM 0.0 (-Z forward), toes must point toward -Z!"

    # BlendShapes check
    meshes = gltf.get("meshes", [])
    bs_groups = vrm.get("blendShapeMaster", {}).get("blendShapeGroups", [])
    bs_names = {g["presetName"] for g in bs_groups}
    for req_p in ("neutral", "a", "i", "u", "e", "o", "blink", "blink_l", "blink_r", "joy", "angry", "sorrow", "fun"):
        assert req_p in bs_names, f"Missing blendShape preset: {req_p}"
    for g in bs_groups:
        for b in g.get("binds", []):
            mi, ti = b["mesh"], b["index"]
            assert 0 <= mi < len(meshes), f"Bad mesh index in blendShape {g['name']}"
            prim = meshes[mi]["primitives"][0]
            assert 0 <= ti < len(prim.get("targets", [])), f"Bad target index in blendShape {g['name']}"

    # SecondaryAnimation check
    sec = vrm.get("secondaryAnimation", {})
    colls = sec.get("colliderGroups", [])
    for bg in sec.get("boneGroups", []):
        assert len(bg["bones"]) > 0, f"Empty spring bone group: {bg.get('comment')}"
        for ni in bg["bones"]:
            assert 0 <= ni < len(nodes)
        for ci in bg.get("colliderGroups", []):
            assert 0 <= ci < len(colls)

    # Materials check
    mats = gltf.get("materials", [])
    mat_props = vrm.get("materialProperties", [])
    assert len(mat_props) == len(mats), f"materialProperties count {len(mat_props)} != materials {len(mats)}"
    textures = gltf.get("textures", [])
    for mp in mat_props:
        assert mp.get("shader") == "VRM/MToon", f"Unexpected shader: {mp.get('shader')}"
        for tkey, tidx in mp.get("textureProperties", {}).items():
            assert 0 <= tidx < len(textures), f"Invalid texture index {tidx} on {mp['name']}.{tkey}"

    # Mesh primitives skinning & finite vertex bounds check
    accessors = gltf.get("accessors", [])
    total_verts = 0
    total_tris = 0
    for mi, m in enumerate(meshes):
        for prim in m.get("primitives", []):
            attrs = prim.get("attributes", {})
            assert "POSITION" in attrs and "NORMAL" in attrs and "TEXCOORD_0" in attrs
            assert "JOINTS_0" in attrs and "WEIGHTS_0" in attrs, f"Mesh {m.get('name')} not skinned!"
            pos_acc = accessors[attrs["POSITION"]]
            total_verts += pos_acc["count"]
            if "indices" in prim:
                total_tris += accessors[prim["indices"]]["count"] // 3
            for mn, mx in zip(pos_acc["min"], pos_acc["max"]):
                assert math.isfinite(mn) and math.isfinite(mx), "Non-finite vertex coordinates!"

    print(f"VALIDATION PASSED! Meshes={len(meshes)}, Verts={total_verts}, Tris={total_tris}, "
          f"HumanBones={len(hb_map)}, BlendShapeGroups={len(bs_groups)}, "
          f"SpringBoneGroups={len(sec.get('boneGroups', []))}, Materials={len(mats)}")


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Hikari.vrm")
    validate(target)
