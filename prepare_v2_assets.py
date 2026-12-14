import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

BASE = r"C:\Users\a\.gemini\antigravity\scratch\porsche-showroom\assets"
COLORS = ["emerald", "sapphire", "crimson", "gold", "amethyst"]

W, H = 1344, 756
MW, MH = 720, 1560  # Exact 9:19.5 modern smartphone ratio -> 0px unwanted horizontal crop at 390x844!

os.makedirs(f"{BASE}/leds", exist_ok=True)
os.makedirs(f"{BASE}/wheels", exist_ok=True)
os.makedirs(f"{BASE}/mobile", exist_ok=True)
os.makedirs(f"{BASE}/qa", exist_ok=True)

REAR_HUB = (379.0, 519.0, 50.5, 56.5)   # cx, cy, rx, ry
FRONT_HUB = (876.0, 539.5, 55.5, 60.5)  # cx, cy, rx, ry


def build_fixed_showroom_with_lamp():
    """Bake crisp monochrome anodized metal ceiling housing & cables permanently onto bg_showroom_fixed.jpg."""
    bg_neutral = Image.open(f"{BASE}/backgrounds/bg_empty_neutral.jpg").convert("RGB").resize((W, H), Image.LANCZOS)
    bg_arr = np.array(bg_neutral).astype(np.float32)
    lum_bg = 0.299 * bg_arr[..., 0] + 0.587 * bg_arr[..., 1] + 0.114 * bg_arr[..., 2]
    bg_obs = np.stack([lum_bg * 0.95, lum_bg * 0.98, lum_bg * 1.03], axis=2) * 0.72

    heroes = [np.array(Image.open(f"{BASE}/hero/hero_{c}.jpg").convert("RGB").resize((W, H), Image.LANCZOS)).astype(np.float32)[:235] for c in COLORS]
    lights = [np.array(Image.open(f"{BASE}/lights/light_{c}.png").convert("RGBA").resize((W, H), Image.LANCZOS)).astype(np.float32)[:235] for c in COLORS]

    med_ceil = np.median(np.stack(heroes, axis=0), axis=0)
    lum_ceil = 0.299 * med_ceil[..., 0] + 0.587 * med_ceil[..., 1] + 0.114 * med_ceil[..., 2]

    # Turn LED diffuser channel to matte dark graphite (#101216) when unlit; preserve steel frame & 4 suspension cables
    tube_mask = np.clip((lum_ceil - 76.0) / 68.0, 0.0, 1.0)
    frame_gray = lum_ceil * (1.0 - tube_mask) + 14.0 * tube_mask
    frame_rgb = np.stack([frame_gray * 0.96, frame_gray * 0.99, frame_gray * 1.04], axis=2)

    avg_alpha = np.mean([l[..., 3] for l in lights], axis=0) / 255.0
    lamp_mask = np.clip(avg_alpha * 1.4, 0.0, 1.0)[..., None]

    bg_obs[:235] = bg_obs[:235] * (1.0 - lamp_mask) + frame_rgb * lamp_mask
    fixed_img = Image.fromarray(np.clip(bg_obs, 0, 255).astype(np.uint8))
    fixed_img.save(f"{BASE}/backgrounds/bg_showroom_fixed.jpg", quality=93)
    return fixed_img


def extract_pure_leds():
    """Extract ONLY the bright glowing LED diffuser strip + saturated neon halo (housing stays on fixed BG)."""
    for c in COLORS:
        l_img = Image.open(f"{BASE}/lights/light_{c}.png").convert("RGBA").resize((W, H), Image.LANCZOS)
        arr = np.array(l_img).astype(np.float32)
        rgb = arr[..., :3]
        mx = rgb.max(axis=2)
        mn = rgb.min(axis=2)
        chroma = mx - mn

        sat_gate = np.clip((chroma - 34.0) / 45.0, 0.0, 1.0)
        core_gate = np.clip((mx - 140.0) / 55.0, 0.0, 1.0)
        led_gate = np.maximum(sat_gate, core_gate)

        y_fade = np.ones((H, 1), dtype=np.float32)
        y_fade[215:, 0] = 0.0
        y_fade[195:215, 0] = np.linspace(1.0, 0.0, 20)

        arr[..., 3] = np.clip(arr[..., 3] * led_gate * y_fade, 0, 255)
        Image.fromarray(arr.astype(np.uint8)).save(f"{BASE}/leds/led_{c}.png")


