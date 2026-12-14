import os, json, uuid, urllib.request
import numpy as np
from PIL import Image, ImageFilter

brain = r"C:\Users\a\.gemini\antigravity\brain\76569359-d981-4655-810b-dad7d19f1ce8"
base_out = r"C:\Users\a\.gemini\antigravity\scratch\porsche-showroom\assets"
for sub in ("hero", "cars", "lights", "backgrounds", "qa"):
    os.makedirs(os.path.join(base_out, sub), exist_ok=True)

heroes = {
    "emerald": os.path.join(base_out, "hero", "hero_emerald.jpg"),
    "sapphire": os.path.join(base_out, "hero", "hero_sapphire.jpg"),
    "crimson": os.path.join(base_out, "hero", "hero_crimson.jpg"),
    "gold": os.path.join(base_out, "hero", "hero_gold.jpg"),
    "amethyst": os.path.join(base_out, "hero", "hero_amethyst.jpg"),
}
empty_path = os.path.join(base_out, "backgrounds", "bg_empty_neutral.jpg")

b1 = "https://briaai-bria-rmbg-1-4.hf.space"

def gradio_upload(path):
    b = uuid.uuid4().hex
    fn = os.path.basename(path)
    with open(path, "rb") as f: data = f.read()
    body = (f"--{b}\r\nContent-Disposition: form-data; name=\"files\"; filename=\"{fn}\"\r\nContent-Type: image/jpeg\r\n\r\n").encode() + data + f"\r\n--{b}--\r\n".encode()
    req = urllib.request.Request(f"{b1}/gradio_api/upload", data=body, method="POST")
    req.add_header("Content-Type", f"multipart/form-data; boundary={b}")
    with urllib.request.urlopen(req, timeout=30) as r:
        res = json.loads(r.read().decode())
    return {"path": res[0], "meta": {"_type": "gradio.FileData"}}

def find_file_item(obj):
    if isinstance(obj, dict) and (obj.get("url") or obj.get("path")):
        return obj
    if isinstance(obj, list):
        for x in obj:
            found = find_file_item(x)
            if found: return found
    return None

def cut_car(src, dst, tag):
    fobj = gradio_upload(src)
    req = urllib.request.Request(f"{b1}/gradio_api/call/run", data=json.dumps({"data": [fobj]}).encode(), headers={"Content-Type": "application/json"}, method="POST")
    eid = json.loads(urllib.request.urlopen(req, timeout=20).read().decode())["event_id"]
    ev = dline = None
    with urllib.request.urlopen(f"{b1}/gradio_api/call/{ep}" if False else f"{b1}/gradio_api/call/run/{eid}", timeout=90) as r:
        for raw in r:
            s = raw.decode("utf-8", errors="ignore").strip()
            if s.startswith("event:"): ev = s[6:].strip()
            elif s.startswith("data:"):
                dline = s[5:].strip()
                if ev in ("complete", "error"): break
    arr = json.loads(dline)
    item = find_file_item(arr)
    u = item.get("url") or f"{b1}/gradio_api/file={item['path']}"
    tmp = dst + ".tmp"
    urllib.request.urlretrieve(u, tmp)
    im = Image.open(tmp).convert("RGBA")
    # Clean residual alpha specks in ceiling region (y < 235) cleanly so car layer is 100% pure car only
    rgba = np.array(im)
    rgba[:235, :, 3] = 0
    # Slight trim of bottom faint alpha haze (<12)
    mask_low = rgba[:, :, 3] < 12
    rgba[mask_low, 3] = 0
    Image.fromarray(rgba, "RGBA").save(dst, "PNG")
    os.remove(tmp)
    print(f"[car_{tag}] SAVED RGBA {im.size} -> {dst}")

# Ensure car_emerald also zeroed in ceiling y<235
em_rgba = np.array(Image.open(os.path.join(base_out, "cars", "car_emerald.png")).convert("RGBA"))
em_rgba[:235, :, 3] = 0
em_rgba[em_rgba[:, :, 3] < 12, 3] = 0
Image.fromarray(em_rgba, "RGBA").save(os.path.join(base_out, "cars", "car_emerald.png"), "PNG")
print("[car_emerald] cleaned ceiling/alpha")

for k in ("sapphire", "crimson", "gold", "amethyst"):
    cut_car(heroes[k], os.path.join(base_out, "cars", f"car_{k}.png"), k)

# Now isolate Overhead Studio Light Bars (RGBA transparent PNG) + Color-Matched Empty Backgrounds!
empty_img = Image.open(empty_path).convert("RGB")
empty_arr = np.array(empty_img, dtype=np.float32)
H, W, _ = empty_arr.shape

# Neutralize empty showroom floor green-cast subtly to pure clean obsidian slate base
gray_lum = (0.299 * empty_arr[:, :, 0] + 0.587 * empty_arr[:, :, 1] + 0.114 * empty_arr[:, :, 2])[:, :, None]
neutral_bg = np.clip(empty_arr * 0.25 + gray_lum * 0.75, 0, 255)

# Precompute smooth floor spotlight mask + column ambient light mask
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
# Floor bounce concentrated around showroom center-floor (x=0.5, y=0.72) and subtle wall bounce (y=0.38)
fx = (xx - W * 0.49) / (W * 0.40)
fy = (yy - H * 0.73) / (H * 0.28)
floor_mask = np.exp(-(fx * fx * 0.9 + fy * fy * 1.4)) * (yy > H * 0.54)
floor_mask = np.clip(floor_mask, 0.0, 1.0)
wall_fx = (xx - W * 0.49) / (W * 0.46)
wall_fy = (yy - H * 0.36) / (H * 0.32)
wall_mask = np.exp(-(wall_fx * wall_fx + wall_fy * wall_fy)) * 0.32
amb_mask = np.clip(floor_mask * 0.85 + wall_mask, 0.0, 1.0)[:, :, None]

