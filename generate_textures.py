"""Generate high-resolution anime textures for Hikari matching the reference palette."""

import math
import os
from PIL import Image, ImageDraw, ImageFilter

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "textures")
os.makedirs(OUT_DIR, exist_ok=True)

# Exact sampled palette from reference image (with warm anime balance)
PALETTE = {
    "hair_base": (155, 164, 100),      # #9BA464 Olive / sage green
    "hair_dark": (106, 116, 62),       # #6A743E Shadow sage
    "hair_light": (186, 194, 128),     # #BAC280 Soft highlight
    "hair_brow": (94, 104, 54),        # #5E6836 Eyebrow green
    "skin_base": (246, 217, 194),      # #F6D9C2 Soft natural peach
    "skin_shade": (224, 180, 152),     # #E0B498 Warm peach shadow
    "skin_ear_inner": (229, 169, 146), # #E5A992 Inner ear blush
    "blush": (235, 145, 128),          # #EB9180 Soft cheek blush
    "lip": (224, 148, 134),            # #E09486 Subtle lip tint
    "mouth_dark": (132, 66, 68),       # #844244 Inner mouth
    "mouth_tongue": (222, 122, 122),   # #DE7A7A Tongue
    "mouth_teeth": (252, 246, 242),    # #FCF6F2 Teeth
    "eye_dark": (74, 42, 20),          # #4A2A14 Dark pupil/top iris
    "eye_mid": (175, 118, 52),         # #AF7634 Rich amber
    "eye_bright": (228, 174, 86),      # #E4AE56 Luminous golden-amber
    "eye_glow": (248, 218, 136),       # #F8DA88 Lower golden crescent
    "lash": (48, 34, 28),              # #30221C Dark lash line
    "sclera": (253, 250, 247),         # #FDFAF7 Soft warm white
    "sclera_shade": (224, 218, 224),   # #E0DAE0 Top eye shadow
    "cloak_base": (240, 223, 205),     # #F0DFCD Warm ivory / cream
    "cloak_shade": (214, 190, 168),    # #D6BEA8 Cream fold shadow
    "charcoal": (57, 48, 43),          # #39302B Near black / charcoal
    "charcoal_dark": (42, 35, 31),     # #2A231F Deeper near-black
    "leather_dark": (85, 63, 50),      # #553F32 Dark chocolate brown
    "leather_mid": (108, 82, 65),      # #6C5241 Leather highlight
    "sole_dark": (38, 30, 26),         # #261E1A Boot sole
    "gold": (205, 159, 84),            # #CD9F54 Muted gold
    "gold_bright": (232, 194, 120),    # #E8C278 Gold highlight
    "gold_dark": (152, 112, 52),       # #987034 Gold shadow
}


def lerp_color(c1, c2, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(round(c1[i] * (1.0 - t) + c2[i] * t)) for i in range(3))