def extract_circular_wheel_and_body(color):
    """Extract circular un-squashed 128x128 spinning wheels & plug dark inner brake wells in body layer."""
    car_im = Image.open(f"{BASE}/cars/car_{color}.png").convert("RGBA").resize((W, H), Image.LANCZOS)
    car_arr = np.array(car_im).astype(np.float32)

    out_size = 128
    half = out_size / 2.0
    yy_dst, xx_dst = np.mgrid[0:out_size, 0:out_size]
    dx_n = (xx_dst - half + 0.5) / (half - 4.0)
    dy_n = (yy_dst - half + 0.5) / (half - 4.0)
    r_n = np.sqrt(dx_n * dx_n + dy_n * dy_n)
    alpha_circle = np.clip((1.0 - r_n) / 0.05, 0.0, 1.0) * 255.0

    for wheel_name, (cx, cy, rx, ry) in [("rear", REAR_HUB), ("front", FRONT_HUB)]:
        src_x = cx + dx_n * rx
        src_y = cy + dy_n * ry
        x0 = np.clip(np.floor(src_x).astype(int), 0, W - 2)
        y0 = np.clip(np.floor(src_y).astype(int), 0, H - 2)
        wx = (src_x - x0)[..., None]
        wy = (src_y - y0)[..., None]

        sampled = (
            car_arr[y0, x0] * (1 - wx) * (1 - wy)
            + car_arr[y0, x0 + 1] * wx * (1 - wy)
            + car_arr[y0 + 1, x0] * (1 - wx) * wy
            + car_arr[y0 + 1, x0 + 1] * wx * wy
        )
        sampled[..., 3] = np.minimum(sampled[..., 3], alpha_circle)
        Image.fromarray(np.clip(sampled, 0, 255).astype(np.uint8)).save(
            f"{BASE}/wheels/wheel_{wheel_name}_{color}.png"
        )

        yy_b, xx_b = np.ogrid[0:H, 0:W]
        r_ell = np.sqrt(((xx_b - cx) / (rx * 0.96)) ** 2 + ((yy_b - cy) / (ry * 0.96)) ** 2)
        plug = np.clip((1.0 - r_ell) / 0.08, 0.0, 1.0)[..., None]
        car_arr[..., :3] = car_arr[..., :3] * (1.0 - plug) + np.array([11.0, 12.0, 15.0]) * plug

    Image.fromarray(np.clip(car_arr, 0, 255).astype(np.uint8)).save(f"{BASE}/cars/car_body_{color}.png")