theme_rgb = {
    "emerald":  np.array([22, 165, 92], dtype=np.float32),
    "sapphire": np.array([28, 118, 235], dtype=np.float32),
    "crimson":  np.array([205, 36, 52], dtype=np.float32),
    "gold":     np.array([224, 164, 62], dtype=np.float32),
    "amethyst": np.array([156, 62, 218], dtype=np.float32),
}

# Soft box spatial mask for ceiling suspended lamp area (generous margins around x=160..1180, y=0..225)
lx_in = np.clip((xx - 130.0) / 50.0, 0.0, 1.0) * np.clip((1210.0 - xx) / 50.0, 0.0, 1.0)
ly_in = np.clip((235.0 - yy) / 45.0, 0.0, 1.0)
ceil_region = (lx_in * ly_in)

for k, h_path in heroes.items():
    hero_arr = np.array(Image.open(h_path).convert("RGB"), dtype=np.float32)

    # 1. Color-matched empty luxury showroom background (no car, no overhead fixture)
    tcol = theme_rgb[k][None, None, :]
    # Blend natural brushed concrete reflections cleanly with theme ambient light on floor & walls
    lum_ratio = np.clip(gray_lum / 90.0, 0.18, 1.35)
    bg_themed = neutral_bg * 0.90 + tcol * amb_mask * lum_ratio * 0.58
    bg_themed = np.clip(bg_themed, 0, 255).astype(np.uint8)
    bg_dst = os.path.join(base_out, "backgrounds", f"bg_{k}.jpg")
    Image.fromarray(bg_themed, "RGB").save(bg_dst, "JPEG", quality=95)
    print(f"[bg_{k}] SAVED {bg_dst}")

    # 2. Isolated Overhead Studio Light Fixture PNG (RGBA transparent!)
    # Positive illumination delta vs empty neutral obsidian ceiling
    delta = np.maximum(hero_arr - neutral_bg, 0.0)
    delta_mag = np.max(delta, axis=2) * ceil_region
    # Also detect sharp structural dark frame of light fixture right near bright LED edges
    bright = (np.max(hero_arr, axis=2) * ceil_region)
    # Soft feathered mask capturing LED bar, thin metallic bezel, & radial ceiling glow
    alpha_raw = np.clip((delta_mag - 8.0) / 48.0, 0.0, 1.0)
    # Smooth glow falloff & keep thin suspension wires subtle near top edge
    alpha_img = Image.fromarray((alpha_raw * 255.0).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=1.2))
    alpha_f = np.array(alpha_img, dtype=np.float32) / 255.0
    alpha_f = np.clip(np.maximum(alpha_raw, alpha_f * 0.85), 0.0, 1.0)
    # Suppress tiny noise speckles < 0.04
    alpha_f[alpha_f < 0.04] = 0.0

    # Color of lamp pixels: preserve crisp luminous LED white-core + theme color glow
    lamp_rgba = np.zeros((H, W, 4), dtype=np.uint8)
    # Mix hero lamp RGB cleanly un-darkened where alpha is translucent glow
    lamp_rgb = np.clip(hero_arr * 0.45 + delta * 1.15, 0, 255)
    # Where LED is brightest, keep true hero_arr white/neon luminance
    hi = np.clip((delta_mag - 40.0) / 140.0, 0.0, 1.0)[:, :, None]
    lamp_rgb = np.clip(lamp_rgb * (1.0 - hi) + hero_arr * hi, 0, 255)
    lamp_rgba[:, :, :3] = lamp_rgb.astype(np.uint8)
    lamp_rgba[:, :, 3] = (alpha_f * 255.0).astype(np.uint8)
    lamp_dst = os.path.join(base_out, "lights", f"light_{k}.png")
    Image.fromarray(lamp_rgba, "RGBA").save(lamp_dst, "PNG")
    print(f"[light_{k}] SAVED RGBA {lamp_dst}")

# Build visual QA grids for all 3 layer groups!
def make_grid(paths, out_path, checker=False):
    tw, th = 640, 360
    cols = 2
    rows = (len(paths) + 1) // 2
    canvas = Image.new("RGB", (tw * cols, th * rows), (18, 22, 28))
    if checker:
        cpx = canvas.load()
        for y in range(canvas.height):
            for x in range(canvas.width):
                cpx[x, y] = (235, 240, 246) if ((x // 20 + y // 20) % 2 == 0) else (195, 205, 218)
    for i, p in enumerate(paths):
        im = Image.open(p).convert("RGBA").resize((tw, th), Image.Resampling.LANCZOS)
        r, c = i // cols, i % cols
        tile = canvas.crop((c*tw, r*th, (c+1)*tw, (r+1)*th)).convert("RGBA")
        tile.alpha_composite(im)
        canvas.paste(tile.convert("RGB"), (c*tw, r*th))
    canvas.save(out_path, "JPEG", quality=92)

keys = ("emerald", "sapphire", "crimson", "gold", "amethyst")
make_grid([os.path.join(base_out, "cars", f"car_{k}.png") for k in keys], os.path.join(base_out, "qa", "qa_cars_checker.jpg"), checker=True)
make_grid([os.path.join(base_out, "lights", f"light_{k}.png") for k in keys], os.path.join(base_out, "qa", "qa_lights_on_dark.jpg"), checker=False)
make_grid([os.path.join(base_out, "backgrounds", f"bg_{k}.jpg") for k in keys], os.path.join(base_out, "qa", "qa_bgs.jpg"), checker=False)
print("ALL_LAYERS_AND_QA_READY")
