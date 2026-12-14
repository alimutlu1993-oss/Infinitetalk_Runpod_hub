"""LongCat-Video-Avatar 1.5 (Zwei Sprecher, 'para'). Eigener Zweig, der InfiniteTalk nicht beruehrt.
Eingabe: model="longcat15", image_*/wav_*/wav_*_2 wie bei InfiniteTalk, width, height (Standard 480x848), prompt.
Feste Laenge: 253 Bilder (3 Segmente, ca. 10,1 s). Laengere Tonspuren werden abgelehnt (Kostenschutz)."""
import os, json, uuid, time, base64, shutil, subprocess, logging, urllib.request
import websocket

log = logging.getLogger("longcat")
SERVER = "127.0.0.1"
MAX_FRAMES = 253
MAX_GEN_S = 1200      # harte Obergrenze fuer die ComfyUI-Laufzeit (Sekunden); Job wird danach abgebrochen
DIAG = {}
import threading

class Monitor(threading.Thread):
    """Protokolliert RAM (Container) und VRAM waehrend des ganzen Auftrags (alle 5 s)."""
    def __init__(self):
        super().__init__(daemon=True); self.stop = False; self.rows = []; self.t0 = time.time()
        self.peak_ram = 0; self.peak_vram = 0
    def sample(self):
        ram = vram = None
        try:
            m = dict(l.split(":")[0:2] for l in open("/proc/meminfo").read().splitlines())
            tot = int(m["MemTotal"].split()[0]); av = int(m["MemAvailable"].split()[0])
            ram = round((tot - av) / 1048576, 1); self.ram_total = round(tot / 1048576, 1)
        except Exception: pass
        try:
            o = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
                               capture_output=True, text=True, timeout=5).stdout.split(",")
            vram = round(int(o[0]) / 1024, 1); self.vram_total = round(int(o[1]) / 1024, 1)
        except Exception: pass
        if ram: self.peak_ram = max(self.peak_ram, ram)
        if vram: self.peak_vram = max(self.peak_vram, vram)
        self.rows.append([round(time.time() - self.t0), ram, vram])
    def run(self):
        while not self.stop:
            self.sample(); time.sleep(5)
    def summary(self):
        return {"ram_peak_gb": self.peak_ram, "ram_total_gb": getattr(self, "ram_total", None),
                "vram_peak_gb": self.peak_vram, "vram_total_gb": getattr(self, "vram_total", None),
                "verlauf_s_ramGB_vramGB": self.rows[::2][:200]}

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
    T0 = time.time()
    mon = Monitor(); mon.start()
    try:
        return _run(job_input, process_input, task_id, audio_duration, T0, mon)
    finally:
        mon.stop = True
        DIAG["ressourcen"] = mon.summary(); DIAG["gesamt_s"] = round(time.time() - T0, 1)

def _run(job_input, process_input, task_id, audio_duration, T0, mon):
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
    DIAG["vorbereitung_s"] = round(t - T0, 1)   # inkl. Modell-Download
    max_gen = min(int(job_input.get("max_gen_s", MAX_GEN_S)), 1500)
    nodes = []; steps = {}; cur = None
    ws.settimeout(10)
    while True:
        if time.time() - t > max_gen:
            try: urllib.request.urlopen(urllib.request.Request(f"http://{SERVER}:8188/interrupt", data=b"")).read()
            except Exception: pass
            ws.close(); DIAG["nodes"] = nodes; DIAG["schritte_max_je_knoten"] = steps
            return {"error": f"Abbruch: ComfyUI-Laufzeit ueber {max_gen} s (Kostenschutz)", "diagnose": DIAG}
        try:
            m = ws.recv()
        except websocket.WebSocketTimeoutException:
            continue
        if isinstance(m, str):
            m = json.loads(m)
            ty = m["type"]
            if ty in ("execution_error", "execution_interrupted"):
                events.append({"type": ty, "data": str(m.get("data"))[:2000]})
            if ty == "executing":
                n = m["data"].get("node"); nodes.append([n, round(time.time() - t, 1)]); cur = n
                if n is None and m["data"].get("prompt_id") == pid: break
            if ty == "progress":
                DIAG.setdefault("erster_schritt_s", round(time.time() - t, 1))   # = Modell laden + Textcodierung + Audio
                d = m["data"]; k = str(d.get("node") or cur)
                steps[k] = max(steps.get(k, 0), d.get("max", 0))   # Schrittzahl laut ComfyUI (max) und erreicht (value)
                steps[k + "_erreicht"] = max(steps.get(k + "_erreicht", 0), d.get("value", 0))
            if ty == "execution_error": break
    DIAG["nodes"] = nodes[:300]; DIAG["schritte_max_je_knoten"] = steps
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
