"""Generate high-resolution anime textures for Hikari based on the exact reference palette."""

import math
import os
from PIL import Image, ImageDraw, ImageFilter

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEX_DIR = os.path.join(BASE_DIR, "hikari_textures")
os.makedirs(TEX_DIR, exist_ok=True)

# Exact palette sampled from the uploaded reference sheet
PALETTE = {
    "hair_base": (157, 163, 103),      # #9DA367 Olive / sage green
    "hair_mid": (134, 141, 82),        # #868D52
    "hair_shadow": (96, 104, 56),      # #606838
    "hair_highlight": (198, 204, 140), # #C6CC8C
    "brow_green": (106, 114, 62),      # #6A723E
    "skin_base": (248, 221, 199),      # #F8DDC7 Soft natural peach
    "skin_shade": (224, 184, 160),     # #E0B8A0
    "skin_blush": (238, 146, 134),     # #EE9286 Soft cheek blush
    "ear_inner": (228, 170, 148),      # #E4AA94 Inner elf ear shading
    "lip_tint": (226, 148, 136),       # #E29488
    "mouth_dark": (122, 56, 58),       # #7A383A
    "mouth_tongue": (224, 122, 122),   # #E07A7A
    "mouth_teeth": (252, 248, 244),    # #FCF8F4
    "iris_dark": (72, 40, 16),         # #482810
    "iris_mid": (184, 122, 42),        # #B87A2A Rich amber
    "iris_bright": (236, 186, 82),     # #ECBA52 Golden amber
    "iris_glow": (250, 224, 140),      # #FAE08C Lower crescent highlight
    "sclera": (252, 249, 247),         # #FCF9F7
    "sclera_shade": (222, 216, 224),   # #DED8E0
    "lash_dark": (42, 30, 25),         # #2A1E19
    "cloak_cream": (241, 224, 206),    # #F1E0CE Warm ivory / cream
    "cloak_shadow": (214, 194, 176),   # #D6C2B0
    "trim_dark": (48, 40, 35),         # #302823 Dark-brown/black trim
    "shirt_black": (42, 36, 33),       # #2A2421 Near black
    "skirt_brown": (80, 61, 46),       # #503D2E Dark brown
    "leather_brown": (84, 61, 47),     # #543D2F Dark chocolate brown
    "leather_dark": (54, 39, 30),      # #36271E
    "sole_dark": (34, 28, 24),         # #221C18
    "stockings": (44, 38, 35),         # #2C2623 Charcoal black
    "gloves": (46, 39, 35),            # #2E2723 Dark brown/black
    "gold": (203, 162, 83),            # #CBA253 Muted gold
    "gold_bright": (230, 196, 118),    # #E6C476
    "gold_dark": (146, 112, 50),       # #927032
}


def lerp_rgb(c1, c2, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(3))