def make_skin_texture():
    """Create 1024x1024 skin texture with soft face shading, cheek blush, and ear shading.
    UV layout:
      - Lower half (v in [0.0, 0.5], i.e. PIL y in [512, 1024]): body & limbs base skin
      - Upper left (u in [0.0, 0.6], v in [0.5, 1.0]): face front UVs centered at u=0.30
      - Upper right (u in [0.6, 1.0], v in [0.5, 1.0]): elf ears (inner gradient near u=0.80)
    """
    w, h = 1024, 1024
    img = Image.new("RGB", (w, h), PALETTE["skin_base"])
    draw = ImageDraw.Draw(img)

    # Subtle neck/clavicle soft warmth at bottom-left
    # Face blush & soft nose/lip area (center of face UV at x=307, y=256)
    blush_layer = Image.new("RGBA", (w, h), PALETTE["blush"] + (0,))
    bdraw = ImageDraw.Draw(blush_layer)

    # Left & Right cheek blush ovals (face UV u in 0.05..0.55, v in 0.55..0.95 -> x=51..563, y=51..460)
    for cx in (225, 389):
        bdraw.ellipse([cx - 46, 268, cx + 46, 314], fill=PALETTE["blush"] + (115,))
    # Blur ONLY alpha channel so RGB never mixes with transparent black
    r_ch, g_ch, b_ch, a_ch = blush_layer.split()
    a_ch = a_ch.filter(ImageFilter.GaussianBlur(18))
    blush_layer = Image.merge("RGBA", (r_ch, g_ch, b_ch, a_ch))

    # Subtle anime blush diagonal strokes on top
    sdraw = ImageDraw.Draw(blush_layer)
    for cx in (225, 389):
        for dx in (-18, -4, 10):
            sdraw.line(
                [(cx + dx - 4, 298), (cx + dx + 5, 282)],
                fill=(228, 126, 114, 120),
                width=2,
            )

    # Soft upper-forehead hair shadow tint
    for y in range(40, 145):
        t = 1.0 - (y - 40) / 105.0
        col = PALETTE["skin_shade"] + (int(85 * t * t),)
        sdraw.line([(60, y), (550, y)], fill=col)

    # Subtle inner-ear warm pink shading on upper-right region (x=640..980, y=60..440)
    ear_layer = Image.new("RGBA", (w, h), PALETTE["skin_ear_inner"] + (0,))
    edraw = ImageDraw.Draw(ear_layer)
    edraw.ellipse([700, 150, 920, 340], fill=PALETTE["skin_ear_inner"] + (165,))
    er, eg, eb, ea = ear_layer.split()
    ea = ea.filter(ImageFilter.GaussianBlur(24))
    ear_layer = Image.merge("RGBA", (er, eg, eb, ea))

    base_rgba = img.convert("RGBA")
    base_rgba = Image.alpha_composite(base_rgba, blush_layer)
    base_rgba = Image.alpha_composite(base_rgba, ear_layer)
    base_rgba.convert("RGB").save(os.path.join(OUT_DIR, "tex_skin.png"))


def make_eye_texture():
    """Create 1024x1024 detailed anime eye texture:
    Left half (u in 0..0.5): Sclera + amber iris + highlights (mapped cleanly onto curved eye mesh).
    Right half (u in 0.5..1.0): Dark eyelash & upper lid / mouth parts.
    Specifically:
      - Eye quad UV maps iris+sclera in u=[0.02, 0.48], v=[0.10, 0.90]
        where iris center is at u=0.25, v=0.50 (PIL x=256, y=512).
    """
    w, h = 1024, 1024
    img = Image.new("RGB", (w, h), PALETTE["sclera"])
    draw = ImageDraw.Draw(img)

    # Soft upper sclera shadow gradient (anime eye top shadow)
    for y in range(180, 420):
        t = max(0.0, 1.0 - (y - 180) / 240.0)
        col = lerp_color(PALETTE["sclera"], PALETTE["sclera_shade"], t * 0.85)
        draw.line([(0, y), (512, y)], fill=col)

    # Iris geometry centered at (256, 512), slightly tall anime oval
    cx, cy = 256, 520
    rx, ry = 132, 158

    # Outer dark limbal ring
    draw.ellipse([cx - rx - 8, cy - ry - 8, cx + rx + 8, cy + ry + 8], fill=PALETTE["eye_dark"])

    # Layered iris gradient from top dark amber to luminous golden lower crescent
    iris_img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = iris_img.load()
    for y in range(cy - ry, cy + ry + 1):
        ny = (y - cy) / float(ry)
        for x in range(cx - rx, cx + rx + 1):
            nx = (x - cx) / float(rx)
            r2 = nx * nx + ny * ny
            if r2 <= 1.0:
                r = math.sqrt(r2)
                ang = math.atan2(ny, nx)
                # Subtle radial fiber modulation
                fiber = 0.06 * math.sin(ang * 28.0) + 0.04 * math.cos(ang * 43.0 + r * 4.0)
                # Vertical illumination: top is shaded by upper eyelid, bottom glows bright amber-gold
                v_t = max(0.0, min(1.0, (ny + 0.85) / 1.7 + fiber))
                if v_t < 0.35:
                    col = lerp_color(PALETTE["eye_dark"], PALETTE["eye_mid"], v_t / 0.35)
                elif v_t < 0.72:
                    col = lerp_color(PALETTE["eye_mid"], PALETTE["eye_bright"], (v_t - 0.35) / 0.37)
                else:
                    col = lerp_color(PALETTE["eye_bright"], PALETTE["eye_glow"], (v_t - 0.72) / 0.28)
                # Darken outer rim softly
                if r > 0.82:
                    rim_t = (r - 0.82) / 0.18
                    col = lerp_color(col, PALETTE["eye_dark"], rim_t * 0.75)
                px[x, y] = col + (255,)

    base_rgba = img.convert("RGBA")
    base_rgba = Image.alpha_composite(base_rgba, iris_img)
    d2 = ImageDraw.Draw(base_rgba)

    # Dark crisp pupil slightly above iris center, with soft halo
    prx, pry = 46, 58
    d2.ellipse([cx - prx - 6, cy - pry - 8, cx + prx + 6, cy + pry + 4], fill=(92, 52, 22, 180))
    d2.ellipse([cx - prx, cy - pry - 2, cx + prx, cy + pry - 2], fill=PALETTE["eye_dark"] + (255,))

    # Inner golden ring highlight around pupil bottom
    d2.arc(
        [cx - 86, cy - 90, cx + 86, cy + 114],
        start=25,
        end=155,
        fill=PALETTE["eye_glow"] + (210,),
        width=7,
    )

    # Crisp anime specular highlights (large top-left, medium top-right, tiny lower dot)
    d2.ellipse([cx - 88, cy - 102, cx - 26, cy - 42], fill=(255, 255, 255, 250))
    d2.ellipse([cx + 46, cy - 72, cx + 76, cy - 42], fill=(255, 255, 255, 235))
    d2.ellipse([cx + 38, cy + 72, cx + 62, cy + 96], fill=(255, 250, 230, 210))

    # Right half patches (u in 0.5..1.0):
    # Top-right quadrant (x=512..1024, y=0..512): dark eyelash/brow
    d2.rectangle([512, 0, 1024, 512], fill=PALETTE["lash"] + (255,))
    # Bottom-right quadrant divided into inner mouth, tongue, teeth
    d2.rectangle([512, 512, 768, 768], fill=PALETTE["mouth_dark"] + (255,))
    d2.rectangle([768, 512, 1024, 768], fill=PALETTE["mouth_tongue"] + (255,))
    d2.rectangle([512, 768, 1024, 1024], fill=PALETTE["mouth_teeth"] + (255,))

    base_rgba.convert("RGB").save(os.path.join(OUT_DIR, "tex_eye.png"))


