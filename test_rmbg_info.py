import json, urllib.request
for h in [
    "https://lixiang12-rmbg2-0-gradio.hf.space",
    "https://briaai-bria-rmbg-1-4.hf.space",
    "https://randomtable-birefnet-backgroun-removal.hf.space",
    "https://tassawar-back-ground-removal.hf.space",
]:
    try:
        info = json.loads(urllib.request.urlopen(h + "/gradio_api/info", timeout=10).read().decode())
        eps = info.get("named_endpoints", {})
        print("OK", h, list(eps.keys()))
        for k, v in list(eps.items())[:2]:
            print("  ", k, [(p.get("parameter_name"), p.get("label")) for p in v.get("parameters", [])])
    except Exception as e:
        print("ERR", h, e)