def build_mobile_suite(fixed_desktop):
    """Build exact 720x1560 (9:19.5) mobile suite so full car + full ceiling lamp fit inside 390x844 with zero crop."""
    # Crop horizontal showroom window aligned symmetrically with car center:
    # Car center x = 677 -> crop x = [150..1204] (1054px wide) covers 100% of car (212..1142 = 930px) + 62px margin per side!
    # Wait: ceiling lamp x=[181..1162] (981px wide) ALSO fits 100% inside [150..1204] with 31-42px margin per side!
    crop_x0, crop_x1 = 150, 1204
    crop_w = crop_x1 - crop_x0  # 1054px -> scaled to MW=720 gives scale_m = 0.6831, car = 88.2% of mobile screen width!
    scale_m = MW / float(crop_w)
    sh = int(round(H * scale_m))  # ~516px

    desk_crop = fixed_desktop.crop((crop_x0, 0, crop_x1, H)).resize((MW, sh), Image.LANCZOS)
    desk_arr = np.array(desk_crop).astype(np.float32)

    mob_np = np.zeros((MH, MW, 3), dtype=np.float32)

    # 1) Obsidian concrete upper ceiling y=0..330
    ceil_sample = desk_arr[4:56].copy()
    tile = np.concatenate([ceil_sample, ceil_sample[::-1]], axis=0)
    for y0 in range(0, 340, tile.shape[0]):
        h_blk = min(tile.shape[0], 340 - y0)
        mob_np[y0:y0 + h_blk] = tile[:h_blk]
    mob_np[:340] *= np.linspace(0.28, 0.94, 340)[:, None, None]

    # 2) Suspended dark metal ceiling housing at lamp_y = 290..(290 + ceil_h)
    ceil_h = int(round(230 * scale_m))  # ~157px
    lamp_y = 290
    mob_np[lamp_y:lamp_y + ceil_h] = desk_arr[:ceil_h]
    b_top = np.linspace(0.0, 1.0, 42)[:, None, None]
    mob_np[lamp_y:lamp_y + 42] = tile[:42] * 0.9 * (1.0 - b_top) + desk_arr[:42] * b_top

    # 3) Concrete architectural pillars stretched cleanly down to wall_end_y = 895
    wall_y0 = int(round(235 * scale_m))
    wall_y1 = int(round(445 * scale_m))
    wall_end_y = 895
    col_h = wall_end_y - (lamp_y + ceil_h)
    col_arr = np.array(Image.fromarray(desk_arr[wall_y0:wall_y1].astype(np.uint8)).resize((MW, col_h + 60), Image.BICUBIC)).astype(np.float32)
    mob_np[lamp_y + ceil_h:wall_end_y] = col_arr[:col_h]

    b_mid = np.linspace(0.0, 1.0, 28)[:, None, None]
    mob_np[lamp_y + ceil_h - 14:lamp_y + ceil_h + 14] = (
        desk_arr[ceil_h - 14:ceil_h + 14] * (1.0 - b_mid) + col_arr[:28] * b_mid
    )

    # 4) Seamless infinity concrete showroom floor y = 815..1560
    fl_y0 = int(round(560 * scale_m))
    fl_y1 = int(round(745 * scale_m))
    fl_clean = Image.fromarray(desk_arr[fl_y0:fl_y1].astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=4.5))
    fl_start = 815
    fl_h = MH - fl_start
    fl_stretch = np.array(fl_clean.resize((MW, fl_h), Image.BICUBIC)).astype(np.float32)
    b_horizon = np.linspace(0.0, 1.0, 110)[:, None, None]
    fl_stretch[:110] = mob_np[fl_start:fl_start + 110] * (1.0 - b_horizon) + fl_stretch[:110] * b_horizon
    v_fade = np.ones((fl_h, 1, 1), dtype=np.float32)
    v_fade[290:] = np.linspace(1.0, 0.20, fl_h - 290)[:, None, None]
    mob_np[fl_start:] = fl_stretch * v_fade

    Image.fromarray(np.clip(mob_np, 0, 255).astype(np.uint8)).save(
        f"{BASE}/mobile/bg_showroom_mobile.jpg", quality=92
    )

    for c in COLORS:
        led_d = Image.open(f"{BASE}/leds/led_{c}.png").convert("RGBA").crop((crop_x0, 0, crop_x1, H)).resize((MW, sh), Image.LANCZOS)
        mob_led = Image.new("RGBA", (MW, MH), (0, 0, 0, 0))
        mob_led.paste(led_d.crop((0, 0, MW, ceil_h + 14)), (0, lamp_y))
        mob_led.save(f"{BASE}/mobile/led_{c}_mobile.png")

        fl_d = Image.open(f"{BASE}/floors/floor_{c}.png").convert("RGBA").crop((crop_x0, 0, crop_x1, H)).resize((MW, sh), Image.LANCZOS)
        fl_d_arr = np.array(fl_d).astype(np.float32)
        fl_glow_src = Image.fromarray(fl_d_arr[int(round(495 * scale_m)):].astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=5.0))
        fl_s_arr = np.array(fl_glow_src.resize((MW, 590), Image.BICUBIC)).astype(np.float32)
        edge_f = np.ones((590, 1, 1), dtype=np.float32)
        edge_f[:85] = np.linspace(0.0, 1.0, 85)[:, None, None]
        edge_f[-150:] = np.linspace(1.0, 0.0, 150)[:, None, None]
        fl_s_arr[..., 3:4] *= edge_f
        mob_fl = Image.new("RGBA", (MW, MH), (0, 0, 0, 0))
        mob_fl.paste(Image.fromarray(np.clip(fl_s_arr, 0, 255).astype(np.uint8)), (0, 800))
        mob_fl.save(f"{BASE}/mobile/floor_{c}_mobile.png")