def make_hair_texture():
    """Create 1024x1024 sage-green hair texture with vertical strand variation & soft anime highlight band.
    UV v=0 is strand tip, v=1 is strand root (or vice versa): we map v=[0,1] from tip (y=1024) to root (y=0).
    Rightmost 10% (u in 0.9..1.0) is eyebrow olive-sage green.
    """
    w, h = 1024, 1024
    img = Image.new("RGB", (w, h), PALETTE["hair_base"])
    px = img.load()

    for y in range(h):
        v_from_top = y / float(h - 1)  # 0 = root, 1 = tip
        # Base vertical gradient: darker at root & very tip, soft bright band around 0.35..0.52
        root_shade = math.exp(-((v_from_top - 0.0) / 0.22) ** 2) * 0.55
        tip_shade = math.exp(-((v_from_top - 1.0) / 0.16) ** 2) * 0.35
        shine_band = math.exp(-((v_from_top - 0.38) / 0.11) ** 2) * 0.65

        for x in range(int(w * 0.9)):
            u = x / float(w * 0.9)
            # Fine vertical strand striations
            strand = (
                0.5 * math.sin(u * math.pi * 48.0)
                + 0.3 * math.sin(u * math.pi * 97.0 + 1.1)
                + 0.2 * math.cos(u * math.pi * 160.0)
            )
            col = PALETTE["hair_base"]
            if root_shade + tip_shade > 0:
                col = lerp_color(col, PALETTE["hair_dark"], min(0.75, root_shade + tip_shade))
            if shine_band > 0.05:
                # Subtle wavy anime halo highlight
                halo_mod = 0.8 + 0.2 * math.sin(u * math.pi * 24.0)
                col = lerp_color(col, PALETTE["hair_light"], min(0.85, shine_band * halo_mod))
            if strand > 0:
                col = lerp_color(col, PALETTE["hair_light"], strand * 0.14)
            else:
                col = lerp_color(col, PALETTE["hair_dark"], -strand * 0.16)
            px[x, y] = col

        for x in range(int(w * 0.9), w):
            px[x, y] = PALETTE["hair_brow"]

    img.save(os.path.join(OUT_DIR, "tex_hair.png"))


