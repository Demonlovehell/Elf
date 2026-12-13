"""Master build script: models, rigs, renders verification previews, saves Hikari.blend, and exports Hikari.vrm (VRM 0.x)."""

import math
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SCRIPT_DIR)
TEX_DIR = os.path.join(ROOT_DIR, "hikari_textures")
PREV_DIR = os.path.join(ROOT_DIR, "previews")
os.makedirs(PREV_DIR, exist_ok=True)

if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import bpy
from mathutils import Vector, Euler

from common import clear_scene, create_all_materials
from build_head_hair import build_head_and_ears, build_hair
from build_body_outfit import (
    build_body, build_inner_shirt, build_skirt, build_belt_and_garter,
    build_stockings, build_boots, build_gloves, build_cloak,
)
from rig_hikari import VRM0_BONE_MAP, create_armature, rig_all
from pack_vrm0 import convert_glb_to_vrm0


def setup_render_studio():
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.view_settings.view_transform = "Standard"

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.93, 0.92, 0.90, 1.0)
        bg.inputs["Strength"].default_value = 1.05

    key_l = bpy.data.lights.new("KeyLight", type="SUN")
    key_l.energy = 1.75
    key_obj = bpy.data.objects.new("KeyLight", key_l)
    bpy.context.collection.objects.link(key_obj)
    key_obj.rotation_euler = (math.radians(52), 0.0, math.radians(-26))

    fill_l = bpy.data.lights.new("FillLight", type="SUN")
    fill_l.energy = 0.75
    fill_obj = bpy.data.objects.new("FillLight", fill_l)
    bpy.context.collection.objects.link(fill_obj)
    fill_obj.rotation_euler = (math.radians(110), 0.0, math.radians(150))

    cam_d = bpy.data.cameras.new("RenderCam")
    cam_d.lens = 58
    cam_obj = bpy.data.objects.new("RenderCam", cam_d)
    bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    return scene, cam_obj, [key_obj, fill_obj, cam_obj]


def render_view(scene, cam_obj, filepath, loc, target, res=(768, 960)):
    scene.render.resolution_x, scene.render.resolution_y = res
    cam_obj.location = Vector(loc)
    direction = (Vector(target) - Vector(loc)).normalized()
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = filepath
    bpy.ops.render.render(write_still=True)


def set_relaxed_pose(arm_obj, enable=True):
    """Apply a gentle relaxed standing pose to verify skinning & joint deformation."""
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
        pb.location = Vector((0.0, 0.0, 0.0))

    if enable:
        from mathutils import Quaternion

        def world_rot(name, axis_vec, deg):
            if name in arm_obj.pose.bones:
                pb = arm_obj.pose.bones[name]
                pb.rotation_mode = "QUATERNION"
                q_world = Quaternion(Vector(axis_vec).normalized(), math.radians(deg))
                b_mat = pb.bone.matrix_local.to_3x3()
                q_local = b_mat.inverted().to_quaternion() @ q_world @ b_mat.to_quaternion()
                pb.rotation_quaternion = q_local

        # Lower arms smoothly from T-pose into natural relaxed standing posture (world Y-axis rotation!)
        world_rot("leftUpperArm", (0, 1, 0), 62)
        world_rot("rightUpperArm", (0, 1, 0), -62)
        world_rot("leftLowerArm", (0, 0, 1), -16)
        world_rot("rightLowerArm", (0, 0, 1), 16)
        world_rot("spine", (1, 0, 0), 3)
        world_rot("head", (0, 0, 1), 6)
        world_rot("leftUpperLeg", (0, 1, 0), 3)
        world_rot("rightUpperLeg", (0, 1, 0), -3)
        # Subtle relaxed finger curl downward
        for prefix, s in (("left", 1.0), ("right", -1.0)):
            for fn in ("Index", "Middle", "Ring", "Little"):
                world_rot(f"{prefix}{fn}Proximal", (0, 1, 0), 22 * s)
                world_rot(f"{prefix}{fn}Intermediate", (0, 1, 0), 28 * s)

    bpy.ops.object.mode_set(mode="OBJECT")


def rotate_character_z180_for_vrm0(arm_obj, objs_dict):
    """Apply exact 180-deg Z rotation ((x, y, z) -> (-x, -y, z), det=+1) so Blender +Y forward
    exports to glTF -Z forward (the exact VRM 0.0 standard facing direction) with identity node transforms!
    """
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    # Snapshot head/tail before mutating so connected bones (use_connect=True) are never double-negated!
    saved = {eb.name: (eb.head.copy(), eb.tail.copy()) for eb in arm_obj.data.edit_bones}
    for eb in arm_obj.data.edit_bones:
        h, t = saved[eb.name]
        if not eb.use_connect:
            eb.head = Vector((-h.x, -h.y, h.z))
        eb.tail = Vector((-t.x, -t.y, t.z))
    bpy.ops.object.mode_set(mode="OBJECT")

    for obj in objs_dict.values():
        for v in obj.data.vertices:
            v.co.x = -v.co.x
            v.co.y = -v.co.y
        if obj.data.shape_keys:
            for kb in obj.data.shape_keys.key_blocks:
                for kd in kb.data:
                    kd.co.x = -kd.co.x
                    kd.co.y = -kd.co.y
        obj.data.update()


