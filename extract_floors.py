import os, numpy as np
from PIL import Image, ImageFilter

base_out = r"C:\Users\a\.gemini\antigravity\scratch\porsche-showroom\assets"
os.makedirs(os.path.join(base_out, "floors"), exist_ok=True)

empty_arr = np.array(Image.open(os.path.join(base_out, "backgrounds", "bg_empty_neutral.jpg")).convert("RGB"), dtype=np.float32)
H, W, _ = empty_arr.shape

# Create 100% neutral obsidian architectural showroom base (zero green color cast!)
gray_lum = (0.299 * empty_arr[:, :, 0] + 0.587 * empty_arr[:, :, 1] + 0.114 * empty_arr[:, :, 2])[:, :, None]
# Keep subtle deep obsidian steel-charcoal tone
fixed_bg = np.clip(gray_lum * np.array([[[0.96, 0.98, 1.03]]], dtype=np.float32) * 0.92, 0, 255).astype(np.uint8)
fixed_path = os.path.join(base_out, "backgrounds", "bg_showroom_fixed.jpg")
Image.fromarray(fixed_bg, "RGB").save(fixed_path, "JPEG", quality=95)
print("SAVED FIXED BG:", fixed_path)

# Extract pure smooth RGBA Floor + Lower-Wall Light Bounce Overlay per color (`floor_<k>.png`)
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
fx = (xx - W * 0.49) / (W * 0.41)
fy = (yy - H * 0.74) / (H * 0.27)
t = np.clip((yy - H * 0.40) / (H * 0.24), 0.0, 1.0)
smooth_floor_t = t * t * (3.0 - 2.0 * t)
floor_mask = np.exp(-(fx * fx * 0.85 + fy * fy * 1.25)) * smooth_floor_t

wall_fx = (xx - W * 0.49) / (W * 0.46)
wall_fy = (yy - H * 0.44) / (H * 0.28)
wall_mask = np.exp(-(wall_fx * wall_fx + wall_fy * wall_fy)) * 0.28 * np.clip((yy - H * 0.25) / (H * 0.20), 0.0, 1.0)

lum_ratio = np.clip(gray_lum[:, :, 0] / 82.0, 0.20, 1.40)
intensity = np.clip((floor_mask * 0.92 + wall_mask) * lum_ratio, 0.0, 1.0)

theme_rgb = {
    "emerald":  (24, 185, 108),
    "sapphire": (36, 132, 248),
    "crimson":  (222, 42, 60),
    "gold":     (238, 174, 68),
    "amethyst": (172, 74, 232),
}

for k, (r, g, b) in theme_rgb.items():
    rgba = np.zeros((H, W, 4), dtype=np.uint8)
    rgba[:, :, 0] = r
    rgba[:, :, 1] = g
    rgba[:, :, 2] = b
    rgba[:, :, 3] = np.clip(intensity * 185.0, 0, 220).astype(np.uint8)
    out_p = os.path.join(base_out, "floors", f"floor_{k}.png")
    Image.fromarray(rgba, "RGBA").save(out_p, "PNG")
    print(f"[floor_{k}] SAVED RGBA -> {out_p}")

# Build QA preview showing fixed bg + emerald/sapphire/crimson/gold/amethyst floor bounce ONLY
tw, th = 640, 360
canvas = Image.new("RGB", (tw * 2, th * 3), (12, 14, 18))
bg_rs = Image.fromarray(fixed_bg).resize((tw, th), Image.Resampling.LANCZOS).convert("RGBA")
for i, k in enumerate(("emerald", "sapphire", "crimson", "gold", "amethyst")):
    fl = Image.open(os.path.join(base_out, "floors", f"floor_{k}.png")).convert("RGBA").resize((tw, th), Image.Resampling.LANCZOS)
    comp = bg_rs.copy()
    comp.alpha_composite(fl)
    canvas.paste(comp.convert("RGB"), ((i % 2) * tw, (i // 2) * th))
canvas.save(os.path.join(base_out, "qa", "qa_fixed_plus_floors.jpg"), "JPEG", quality=92)
print("FLOOR_QA_READY")
