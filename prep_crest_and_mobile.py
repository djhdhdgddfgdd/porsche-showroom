import os
import re
import xml.etree.ElementTree as ET
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

BASE = r"C:\Users\a\.gemini\antigravity\scratch\porsche-showroom\assets"
COLORS = ["emerald", "sapphire", "crimson", "gold", "amethyst"]

W, H = 1344, 756
MW, MH = 720, 1560  # Exact 9:19.5 modern phone ratio

os.makedirs(f"{BASE}/leds", exist_ok=True)
os.makedirs(f"{BASE}/wheels", exist_ok=True)
os.makedirs(f"{BASE}/mobile", exist_ok=True)
os.makedirs(f"{BASE}/branding", exist_ok=True)
os.makedirs(f"{BASE}/qa", exist_ok=True)

REAR_HUB = (379.0, 519.0, 50.5, 56.5)
FRONT_HUB = (876.0, 539.5, 55.5, 60.5)


def prepare_authentic_crest_svg():
    """Produce transparent official Porsche Stuttgart shield SVG & inspect whether full-color SVG can crop cleanly."""
    # Clean porsche_3.svg -> authentic vector crest path without white box, rich brushed Porsche metallic gold
    s3_path = f"{BASE}/branding/porsche_3.svg"
    if os.path.exists(s3_path):
        s3 = open(s3_path, "r", encoding="utf-8").read()
        s3 = s3.replace('<path fill="#fff" d="M0 0h192.756v192.756H0V0z"/>', "")
        s3 = s3.replace('width="2500" height="2500"', 'width="160" height="196"')
        s3 = s3.replace('viewBox="0 0 192.756 192.756"', 'viewBox="20 2 152 188"')
        # Brushed Stuttgart gold + faint dark obsidian relief behind
        s3 = s3.replace(
            '<g fill-rule="evenodd" clip-rule="evenodd">',
            '<defs><linearGradient id="pgold" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0%" stop-color="#f3dca0"/>'
            '<stop offset="52%" stop-color="#caa358"/>'
            '<stop offset="100%" stop-color="#e9cc84"/>'
            '</linearGradient></defs>'
            '<g fill="url(#pgold)" fill-rule="evenodd" clip-rule="evenodd">'
        )
        open(f"{BASE}/branding/porsche_crest_gold.svg", "w", encoding="utf-8").write(s3)
        print("Created transparent porsche_crest_gold.svg cleanly.")

    # Check if porsche_2.svg (full color!) contains the shield bounded nicely so we can also test full-color crest!
    s2_path = f"{BASE}/branding/porsche_2.svg"
    if os.path.exists(s2_path):
        s2 = open(s2_path, "r", encoding="utf-8").read()
        # Let's check shield horizontal bounds from lines read earlier: shield outer frame spans x ~ 750..1460, y ~ 0..770? Wait: let's parse numeric coords inside paths before any text bottom
        # Extract all numbers in viewBox & M commands
        m_coords = [(float(x), float(y)) for x, y in re.findall(r'M([0-9.]+)[ ,]([0-9.]+)', s2)]
        xs = [p[0] for p in m_coords]
        ys = [p[1] for p in m_coords]
        print(f"porsche_2 M bounds: x=[{min(xs):.1f}..{max(xs):.1f}], y=[{min(ys):.1f}..{max(ys):.1f}]")