def main():
    clear_scene()
    mats = create_all_materials(TEX_DIR)

    # 1. Build all character & outfit geometry
    head, eye_l, eye_r = build_head_and_ears(mats)
    eye_l.visible_shadow = False
    eye_r.visible_shadow = False
    hair = build_hair(mats)
    hair.visible_shadow = False  # Clean anime cel look in preview renders
    body = build_body(mats)
    shirt = build_inner_shirt(mats)
    skirt = build_skirt(mats)
    belt = build_belt_and_garter(mats)
    stockings = build_stockings(mats)
    boots = build_boots(mats)
    gloves = build_gloves(mats)
    cloak = build_cloak(mats)

    objs = {
        "Head": head,
        "Eye_L": eye_l,
        "Eye_R": eye_r,
        "Hair": hair,
        "Body": body,
        "InnerShirt": shirt,
        "Skirt": skirt,
        "BeltAndGarter": belt,
        "Stockings": stockings,
        "Boots": boots,
        "Gloves": gloves,
        "Cloak": cloak,
    }

    # 2. Rig complete VRM 0.x Armature & skin weights
    arm_obj = create_armature()
    rig_all(arm_obj, objs)

    # 3. Save clean .blend source file (T-pose facing -Y)
    blend_path = os.path.join(ROOT_DIR, "Hikari.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print("Saved Blender source:", blend_path)

    # 4. Render verification previews (T-pose, relaxed pose, and facial expressions)
    scene, cam_obj, studio_objs = setup_render_studio()
    render_view(scene, cam_obj, os.path.join(PREV_DIR, "final_tpose_front.png"), (0, -2.55, 0.88), (0, 0, 0.84))
    render_view(scene, cam_obj, os.path.join(PREV_DIR, "final_tpose_back.png"), (0, 2.55, 0.88), (0, 0, 0.84))
    render_view(scene, cam_obj, os.path.join(PREV_DIR, "final_tpose_34.png"), (-1.75, -1.95, 0.92), (0, 0, 0.84))

    # Relaxed pose test
    set_relaxed_pose(arm_obj, True)
    render_view(scene, cam_obj, os.path.join(PREV_DIR, "final_posed_relaxed.png"), (-1.25, -2.25, 0.92), (0, 0, 0.84))

    # Expression close-ups (Neutral, Joy, Blink, Sorrow, A)
    set_relaxed_pose(arm_obj, False)
    for expr in ("Neutral", "Joy", "Blink", "Sorrow", "A"):
        for mobj in (head, eye_l, eye_r):
            if mobj.data.shape_keys:
                for kb in mobj.data.shape_keys.key_blocks:
                    if kb.name != "Basis":
                        kb.value = 1.0 if kb.name == expr else 0.0
        render_view(
            scene, cam_obj,
            os.path.join(PREV_DIR, f"expr_{expr.lower()}.png"),
            (-0.14, -0.58, 1.44), (0, 0, 1.44), res=(512, 512),
        )

    # Reset all shape keys to 0.0 before VRM export!
    for mobj in (head, eye_l, eye_r):
        if mobj.data.shape_keys:
            for kb in mobj.data.shape_keys.key_blocks:
                if kb.name != "Basis":
                    kb.value = 0.0

    # Remove studio lights/camera before exporting clean VRM
    for so in studio_objs:
        bpy.data.objects.remove(so, do_unlink=True)

    # 5. Rotate 180 deg Z so glTF exports facing -Z (VRM 0.x standard!)
    rotate_character_z180_for_vrm0(arm_obj, objs)

    # Select Armature + all meshes and export binary GLB
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    for obj in objs.values():
        obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj

    glb_tmp = os.path.join(PREV_DIR, "_hikari_temp.glb")
    vrm_out = os.path.join(ROOT_DIR, "Hikari.vrm")

    bpy.ops.export_scene.gltf(
        filepath=glb_tmp,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_skins=True,
        export_influence_nb=4,
        export_all_influences=False,
        export_morph=True,
        export_morph_normal=True,
        export_morph_tangent=False,
        export_try_sparse_sk=False,
        export_animations=False,
        export_armature_object_remove=False,
        export_extras=True,
        export_image_format="AUTO",
    )

    # 6. Inject complete VRM 0.x extension block & write Hikari.vrm
    convert_glb_to_vrm0(glb_tmp, vrm_out, VRM0_BONE_MAP)
    if os.path.exists(glb_tmp):
        os.remove(glb_tmp)


if __name__ == "__main__":
    main()