def make_iris_texture(size=1024):
    """Detailed anime amber/golden-brown iris disc texture (centered at UV 0.5, 0.5)."""
    img = Image.new("RGBA", (size, size), (*PALETTE["iris_dark"], 255))
    px = img.load()
    cx = cy = size * 0.5
    radius = size * 0.46

    for y in range(size):
        dy = (y - cy) / radius
        for x in range(size):
            dx = (x - cx) / radius
            r = math.hypot(dx, dy)
            if r >= 1.0:
                px[x, y] = (*PALETTE["iris_dark"], 255)
                continue

            angle = math.atan2(dy, dx)
            # Outer dark limbal ring
            if r > 0.87:
                t = (r - 0.87) / 0.13
                col = lerp_rgb(PALETTE["iris_dark"], (40, 22, 10), t)
            else:
                vy = (dy + 1.0) * 0.5  # 0 top, 1 bottom
                fiber = (
                    0.50
                    + 0.24 * math.sin(angle * 28.0)
                    + 0.16 * math.sin(angle * 53.0 + 1.2)
                    + 0.10 * math.cos(angle * 17.0 - 0.5)
                )
                base_col = lerp_rgb(PALETTE["iris_dark"], PALETTE["iris_mid"], min(1.0, vy * 1.15))
                if vy > 0.46:
                    glow_t = (vy - 0.46) / 0.54
                    base_col = lerp_rgb(base_col, PALETTE["iris_bright"], glow_t * 0.88)

                # Lower glowing golden crescent
                if 0.28 < r < 0.79 and dy > 0.10:
                    cres = math.sin(((r - 0.28) / 0.51) * math.pi) * min(1.0, (dy - 0.10) * 1.85)
                    base_col = lerp_rgb(base_col, PALETTE["iris_glow"], cres * 0.70)

                col = lerp_rgb(base_col, PALETTE["iris_dark"], (1.0 - fiber) * 0.22)

                # Vertically-oval anime pupil
                pr = math.hypot(dx * 1.15, dy * 0.92)
                if pr < 0.30:
                    pupil_col = (44, 24, 10)
                    col = lerp_rgb(pupil_col, col, max(0.0, (pr - 0.24) / 0.06)) if pr > 0.24 else pupil_col

                # Subtle upper eyelid cast shadow across top of iris
                if dy < -0.20:
                    sh = min(1.0, (-0.20 - dy) * 1.55)
                    col = lerp_rgb(col, (52, 30, 16), sh * 0.52)

            px[x, y] = (*col, 255)

    draw = ImageDraw.Draw(img)
    # Crisp white anime catchlights (upper-left big oval, lower-right small circle, upper-right tiny dot)
    draw.ellipse(
        [int(cx - radius * 0.46), int(cy - radius * 0.50), int(cx - radius * 0.14), int(cy - radius * 0.18)],
        fill=(255, 255, 255, 255),
    )
    draw.ellipse(
        [int(cx + radius * 0.20), int(cy + radius * 0.22), int(cx + radius * 0.35), int(cy + radius * 0.37)],
        fill=(255, 255, 255, 248),
    )
    draw.ellipse(
        [int(cx + radius * 0.28), int(cy - radius * 0.42), int(cx + radius * 0.39), int(cy - radius * 0.31)],
        fill=(255, 255, 255, 230),
    )

    img.convert("RGB").save(os.path.join(TEX_DIR, "iris_amber.png"))


def make_sclera_texture(size=512):
    """Soft off-white sclera with gentle upper eyelid ambient occlusion shadow."""
    img = Image.new("RGB", (size, size), PALETTE["sclera"])
    draw = ImageDraw.Draw(img)
    for y in range(int(size * 0.38)):
        t = 1.0 - (y / (size * 0.38))
        col = lerp_rgb(PALETTE["sclera"], PALETTE["sclera_shade"], t * 0.78)
        draw.line([(0, y), (size, y)], fill=col)
    img.save(os.path.join(TEX_DIR, "sclera.png"))