def build_mobile_matched_to_desktop():
    """Place exact 1:1 un-stretched desktop showroom crop cleanly centered on 720x1560 obsidian canvas."""
    fixed_desktop = Image.open(f"{BASE}/backgrounds/bg_showroom_fixed.jpg").convert("RGB").resize((W, H), Image.LANCZOS)

    # Crop x=[156..1198] (1042px wide -> ~89.2% car width in 720px portrait!)
    crop_x0, crop_x1 = 156, 1198
    crop_w = crop_x1 - crop_x0
    scale_m = MW / float(crop_w)  # 0.69098
    sh = int(round(H * scale_m))  # 522px native un-stretched desktop scene height!

    desk_crop = fixed_desktop.crop((crop_x0, 0, crop_x1, H)).resize((MW, sh), Image.LANCZOS)
    desk_arr = np.array(desk_crop).astype(np.float32)

    mob_np = np.zeros((MH, MW, 3), dtype=np.float32)
    scene_y = 335  # Centered cleanly below 88px mobile header and well above bottom controls

    # 1) Upper smooth obsidian ceiling extending smoothly above scene_y
    ceil_row = desk_arr[6:52].copy()
    ceil_tile = np.concatenate([ceil_row, ceil_row[::-1]], axis=0)
    for y0 in range(0, scene_y + 20, ceil_tile.shape[0]):
        h_blk = min(ceil_tile.shape[0], scene_y + 20 - y0)
        mob_np[y0:y0 + h_blk] = ceil_tile[:h_blk]
    mob_np[:scene_y] *= np.linspace(0.22, 0.94, scene_y)[:, None, None]

    # 2) Mirror concrete floor strip downward smoothly below bot_start & apply single continuous cosine dark obsidian fade [775..1060] -> ZERO seam!
    bot_start = scene_y + sh  # 857
    fl_ext_strip = desk_arr[-75:][::-1]  # mirrored bottom texture avoids hard repeat discontinuity
    fl_blur = np.array(Image.fromarray(fl_ext_strip.astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=10.0))).astype(np.float32)
    mob_np[scene_y:bot_start] = desk_arr
    # Tile smooth mirrored concrete cleanly downward
    y_cur = bot_start
    while y_cur < MH:
        blk = fl_blur if ((y_cur - bot_start) // 75) % 2 == 0 else fl_blur[::-1]
        take = min(len(blk), MH - y_cur)
        mob_np[y_cur:y_cur + take] = blk[:take]
        y_cur += take

    # Top cable fade
    b_top = 0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, 44)))[:, None, None]
    mob_np[scene_y:scene_y + 44] = ceil_tile[:44] * 0.92 * (1.0 - b_top) + desk_arr[:44] * b_top

    # Single continuous C1 cosine vignette across concrete floor [775..1070] into pure #050608
    vig_start, vig_end = 775, 1070
    t_vig = np.linspace(0.0, 1.0, vig_end - vig_start)
    w_vig = (0.5 * (1.0 + np.cos(np.pi * t_vig)))[:, None, None]
    obs_bg = np.array([5.0, 6.0, 8.0], dtype=np.float32)
    mob_np[vig_start:vig_end] = mob_np[vig_start:vig_end] * w_vig + obs_bg * (1.0 - w_vig)
    mob_np[vig_end:] = obs_bg

    Image.fromarray(np.clip(mob_np, 0, 255).astype(np.uint8)).save(
        f"{BASE}/mobile/bg_showroom_mobile.jpg", quality=92
    )

    # Mobile LED & Floor: exact 1:1 un-stretched scene alignment + C1 continuous floor glow!
    for c in COLORS:
        led_d = Image.open(f"{BASE}/leds/led_{c}.png").convert("RGBA").crop((crop_x0, 0, crop_x1, H)).resize((MW, sh), Image.LANCZOS)
        mob_led = Image.new("RGBA", (MW, MH), (0, 0, 0, 0))
        mob_led.paste(led_d, (0, scene_y))
        mob_led.save(f"{BASE}/mobile/led_{c}_mobile.png")

        fl_d = Image.open(f"{BASE}/floors/floor_{c}.png").convert("RGBA").crop((crop_x0, 0, crop_x1, H)).resize((MW, sh), Image.LANCZOS)
        fl_arr = np.array(fl_d).astype(np.float32)

        mob_fl_arr = np.zeros((MH, MW, 4), dtype=np.float32)
        mob_fl_arr[scene_y:bot_start] = fl_arr
        # Continue mirrored softened floor glow cleanly downward before continuous fade [790..1040]
        fl_mir = np.array(Image.fromarray(fl_arr[-80:][::-1].astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=12.0))).astype(np.float32)
        fl_ext_end = min(MH, bot_start + 210)
        y_f = bot_start
        while y_f < fl_ext_end:
            blk = fl_mir if ((y_f - bot_start) // 80) % 2 == 0 else fl_mir[::-1]
            take = min(len(blk), fl_ext_end - y_f)
            mob_fl_arr[y_f:y_f + take] = blk[:take]
            y_f += take

        # Apply single continuous C1 alpha cosine roll-off [790..1040] -> zero crease line!
        f_v0, f_v1 = 790, fl_ext_end
        tf = np.linspace(0.0, 1.0, f_v1 - f_v0)
        wf = (0.5 * (1.0 + np.cos(np.pi * tf)))[:, None, None]
        mob_fl_arr[f_v0:f_v1, :, 3:4] *= wf
        mob_fl_arr[f_v1:, :, 3:4] = 0.0

        Image.fromarray(np.clip(mob_fl_arr, 0, 255).astype(np.uint8)).save(
            f"{BASE}/mobile/floor_{c}_mobile.png"
        )

    # Exact 1:1 Mobile CarRig CSS matching scene_y = 335:
    # left = -156 / 1042 = -14.971%
    # width = 1344 / 1042 = 128.983%
    # top = 335 / 1560 = 21.474%
    # height = sh / 1560 = 522 / 1560 = 33.462%
    print("MOBILE_CAR_RIG CSS -> left: -14.971%; top: 21.474%; width: 128.983%; height: 33.462%;")


def build_qa_sheet():
    def screen_blend(base_rgb, rgba_top):
        b = np.array(base_rgb).astype(np.float32)
        t = np.array(rgba_top).astype(np.float32)
        top_pm = t[..., :3] * (t[..., 3:4] / 255.0)
        res = 255.0 - (255.0 - b) * (255.0 - top_pm) / 255.0
        return Image.fromarray(np.clip(res, 0, 255).astype(np.uint8))

    fixed_desktop = Image.open(f"{BASE}/backgrounds/bg_showroom_fixed.jpg").convert("RGB")
    qa = Image.new("RGB", (1300, 860), (14, 16, 21))
    draw = ImageDraw.Draw(qa)

    d_comp = screen_blend(fixed_desktop, Image.open(f"{BASE}/floors/floor_sapphire.png").convert("RGBA"))
    d_comp = screen_blend(d_comp, Image.open(f"{BASE}/leds/led_sapphire.png").convert("RGBA"))
    d_body = Image.open(f"{BASE}/cars/car_sapphire.png").convert("RGBA")
    d_comp.paste(d_body, (0, 0), d_body)
    qa.paste(d_comp.resize((720, 405), Image.LANCZOS), (24, 24))
    draw.text((24, 440), "Desktop 16:9 Sapphire Framing (Reference)", fill=(235, 240, 248))

    m_bg = Image.open(f"{BASE}/mobile/bg_showroom_mobile.jpg").convert("RGB")
    m_fl = Image.open(f"{BASE}/mobile/floor_sapphire_mobile.png").convert("RGBA")
    m_led = Image.open(f"{BASE}/mobile/led_sapphire_mobile.png").convert("RGBA")
    m_comp = screen_blend(screen_blend(m_bg, m_fl), m_led)
    scale_m = MW / 1042.0
    m_car = Image.open(f"{BASE}/cars/car_sapphire.png").convert("RGBA").crop((156, 0, 1198, H)).resize((MW, int(round(H * scale_m))), Image.LANCZOS)
    m_comp.paste(m_car, (0, 335), m_car)
    qa.paste(m_comp.resize((370, 802), Image.LANCZOS), (820, 24))
    draw.text((820, 834), "Mobile 9:19.5 (1:1 Native Desktop Room Proportions)", fill=(235, 240, 248))

    qa.save(f"{BASE}/qa/qa_v3_mobile_match.jpg", quality=92)


if __name__ == "__main__":
    prepare_authentic_crest_svg()
    build_mobile_matched_to_desktop()
    build_qa_sheet()