def build_qa_sheet(fixed_bg):
    def screen_blend(base_rgb, rgba_top):
        b = np.array(base_rgb).astype(np.float32)
        t = np.array(rgba_top).astype(np.float32)
        top_pm = t[..., :3] * (t[..., 3:4] / 255.0)
        res = 255.0 - (255.0 - b) * (255.0 - top_pm) / 255.0
        return Image.fromarray(np.clip(res, 0, 255).astype(np.uint8))

    qa = Image.new("RGB", (1440, 960), (14, 16, 21))
    draw = ImageDraw.Draw(qa)

    # Desktop Crimson preview
    comp_d = screen_blend(fixed_bg, Image.open(f"{BASE}/floors/floor_crimson.png").convert("RGBA"))
    comp_d = screen_blend(comp_d, Image.open(f"{BASE}/leds/led_crimson.png").convert("RGBA"))
    body_c = Image.open(f"{BASE}/cars/car_body_crimson.png").convert("RGBA")
    comp_d.paste(body_c, (0, 0), body_c)
    for wname, (cx, cy, rx, ry) in [("rear", REAR_HUB), ("front", FRONT_HUB)]:
        w_rot = Image.open(f"{BASE}/wheels/wheel_{wname}_crimson.png").convert("RGBA").rotate(-35, resample=Image.BICUBIC)
        w_ell = w_rot.resize((int(round(rx * 2 * (128.0 / 120.0))), int(round(ry * 2 * (128.0 / 120.0)))), Image.LANCZOS)
        comp_d.paste(w_ell, (int(round(cx - w_ell.width / 2)), int(round(cy - w_ell.height / 2))), w_ell)
    qa.paste(comp_d.resize((680, 382), Image.LANCZOS), (24, 24))
    draw.text((24, 414), "Desktop 16:9 Crimson + Rotated Wheels", fill=(235, 240, 248))

    # Mobile 9:19.5 Emerald preview aligned seamlessly!
    m_bg = Image.open(f"{BASE}/mobile/bg_showroom_mobile.jpg").convert("RGB")
    m_fl = Image.open(f"{BASE}/mobile/floor_emerald_mobile.png").convert("RGBA")
    m_led = Image.open(f"{BASE}/mobile/led_emerald_mobile.png").convert("RGBA")
    m_comp = screen_blend(screen_blend(m_bg, m_fl), m_led)
    scale_m = MW / 1054.0
    m_car = Image.open(f"{BASE}/cars/car_emerald.png").convert("RGBA").crop((150, 0, 1204, H)).resize((MW, int(round(H * scale_m))), Image.LANCZOS)
    # In mobile canvas 720x1560, put car at top ~465 so tires rest cleanly ~889 on floor glow!
    m_comp.paste(m_car, (0, 465), m_car)
    qa.paste(m_comp.resize((360, 780), Image.LANCZOS), (920, 24))
    draw.text((920, 814), "Mobile 9:19.5 (390x844 ratio) — Zero Seam, Zero Crop", fill=(235, 240, 248))

    # Print exact CSS positioning formula for mobile car-rig alignment
    # Crop [150..1204] = 1054px -> rig full width is 1344/1054 = 127.514% of MW
    # Rig left = -150 / 1054 = -14.231% of MW
    # Rig top = 465 / 1560 = 29.808% of MH
    # Rig height = (756 * 720 / 1054) / 1560 = 516.43 / 1560 = 33.105% of MH
    print(f"MOBILE_CAR_RIG CSS -> left: -14.231%; top: 29.808%; width: 127.514%; height: 33.105%;")

    qa.save(f"{BASE}/qa/qa_v2_all.jpg", quality=92)


if __name__ == "__main__":
    fixed = build_fixed_showroom_with_lamp()
    extract_pure_leds()
    for c in COLORS:
        extract_circular_wheel_and_body(c)
    build_mobile_suite(fixed)
    build_qa_sheet(fixed)
    print("V2 POLISHED ASSETS DONE.")
