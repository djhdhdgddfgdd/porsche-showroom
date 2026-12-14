import os, numpy as np
from PIL import Image

base_out = r"C:\Users\a\.gemini\antigravity\scratch\porsche-showroom\assets"
empty_arr = np.array(Image.open(os.path.join(base_out, "backgrounds", "bg_empty_neutral.jpg")).convert("RGB"), dtype=np.float32)
H, W, _ = empty_arr.shape
gray_lum = (0.299 * empty_arr[:, :, 0] + 0.587 * empty_arr[:, :, 1] + 0.114 * empty_arr[:, :, 2])[:, :, None]
neutral_bg = np.clip(empty_arr * 0.22 + gray_lum * 0.78, 0, 255)

yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
fx = (xx - W * 0.49) / (W * 0.40)
fy = (yy - H * 0.74) / (H * 0.27)
t = np.clip((yy - H * 0.42) / (H * 0.24), 0.0, 1.0)
smooth_floor_t = t * t * (3.0 - 2.0 * t)
floor_mask = np.exp(-(fx * fx * 0.85 + fy * fy * 1.25)) * smooth_floor_t

wall_fx = (xx - W * 0.49) / (W * 0.48)
wall_fy = (yy - H * 0.36) / (H * 0.34)
wall_mask = np.exp(-(wall_fx * wall_fx + wall_fy * wall_fy)) * 0.28
amb_mask = np.clip(floor_mask * 0.88 + wall_mask, 0.0, 1.0)[:, :, None]

theme_rgb = {
    "emerald":  np.array([22, 165, 92], dtype=np.float32),
    "sapphire": np.array([28, 118, 235], dtype=np.float32),
    "crimson":  np.array([205, 36, 52], dtype=np.float32),
    "gold":     np.array([224, 164, 62], dtype=np.float32),
    "amethyst": np.array([156, 62, 218], dtype=np.float32),
}
lum_ratio = np.clip(gray_lum / 88.0, 0.16, 1.35)
for k, col in theme_rgb.items():
    bg_themed = neutral_bg * 0.90 + col[None, None, :] * amb_mask * lum_ratio * 0.60
    bg_themed = np.clip(bg_themed, 0, 255).astype(np.uint8)
    Image.fromarray(bg_themed, "RGB").save(os.path.join(base_out, "backgrounds", f"bg_{k}.jpg"), "JPEG", quality=95)

tw, th = 640, 360
canvas = Image.new("RGB", (tw * 2, th * 3), (18, 22, 28))
for i, k in enumerate(("emerald", "sapphire", "crimson", "gold", "amethyst")):
    im = Image.open(os.path.join(base_out, "backgrounds", f"bg_{k}.jpg")).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
    canvas.paste(im, ((i % 2) * tw, (i // 2) * th))
canvas.save(os.path.join(base_out, "qa", "qa_bgs.jpg"), "JPEG", quality=92)
print("FIXED_BGS_OK")
