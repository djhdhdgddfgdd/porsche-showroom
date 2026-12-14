import os, json, uuid, urllib.request, shutil
from PIL import Image

out_dir = r"C:\Users\a\.gemini\antigravity\scratch\porsche-showroom\assets\test_cut"
os.makedirs(out_dir, exist_ok=True)
src = r"C:\Users\a\.gemini\antigravity\brain\76569359-d981-4655-810b-dad7d19f1ce8\porsche_911_gt3rs_emerald_showroom_1797076517950.jpg"

def gradio_upload(base, path):
    b = uuid.uuid4().hex
    fn = os.path.basename(path)
    with open(path, "rb") as f: data = f.read()
    body = (f"--{b}\r\nContent-Disposition: form-data; name=\"files\"; filename=\"{fn}\"\r\nContent-Type: image/jpeg\r\n\r\n").encode() + data + f"\r\n--{b}--\r\n".encode()
    req = urllib.request.Request(f"{base}/gradio_api/upload", data=body, method="POST")
    req.add_header("Content-Type", f"multipart/form-data; boundary={b}")
    with urllib.request.urlopen(req, timeout=30) as r:
        res = json.loads(r.read().decode())
    return {"path": res[0], "meta": {"_type": "gradio.FileData"}}

def gradio_call(base, ep, payload, dst, tag):
    try:
        req = urllib.request.Request(f"{base}/gradio_api/call/{ep}", data=json.dumps({"data": payload}).encode(), headers={"Content-Type": "application/json"}, method="POST")
        eid = json.loads(urllib.request.urlopen(req, timeout=20).read().decode())["event_id"]
        ev = dline = None
        with urllib.request.urlopen(f"{base}/gradio_api/call/{ep}/{eid}", timeout=90) as r:
            for raw in r:
                s = raw.decode("utf-8", errors="ignore").strip()
                if s.startswith("event:"): ev = s[6:].strip()
                elif s.startswith("data:"):
                    dline = s[5:].strip()
                    if ev in ("complete", "error"): break
        print(f"[{tag}] ev={ev} data={str(dline)[:220]}")
        if ev == "complete" and dline:
            arr = json.loads(dline)
            for item in arr:
                if isinstance(item, dict) and (item.get("url") or item.get("path")):
                    u = item.get("url") or f"{base}/gradio_api/file={item['path']}"
                    urllib.request.urlretrieve(u, dst)
                    im = Image.open(dst)
                    print(f"[{tag}] SAVED mode={im.mode} size={im.size} -> {dst}")
                    return True
    except Exception as e:
        print(f"[{tag}] ERR:", e)
    return False

b1 = "https://briaai-bria-rmbg-1-4.hf.space"
try:
    f1 = gradio_upload(b1, src)
    gradio_call(b1, "run", [f1], os.path.join(out_dir, "cut_rmbg14.png"), "rmbg14")
except Exception as e:
    print("rmbg14 upload err:", e)

b2 = "https://lixiang12-rmbg2-0-gradio.hf.space"
try:
    f2 = gradio_upload(b2, src)
    gradio_call(b2, "predict", [f2, ""], os.path.join(out_dir, "cut_rmbg20.png"), "rmbg20")
except Exception as e:
    print("rmbg20 upload err:", e)