def make_cloak_texture():
    """Create 2048x2048 cream cloak texture with dark charcoal border, gold pinstripe, and corner motif.
    UV regions:
      - u in [0.0, 1.0], v in [0.0, 1.0] (PIL y = (1-v)*2048):
      - Main panel region: bottom edge (v=0..0.18) and left/right vertical borders have dark band + gold pinstripe.
      - Square corner motif drawn near lower corners at u=0.14/0.86, v=0.14.
      - Upper half (v=0.45..1.0): soft cream fabric with subtle woven sheen & fold shadow gradient.
    """
    w, h = 2048, 2048
    img = Image.new("RGB", (w, h), PALETTE["cloak_base"])
    draw = ImageDraw.Draw(img)

    # Subtle fabric vertical shading across upper/lower regions
    for y in range(h):
        # Slight warm shadow near inner/lower edges
        v = 1.0 - y / float(h - 1)
        if v < 0.25:
            t = (0.25 - v) / 0.25
            col = lerp_color(PALETTE["cloak_base"], PALETTE["cloak_shade"], t * 0.22)
            draw.line([(0, y), (w, y)], fill=col)

    # Left and Right panels UV convention:
    # We'll give cloak panels UVs where the hem edge sits near v=0.05..0.14
    # Wait: even cleaner! Separate material/UV zones on tex_cloak.png:
    #   Zone A (v in [0.0, 0.5], PIL y in [1024, 2048]): Cloak hem/edge trim texture!
    #     - v=0.00..0.04 (y=1966..2048): cream margin
    #     - v=0.04..0.09 (y=1864..1966): dark charcoal band (#39302B)
    #     - v=0.09..0.105 (y=1833..1864): thin muted gold pinstripe (#CD9F54)
    #     - v=0.105..0.50 (y=1024..1833): warm cream (#F0DFCD) with corner square emblem at u=0.15 and u=0.85!
    #   Zone B (v in [0.5, 1.0], PIL y in [0, 1024]): Clean cloak body / hood / capelet fabric
    #     - v=0.50..0.54 (y=942..1024): dark charcoal hem band for capelet
    #     - v=0.54..0.555 (y=911..942): thin gold stripe
    #     - v=0.555..1.0 (y=0..911): warm cream fabric (#F0DFCD)

    # Zone A dark border & gold pinstripe (lower half)
    draw.rectangle([0, 1880, w, 1965], fill=PALETTE["charcoal"])
    draw.rectangle([0, 1858, w, 1874], fill=PALETTE["gold"])

    # Corner square-diamond emblems matching ref_full_outfit.png at bottom front corners
    for cx in (280, w - 280):
        cy = 1740
        sz = 78
        # Outer dark square frame
        draw.rectangle([cx - sz, cy - sz, cx + sz, cy + sz], outline=PALETTE["charcoal"], width=18)
        # Inner thin gold square
        draw.rectangle([cx - sz + 22, cy - sz + 22, cx + sz - 22, cy + sz - 22], outline=PALETTE["gold"], width=6)
        # Center small gold/dark diamond
        d = 24
        pts = [(cx, cy - d), (cx + d, cy), (cx, cy + d), (cx - d, cy)]
        draw.polygon(pts, fill=PALETTE["charcoal"], outline=PALETTE["gold"])

    # Zone B capelet hem band (middle seam y=910..1024)
    draw.rectangle([0, 935, w, 1015], fill=PALETTE["charcoal"])
    draw.rectangle([0, 914, w, 928], fill=PALETTE["gold"])

    img.save(os.path.join(OUT_DIR, "tex_cloak.png"))


