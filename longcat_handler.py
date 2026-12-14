"""LongCat-Video-Avatar 1.5 (Zwei Sprecher, 'para'). Eigener Zweig, der InfiniteTalk nicht beruehrt.
Eingabe: model="longcat15", image_*/wav_*/wav_*_2 wie bei InfiniteTalk, width, height (Standard 480x848), prompt.
Feste Laenge: 253 Bilder (3 Segmente, ca. 10,1 s). Laengere Tonspuren werden abgelehnt (Kostenschutz)."""
import os, json, uuid, time, base64, shutil, subprocess, logging, urllib.request
import websocket

log = logging.getLogger("longcat")
SERVER = "127.0.0.1"
MAX_FRAMES = 253
DIAG = {}

def _ensure_models():
    t = time.time()
    r = subprocess.run(["bash", "/download_longcat.sh"], capture_output=True, text=True)
    DIAG["download_s"] = round(time.time() - t, 1)
    DIAG["download_log"] = (r.stdout + r.stderr)[-800:]
    if r.returncode != 0:
        raise RuntimeError("LongCat-Modelle konnten nicht geladen werden: " + DIAG["download_log"])

def _wait_comfy():
    for i in range(180):
        try:
            urllib.request.urlopen(f"http://{SERVER}:8188/", timeout=5); return
        except Exception:
            time.sleep(1)
    raise RuntimeError("ComfyUI nicht erreichbar")

def run(job_input, process_input, task_id, audio_duration):
    DIAG.clear()
    # Eingaben sammeln
    def get(prefix, name, tag):
        for kind in ("path", "url", "base64"):
            key = f"{prefix}_{kind}"
            if key in job_input:
                return process_input(job_input[key], task_id, name, kind)
        return None
    img = get("image", "input_image.jpg", "i")
    w1 = get("wav", "input_audio.wav", "a")
    w2 = None
    for kind in ("path", "url", "base64"):
        key = f"wav_{kind}_2"
        if key in job_input:
            w2 = process_input(job_input[key], task_id, "input_audio_2.wav", kind); break
    if not (img and w1 and w2):
        return {"error": "LongCat braucht image_*, wav_* und wav_*_2", "diagnose": DIAG}
    d = max(audio_duration(w1) or 0, audio_duration(w2) or 0)
    DIAG["audio_s"] = round(d, 2)
    if d * 25 > MAX_FRAMES + 2:
        return {"error": f"Tonspur {d:.1f}s zu lang (max {MAX_FRAMES/25:.1f}s, 3 Segmente)", "diagnose": DIAG}

    _ensure_models()

    cin = "/ComfyUI/input"; os.makedirs(cin, exist_ok=True)
    def put(path, tag):
        n = f"{task_id}_{tag}{os.path.splitext(path)[1]}"; shutil.copyfile(path, os.path.join(cin, n)); return n
    wf = json.load(open("/LongCat15_zweier_api.json"))
    wf["284"]["inputs"]["image"] = put(img, "img")
    wf["125"]["inputs"]["audio"] = put(w1, "a1")
    wf["126"]["inputs"]["audio"] = put(w2, "a2")
    wf["245"]["inputs"]["value"] = int(job_input.get("width", 480))
    wf["246"]["inputs"]["value"] = int(job_input.get("height", 848))
    if job_input.get("prompt"):
        wf["241"]["inputs"]["positive_prompt"] = job_input["prompt"]
    if job_input.get("negative_prompt") is not None:
        wf["241"]["inputs"]["negative_prompt"] = job_input["negative_prompt"]
    for k in ("audio_cfg_scale", "audio_scale"):
        if k in job_input: wf["194"]["inputs"][k] = float(job_input[k])
    if "steps" in job_input: wf["325"]["inputs"]["steps"] = int(job_input["steps"])
    if "blocks_to_swap" in job_input: wf["134"]["inputs"]["blocks_to_swap"] = int(job_input["blocks_to_swap"])

    _wait_comfy()
    cid = str(uuid.uuid4())
    ws = websocket.WebSocket(); ws.connect(f"ws://{SERVER}:8188/ws?clientId={cid}")
    req = urllib.request.Request(f"http://{SERVER}:8188/prompt", data=json.dumps({"prompt": wf, "client_id": cid}).encode())
    req.add_header("Content-Type", "application/json")
    try:
        pid = json.loads(urllib.request.urlopen(req).read())["prompt_id"]
    except urllib.error.HTTPError as e:
        return {"error": "ComfyUI lehnt Workflow ab", "diagnose": {"http": e.code, "body": e.read().decode()[:2500], **DIAG}}
    t = time.time(); events = []
    while True:
        m = ws.recv()
        if isinstance(m, str):
            m = json.loads(m)
            if m["type"] in ("execution_error", "execution_interrupted"):
                events.append({"type": m["type"], "data": str(m.get("data"))[:2000]})
            if m["type"] == "executing" and m["data"]["node"] is None and m["data"].get("prompt_id") == pid:
                break
            if m["type"] == "execution_error":
                break
    ws.close()
    DIAG["gen_s"] = round(time.time() - t, 1); DIAG["events"] = events
    h = json.loads(urllib.request.urlopen(f"http://{SERVER}:8188/history/{pid}").read())[pid]
    DIAG["status"] = str(h.get("status"))[:1500]
    out = None
    for nid, o in h.get("outputs", {}).items():
        for v in o.get("gifs", []):
            if os.path.exists(v["fullpath"]): out = v["fullpath"]
    if not out:
        return {"error": "Video nicht gefunden", "diagnose": DIAG}
    with open(out, "rb") as f:
        return {"video": base64.b64encode(f.read()).decode(), "diagnose": DIAG}