def make_face_skin_texture(size=1024):
    """Face skin UV layout:
    u in [0..1] maps X across face (-0.09..+0.09 -> u=0.1..0.9, center u=0.5)
    v in [0..1] maps Z on face (1.30..1.56 -> v=0.05..0.95, so PIL y = (1-v)*size)
    Cheeks at u = 0.5 +/- 0.19 (x = 317, 707), v ~ 0.37 (PIL y ~ 645)
    """
    img = Image.new("RGBA", (size, size), (*PALETTE["skin_base"], 255))
    blush = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    bdraw = ImageDraw.Draw(blush)

    # Soft rosy cheek blush ovals
    for cx in (int(size * 0.31), int(size * 0.69)):
        cy = int(size * 0.58)
        bdraw.ellipse([cx - 88, cy - 42, cx + 88, cy + 42], fill=(*PALETTE["skin_blush"], 115))
    blush = blush.filter(ImageFilter.GaussianBlur(28))

    # Subtle anime blush hatch marks + soft nose bridge warmth + delicate lip tint
    sdraw = ImageDraw.Draw(blush)
    for cx in (int(size * 0.31), int(size * 0.69)):
        cy = int(size * 0.58)
        for dx in (-26, -6, 14):
            sdraw.line([(cx + dx - 6, cy + 12), (cx + dx + 8, cy - 12)], fill=(230, 122, 110, 85), width=3)

    # Subtle nose shadow tint at center (x=512, y~565)
    nose_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ndraw = ImageDraw.Draw(nose_layer)
    ndraw.ellipse([size // 2 - 12, int(size * 0.53), size // 2 + 12, int(size * 0.57)], fill=(*PALETTE["skin_shade"], 95))
    # Subtle soft upper lip / mouth tint (y~690)
    ndraw.ellipse([size // 2 - 26, int(size * 0.665), size // 2 + 26, int(size * 0.688)], fill=(*PALETTE["lip_tint"], 80))
    # Soft forehead hair shadow along top
    for y in range(int(size * 0.28)):
        t = 1.0 - y / (size * 0.28)
        ndraw.line([(0, y), (size, y)], fill=(*PALETTE["skin_shade"], int(55 * t * t)))
    nose_layer = nose_layer.filter(ImageFilter.GaussianBlur(12))

    out = Image.alpha_composite(img, blush)
    out = Image.alpha_composite(out, nose_layer)
    out.convert("RGB").save(os.path.join(TEX_DIR, "face_skin.png"))


def make_ear_skin_texture(size=512):
    """Elf ear texture: UV u=0 at base, u=1 at tip; v=0.5 along inner concha hollow."""
    img = Image.new("RGB", (size, size), PALETTE["skin_base"])
    px = img.load()
    for y in range(size):
        v = 1.0 - y / (size - 1)
        for x in range(size):
            u = x / (size - 1)
            # Warm pinkish inner-ear shading on front face (v in 0.25..0.75) and slight blush at tip
            inner_v = max(0.0, 1.0 - abs(v - 0.5) * 3.0)
            inner_u = math.sin(min(1.0, max(0.0, (u - 0.08) / 0.72)) * math.pi) if 0.08 < u < 0.80 else 0.0
            tip_blush = max(0.0, (u - 0.68) / 0.32) * 0.30
            t = min(1.0, inner_v * inner_u * 0.82 + tip_blush)
            px[x, y] = lerp_rgb(PALETTE["skin_base"], PALETTE["ear_inner"], t)
    img.save(os.path.join(TEX_DIR, "ear_skin.png"))


def make_hair_texture(size=1024):
    """Olive/sage green anime hair texture:
    V=0 (bottom PIL y=size-1) = root, V=1 (top PIL y=0) = tip? Wait: let's define standard:
    UV v=1 at root (PIL y=0), v=0 at tip (PIL y=size-1) so top=root, bottom=tip!
    """
    img = Image.new("RGB", (size, size), PALETTE["hair_base"])
    px = img.load()
    for y in range(size):
        t_root_to_tip = y / (size - 1)  # 0 at root (v=1), 1 at tip (v=0)
        # Base vertical shade: slightly darker at root and tips, bright lit mid-section
        if t_root_to_tip < 0.18:
            v_col = lerp_rgb(PALETTE["hair_shadow"], PALETTE["hair_base"], t_root_to_tip / 0.18)
        elif t_root_to_tip > 0.78:
            v_col = lerp_rgb(PALETTE["hair_base"], PALETTE["hair_mid"], (t_root_to_tip - 0.78) / 0.22)
        else:
            v_col = PALETTE["hair_base"]

        # Soft anime angel-ring highlight band around 26%..40% down from root
        hl = math.exp(-((t_root_to_tip - 0.33) / 0.075) ** 2)

        for x in range(size):
            u = x / (size - 1)
            # Fine vertical hair strand variation
            strand = (
                0.5
                + 0.24 * math.sin(u * math.pi * 24.0)
                + 0.16 * math.sin(u * math.pi * 54.0 + 0.9)
                + 0.10 * math.cos(u * math.pi * 92.0 + 2.1)
            )
            col = lerp_rgb(v_col, PALETTE["hair_shadow"], (1.0 - strand) * 0.26)
            col = lerp_rgb(col, PALETTE["hair_highlight"], hl * (0.42 + 0.38 * strand))
            px[x, y] = col
    img.save(os.path.join(TEX_DIR, "hair_olive.png"))


def make_cloak_texture(size=1024):
    """Cream cloak texture with dark-brown edging, muted gold border stripe, and corner diamond motifs.
    UV convention: v=0 at bottom hem (PIL y=size-1), v=1 at top (PIL y=0).
    """
    img = Image.new("RGB", (size, size), PALETTE["cloak_cream"])
    draw = ImageDraw.Draw(img)

    # Subtle vertical weave / fold shading
    px = img.load()
    for x in range(size):
        u = x / (size - 1)
        fold = 0.5 + 0.5 * math.sin(u * math.pi * 14.0)
        col = lerp_rgb(PALETTE["cloak_cream"], PALETTE["cloak_shadow"], fold * 0.10)
        for y in range(size):
            px[x, y] = col

    # Hem trim bands near bottom (v in [0.00, 0.11] -> PIL y in [size*0.89, size-1])
    y_gold_bot = int(size * 0.955)
    y_dark_top = int(size * 0.905)
    y_gold_top = int(size * 0.890)
    y_gold_mid = int(size * 0.972)

    # Dark trim band
    draw.rectangle([0, y_dark_top, size, y_gold_bot], fill=PALETTE["trim_dark"])
    # Thin muted gold border above dark band
    draw.rectangle([0, y_gold_top, size, y_dark_top], fill=PALETTE["gold"])
    # Thin muted gold line below dark band
    draw.rectangle([0, y_gold_bot, size, y_gold_mid], fill=PALETTE["gold"])

    # Square/diamond gold corner motifs near front lower corners (u around 0.08 and 0.92)
    for cx in (int(size * 0.085), int(size * 0.915)):
        cy = int(size * 0.840)
        r = int(size * 0.036)
        draw.rectangle([cx - r, cy - r, cx + r, cy + r], fill=PALETTE["trim_dark"])
        r2 = int(r * 0.78)
        draw.rectangle([cx - r2, cy - r2, cx + r2, cy + r2], fill=PALETTE["gold"])
        r3 = int(r * 0.62)
        draw.rectangle([cx - r3, cy - r3, cx + r3, cy + r3], fill=PALETTE["cloak_cream"])
        r4 = int(r * 0.42)
        draw.polygon([(cx, cy - r4), (cx + r4, cy), (cx, cy + r4), (cx - r4, cy)], fill=PALETTE["gold"])

    img.save(os.path.join(TEX_DIR, "cloak_cream.png"))


def make_skirt_texture(size=1024):
    """Skirt texture: left half = dark brown pleats with thin gold hem stripe;
    right half = cream front panel pleats with dark-brown & gold hem stripe.
    UV: v=0 at bottom hem (PIL y=size-1).
    """
    img = Image.new("RGB", (size, size), PALETTE["skirt_brown"])
    draw = ImageDraw.Draw(img)
    # Right half cream front panel (u in [0.5, 1.0])
    draw.rectangle([size // 2, 0, size, size], fill=PALETTE["cloak_cream"])

    # Thin gold hem border on both halves near v=0.05..0.09 (PIL y = 0.91..0.95)
    y0, y1 = int(size * 0.915), int(size * 0.942)
    draw.rectangle([0, y0, size, y1], fill=PALETTE["gold"])
    # Subtle dark edge at very bottom of cream panel
    draw.rectangle([size // 2, int(size * 0.942), size, size], fill=PALETTE["trim_dark"])
    img.save(os.path.join(TEX_DIR, "skirt_pleated.png"))


def make_shirt_texture(size=1024):
    """Inner near-black shirt texture with gold collar trim and chest diamond emblem."""
    img = Image.new("RGB", (size, size), PALETTE["shirt_black"])
    draw = ImageDraw.Draw(img)
    # Top collar area (v in 0.85..1.0 -> PIL y in 0..153): gold top edge & base collar line
    draw.rectangle([0, 0, size, int(size * 0.025)], fill=PALETTE["gold"])
    draw.rectangle([0, int(size * 0.13), size, int(size * 0.155)], fill=PALETTE["gold"])
    # Upper-center chest vertical gold diamond motif (centered at u=0.5, y ~ 0.22..0.34)
    cx = size // 2
    cy = int(size * 0.255)
    draw.polygon([(cx, cy - 58), (cx + 28, cy), (cx, cy + 58), (cx - 28, cy)], fill=PALETTE["gold"])
    draw.polygon([(cx, cy - 36), (cx + 16, cy), (cx, cy + 36), (cx - 16, cy)], fill=PALETTE["shirt_black"])
    draw.polygon([(cx, cy - 18), (cx + 8, cy), (cx, cy + 18), (cx - 8, cy)], fill=PALETTE["gold_bright"])
    img.save(os.path.join(TEX_DIR, "shirt_black.png"))


def make_solid_tex(name, rgb, size=256, subtle_grad=None):
    img = Image.new("RGB", (size, size), rgb)
    if subtle_grad is not None:
        draw = ImageDraw.Draw(img)
        for y in range(size):
            t = y / (size - 1)
            draw.line([(0, y), (size, y)], fill=lerp_rgb(rgb, subtle_grad, t * 0.25))
    img.save(os.path.join(TEX_DIR, name))


def make_mouth_texture(size=512):
    """Upper half = teeth, lower half = dark mouth + pink tongue."""
    img = Image.new("RGB", (size, size), PALETTE["mouth_dark"])
    draw = ImageDraw.Draw(img)
    # Teeth strip at top (v in 0.70..1.0 -> PIL y in 0..154)
    draw.rectangle([0, 0, size, int(size * 0.30)], fill=PALETTE["mouth_teeth"])
    # Tongue oval at bottom (v in 0.0..0.45 -> PIL y in 280..512)
    draw.ellipse([int(size * 0.15), int(size * 0.56), int(size * 0.85), int(size * 1.10)], fill=PALETTE["mouth_tongue"])
    img.save(os.path.join(TEX_DIR, "mouth_inner.png"))


def generate_all():
    make_iris_texture()
    make_sclera_texture()
    make_face_skin_texture()
    make_ear_skin_texture()
    make_hair_texture()
    make_cloak_texture()
    make_skirt_texture()
    make_shirt_texture()
    make_mouth_texture()
    make_solid_tex("body_skin.png", PALETTE["skin_base"], subtle_grad=PALETTE["skin_shade"])
    make_solid_tex("cloak_plain.png", PALETTE["cloak_cream"], subtle_grad=PALETTE["cloak_shadow"])
    make_solid_tex("leather_brown.png", PALETTE["leather_brown"], subtle_grad=PALETTE["leather_dark"])
    make_solid_tex("sole_dark.png", PALETTE["sole_dark"])
    make_solid_tex("stockings_black.png", PALETTE["stockings"])
    make_solid_tex("gloves_dark.png", PALETTE["gloves"])
    make_solid_tex("gold_muted.png", PALETTE["gold"], subtle_grad=PALETTE["gold_bright"])
    make_solid_tex("lash_dark.png", PALETTE["lash_dark"])
    make_solid_tex("brow_green.png", PALETTE["brow_green"])
    print("Generated all Hikari textures in:", TEX_DIR)


if __name__ == "__main__":
    generate_all()
