import json, urllib.request, urllib.parse
for q in ["background removal", "birefnet", "rmbg"]:
    url = "https://huggingface.co/api/spaces?" + urllib.parse.urlencode({"search": q, "sort": "likes", "direction": "-1", "limit": 8})
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=10) as r:
        for sp in json.loads(r.read().decode()):
            sid = sp["id"]
            try:
                with urllib.request.urlopen(urllib.request.Request(f"https://huggingface.co/api/spaces/{sid}", headers={"User-Agent": "Mozilla/5.0"}), timeout=8) as r2:
                    info = json.loads(r2.read().decode())
                rt = info.get("runtime", {})
                hw = (rt.get("hardware") or {}).get("current")
                print(f"{sid:42s} | stage={rt.get('stage')} | hw={hw} | host=https://{info.get('subdomain')}.hf.space")
            except Exception as e:
                print(sid, "err", e)