def make_outfit_texture():
    """Create 2048x2048 atlas for inner shirt, skirt, stockings, leather, and gold accents.
    Clean grid of 4x4 512px tiles so every garment UV maps cleanly without bleeding:
      Row 0 (y=0..512, v=0.75..1.00):
        (0,0) u=0.00..0.25: Near-black shirt fabric (#39302B) with subtle weave
        (1,0) u=0.25..0.50: Shirt front chest panel with gold collar rim & twin gold diamonds
        (2,0) u=0.50..0.75: Skirt dark pleat with gold hem pinstripe near bottom
        (3,0) u=0.75..1.00: Skirt cream front panel (#F0DFCD) with subtle vertical pleat shading
      Row 1 (y=512..1024, v=0.50..0.75):
        (0,1) u=0.00..0.25: Dark chocolate leather (#553F32) with soft grain & stitching
        (1,1) u=0.25..0.50: Muted metallic gold (#CD9F54) with subtle specular gradient
        (2,1) u=0.50..0.75: Black thigh-high stocking (#302824) with subtle sheen
        (3,1) u=0.75..1.00: Dark glove fabric (#39302B)
      Row 2 (y=1024..1536, v=0.25..0.50):
        (0,2) u=0.00..0.25: Boot dark lugged sole (#261E1A)
        (1,2) u=0.25..0.50: Boot cuff leather with gold V-trim edge
    """
    w, h = 2048, 2048
    img = Image.new("RGB", (w, h), PALETTE["charcoal"])
    draw = ImageDraw.Draw(img)

    # (0,0) Inner shirt fabric
    draw.rectangle([0, 0, 512, 512], fill=PALETTE["charcoal"])
    # (1,0) Inner shirt front chest panel (gold collar trim at top + vertical thin gold line + 2 diamonds)
    draw.rectangle([512, 0, 1024, 512], fill=PALETTE["charcoal"])
    draw.rectangle([512, 24, 1024, 42], fill=PALETTE["gold"])
    draw.line([(768, 42), (768, 340)], fill=PALETTE["gold"], width=5)
    for dy, r in ((110, 22), (240, 26), (325, 16)):
        pts = [(768, dy - r), (768 + int(r * 0.65), dy), (768, dy + r), (768 - int(r * 0.65), dy)]
        draw.polygon(pts, fill=PALETTE["gold_bright"], outline=PALETTE["gold_dark"])

    # (2,0) Skirt dark pleat with gold pinstripe near bottom (y=430..455)
    draw.rectangle([1024, 0, 1536, 512], fill=PALETTE["charcoal_dark"])
    draw.rectangle([1024, 434, 1536, 452], fill=PALETTE["gold"])
    draw.rectangle([1024, 480, 1536, 512], fill=PALETTE["charcoal"])

    # (3,0) Skirt cream front pleated panel
    draw.rectangle([1536, 0, 2048, 512], fill=PALETTE["cloak_base"])
    draw.rectangle([1536, 466, 2048, 512], fill=PALETTE["charcoal"])  # thin dark bottom rim

    # (0,1) Dark chocolate leather (boots, belt, garter)
    draw.rectangle([0, 512, 512, 1024], fill=PALETTE["leather_dark"])
    for y in range(512, 1024, 4):
        if (y // 4) % 2 == 0:
            draw.line([(0, y), (512, y)], fill=PALETTE["leather_mid"], width=1)
    # Subtle stitch lines near top/bottom
    for x in range(12, 500, 18):
        draw.line([(x, 540), (x + 10, 540)], fill=PALETTE["gold_dark"], width=3)
        draw.line([(x, 996), (x + 10, 996)], fill=PALETTE["gold_dark"], width=3)

    # (1,1) Muted gold metallic
    for y in range(512, 1024):
        t = (y - 512) / 511.0
        col = lerp_color(PALETTE["gold_bright"], PALETTE["gold_dark"], abs(t - 0.35) * 1.1)
        draw.line([(512, y), (1024, y)], fill=col)

    # (2,1) Black thigh-high stocking with slight nylon vertical sheen
    for x in range(1024, 1536):
        t = abs((x - 1280) / 256.0)
        col = lerp_color((64, 54, 48), (38, 32, 29), t)
        draw.line([(x, 512), (x, 1024)], fill=col)
    draw.rectangle([1024, 512, 1536, 548], fill=(32, 26, 24))  # top cuff band

    # (3,1) Dark glove fabric
    draw.rectangle([1536, 512, 2048, 1024], fill=PALETTE["charcoal"])

    # (0,2) Boot dark lugged sole
    draw.rectangle([0, 1024, 512, 1536], fill=PALETTE["sole_dark"])

    # (1,2) Boot folded cuff leather with gold trim edge at bottom
    draw.rectangle([512, 1024, 1024, 1536], fill=PALETTE["leather_dark"])
    draw.rectangle([512, 1492, 1024, 1524], fill=PALETTE["gold"])

    img.save(os.path.join(OUT_DIR, "tex_outfit.png"))


if __name__ == "__main__":
    make_skin_texture()
    make_eye_texture()
    make_hair_texture()
    make_cloak_texture()
    make_outfit_texture()
    print("Generated all Hikari textures in:", OUT_DIR)
