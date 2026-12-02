"""Colibri platform (demo). Renters pick a bench, describe a task, and run their model for N trials on a real arm.

NVIDIA Nemotron, served on Nebius Token Factory, does the real work:
  1. parses the renter's plain-language task into a bench spec (slots + success rule),
  2. judges every trial from the station's camera frames (verdict, confidence, where the cube is, why it failed),
  3. decides the reset (scripted return / nothing / remote operator),
  4. writes the failure report across all trials.

  NEBIUS_API_KEY=... STATION_URL=http://<station-laptop>:8200 STATION_TOKEN=... uvicorn app:app --port 8000

No NEBIUS_API_KEY -> judge runs in mock mode (shown in the UI). Station unreachable -> the arm is simulated.
"""
import base64, json, math, os, random, re, threading, time, uuid, urllib.parse, urllib.request
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import sop_review

ROOT = Path(__file__).parent
for _env in (ROOT / ".env", ROOT.parent / ".env", ROOT.parent.parent / ".env"):   # simple .env loader, never logs values
    if _env.exists():
        for _l in _env.read_text().splitlines():
            if "=" in _l and not _l.lstrip().startswith("#"):
                _k, _v = _l.split("=", 1); os.environ.setdefault(_k.strip(), _v.strip().strip('"').strip("'"))
STATION = os.getenv("STATION_URL", "http://localhost:8200").rstrip("/")
STATION_TOKEN = os.getenv("STATION_TOKEN", "dev")
NB_KEY = os.getenv("NEBIUS_API_KEY") or os.getenv("NEBIUS_TOKEN_FACTORY_API", "")
NB_URL = os.getenv("NEBIUS_BASE_URL", "https://api.tokenfactory.nebius.com/v1").rstrip("/")
CFG = {"vl": os.getenv("JUDGE_MODEL") or "nvidia/Nemotron-3.5-Super-VL", "txt": os.getenv("TEXT_MODEL", "")}   # judge pinned to Nemotron 3.5 Super VL
START, TARGET, BESIDE = os.getenv("START_SLOT", "A1"), os.getenv("TARGET_SLOT", "A2"), os.getenv("BESIDE_SLOT", "A3")
FAIL_RATE = float(os.getenv("DEMO_FAIL_RATE", "0.3"))      # how often the staged "renter model" fails
OP_TIMEOUT = float(os.getenv("OPERATOR_TIMEOUT", "25"))     # seconds before an unattended operator reset runs
SLOT_DESC = {START: "start pad (where the cube starts)", TARGET: "inside the bowl", BESIDE: "on the table next to the bowl"}
SLOT_XY = {START: (-15, 6), TARGET: (14, 2), BESIDE: (14, 14)}   # cm on the 60x40 table, x right, y toward the front (3D preview)
SLOT_SHORT = {START: "start pad", TARGET: "bowl", BESIDE: "beside bowl"}

BENCHES = [
    {"id": "OWN-1", "arm": "Niryo Ned2", "gripper": "2-finger", "cams": "top + wrist", "where": "Berlin, our room", "price": 6, "reliability": 98, "next": "now", "live": True},
    {"id": "BER-2", "arm": "Franka (DROID)", "gripper": "2-finger", "cams": "DROID layout", "where": "Recorded: lerobot/droid_100", "price": 14, "reliability": 97, "next": "now", "live": False, "replay": "BER-2"},
    {"id": "TOK-1", "arm": "xArm", "gripper": "2-finger", "cams": "front + hand", "where": "Recorded: lerobot/utokyo_xarm_pick_and_place", "price": 9, "reliability": 96, "next": "now", "live": False, "replay": "TOK-1"},
    {"id": "REM-1", "arm": "Niryo Ned2", "gripper": "2-finger", "cams": "top + wrist", "where": "Recorded: our remote Ned2 setup (real labelled outcomes)", "price": 6, "reliability": 95, "next": "now", "live": False, "replay": "REM-1"},
    {"id": "WAR-1", "arm": "SO-101", "gripper": "2-finger", "cams": "top + side", "where": "Recorded: lerobot/svla_so101_pickplace", "price": 5, "reliability": 94, "next": "now", "live": False, "replay": "WAR-1"},
    {"id": "MUC-3", "arm": "UR5e", "gripper": "Robotiq 2F-85", "cams": "2 side + wrist", "where": "Host lab, Munich", "price": 11, "reliability": 96, "next": "tomorrow 09:00", "live": False},
]
TASKS = [
    {"id": "cube-bowl", "name": "Cube into bowl", "text": "Pick up the cube and put it in the bowl"},
    {"id": "cube-back", "name": "Cube out of bowl", "text": "Take the cube out of the bowl and put it back on the start pad"},
]

app = FastAPI(title="colibri-platform")
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
RUNS, FRAMES, OP_EVENTS = {}, {}, {}


# ---------- station (the arm) ----------
def station(method, path, timeout=60):
    req = urllib.request.Request(STATION + path, method=method, headers={"Authorization": f"Bearer {STATION_TOKEN}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def station_health():
    try: return json.loads(station("GET", "/health", timeout=3))
    except Exception: return None


def snap(cam):
    try: return station("GET", f"/camera/{cam}.jpg", timeout=5) or None
    except Exception: return None


def pick_place(live, src, dst):
    if not live: time.sleep(2.5); return
    station("POST", "/pick_place?" + urllib.parse.urlencode({"src": src, "dst": dst}), timeout=180)


# ---------- Nemotron on Nebius Token Factory ----------
def nemotron_on(): return bool(NB_KEY)


def nb(messages, model, max_tokens=600):
    body = json.dumps({"model": model, "messages": messages, "temperature": 0.1, "max_tokens": max_tokens}).encode()
    req = urllib.request.Request(NB_URL + "/chat/completions", data=body,
                                 headers={"Authorization": f"Bearer {NB_KEY}", "Content-Type": "application/json"})
    t = time.time()
    with urllib.request.urlopen(req, timeout=120) as r: d = json.loads(r.read())
    return d["choices"][0]["message"].get("content") or "", round(time.time() - t, 2), d.get("usage") or {}


def parse_json(txt):
    txt = re.sub(r"<think>.*?</think>", "", txt, flags=re.S)
    m = re.search(r"\{.*\}", txt, re.S)
    if not m: raise ValueError("no JSON in model output")
    s = m.group(0)
    try: return json.loads(s)
    except json.JSONDecodeError:                      # tolerate Python-style literals and trailing commas
        s = re.sub(r",\s*([}\]])", r"\1", s.replace("True", "true").replace("False", "false").replace("None", "null"))
        s = re.sub(r'(":\s*)(?!true\b|false\b|null\b)(?=[A-Za-z])', r'\1"', s)   # value missing its opening quote
        return json.loads(s)


def discover():
    """Pick Nemotron model ids from the Token Factory catalog unless set by env."""
    if not NB_KEY or (CFG["vl"] and CFG["txt"]): return
    try:
        req = urllib.request.Request(NB_URL + "/models", headers={"Authorization": f"Bearer {NB_KEY}"})
        ids = [m["id"] for m in json.loads(urllib.request.urlopen(req, timeout=15).read())["data"]]
    except Exception as e:
        print("[nemotron] model discovery failed:", e); return
    nem = [i for i in ids if "nemotron" in i.lower()]
    vl = [i for i in nem if "vl" in i.lower()]
    CFG["vl"] = CFG["vl"] or (vl[0] if vl else "")
    CFG["txt"] = CFG["txt"] or next((i for i in nem if "super" in i.lower() and "vl" not in i.lower()), next((i for i in nem if "vl" not in i.lower()), ""))
    print("[nemotron] judge:", CFG["vl"] or "-", "| text:", CFG["txt"] or "-")


@app.on_event("startup")
def _startup(): threading.Thread(target=discover, daemon=True).start()


# ---------- task parsing ----------
class TaskIn(BaseModel):
    text: str


def default_spec(text):
    back = "out" in text.lower() or "back" in text.lower()
    return {"name": "Cube out of bowl" if back else "Cube into bowl", "object": "cube",
            "start_slot": TARGET if back else START, "target_slot": START if back else TARGET,
            "success_rule": "The cube rests on the start pad." if back else "The cube rests fully inside the bowl; no part of it touches the table.",
            "time_limit_s": 30, "variation": "start position varied slightly each trial"}


@app.post("/api/task/parse")
def parse_task(t: TaskIn):
    spec = default_spec(t.text); spec["by"] = "template"
    if nemotron_on() and CFG["txt"]:
        prompt = (f"A renter describes a robot test task: \"{t.text}\".\nThe bench has one cube and one bowl. Named positions: "
                  + json.dumps(SLOT_DESC) + ".\nReturn ONLY JSON with keys: name (3-5 words), object, start_slot, target_slot "
                  "(both must be one of the named positions), success_rule (one sentence a camera judge can check), "
                  "time_limit_s (10-60), variation (one short phrase), cube_color (CSS color name or hex), "
                  "randomize (true if the start position should vary between trials; default true), random_radius_cm (0-6). "
                  "If the task cannot be done with these objects, "
                  "set name to \"unsupported\" and explain in success_rule.")
        try:
            out, lat, _ = nb([{"role": "system", "content": "You convert robot test requests into strict bench specs. Output JSON only."},
                              {"role": "user", "content": prompt}], CFG["txt"], 1500)
            s = parse_json(out)
            if s.get("start_slot") in SLOT_DESC and s.get("target_slot") in SLOT_DESC:
                spec = {**spec, **s, "by": "nemotron", "model": CFG["txt"], "latency": lat}
        except Exception as e:
            spec["by"] = f"template (nemotron error: {str(e)[:120]})"
    spec["slots"] = SLOT_DESC
    spec["layout"] = make_layout(spec)
    return spec


def make_layout(spec):
    """Scene for the 3D preview: Nemotron's spec placed on the bench's taught positions."""
    sx, sy = SLOT_XY.get(spec.get("start_slot"), SLOT_XY[START])
    bx, by = SLOT_XY[TARGET]
    try: radius = max(0.0, min(6.0, float(spec.get("random_radius_cm", 4))))
    except (TypeError, ValueError): radius = 4.0
    color = str(spec.get("cube_color") or "#e5484d")[:20]
    return {"table": {"w": 60, "d": 40},
            "slots": {k: {"x": x, "y": y, "label": SLOT_SHORT[k]} for k, (x, y) in SLOT_XY.items()},
            "objects": [{"id": "bowl", "type": "bowl", "x": bx, "y": by, "slot": TARGET},
                        {"id": "cube", "type": "cube", "color": color, "x": sx, "y": sy, "slot": spec.get("start_slot", START)}],
            "random": {"on": spec.get("randomize", True) is not False, "radius": radius or 4.0, "seed": 7, "trials": 10}}


# ---------- judge ----------
JUDGE_SYS = ("You are the referee of a robot test bench. You see camera frames taken right after a trial ended. "
             "Judge strictly by the success rule and only by what is visible. Output JSON only.")


def judge(spec, frames, truth=None):
    imgs = [(c, b) for c, b in frames.items() if b]
    err = None
    if nemotron_on() and CFG["vl"] and imgs:
        text = (f"Task: {spec.get('name')}. Success rule: {spec.get('success_rule')}\n"
                f"Possible cube locations: start = {SLOT_DESC[START]}; target = {SLOT_DESC[TARGET]}; beside = {SLOT_DESC[BESIDE]}; unknown.\n"
                f"Frames: {', '.join(c for c, _ in imgs)} camera.\n"
                "First describe where the cube is, then decide. Return JSON with keys in this order: "
                "{\"observation\": \"what you see: where the cube is relative to the bowl and the start pad\", "
                "\"cube_location\": \"start|target|beside|unknown\", "
                "\"reason\": \"one sentence a researcher can act on: what went wrong (or right) and where the cube ended up\", "
                "\"confidence\": number between 0 and 1, \"success\": true or false}")
        content = [{"type": "text", "text": text}] + [
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(b).decode()}} for _, b in imgs]
        expected = {START: "start", TARGET: "target", BESIDE: "beside"}.get(spec.get("target_slot"), "target")
        for attempt in range(2):                       # one retry if the output is not valid JSON
            try:
                out, lat, usage = nb([{"role": "system", "content": JUDGE_SYS}, {"role": "user", "content": content}], CFG["vl"], 3000)
                v = parse_json(out)
                loc = v.get("cube_location") if v.get("cube_location") in ("start", "target", "beside", "unknown") else "unknown"
                v = {"success": bool(v.get("success")), "confidence": float(v.get("confidence", 0.5) or 0.5), "cube_location": loc,
                     "reason": str(v.get("reason", ""))[:240], "observation": str(v.get("observation", ""))[:300],
                     "by": "nemotron", "model": CFG["vl"], "latency": lat, "tokens": usage.get("total_tokens")}
                # grounding check: the verdict must agree with where the model says the cube is
                consistent = loc != "unknown" and v["success"] == (loc == expected)
                if not consistent:
                    v["success"] = loc == expected
                    v["confidence"] = min(v["confidence"], 0.5)
                    v["by"] += " · self-check corrected verdict"
                v["needs_review"] = v["confidence"] < 0.6
                return v
            except Exception as e:
                err = str(e)[:160]
    v = mock_verdict(truth)
    v["by"] = "mock" + (f" (nemotron error: {err})" if err else "")
    return v


def mock_verdict(truth):
    if truth is None:
        return {"success": False, "confidence": 0.0, "cube_location": "unknown", "reason": "No verdict available; needs human review.", "needs_review": True}
    kind = truth[0]
    if kind == "place":
        return {"success": True, "confidence": 0.93, "cube_location": "target", "reason": "Cube rests fully inside the bowl.", "needs_review": False}
    if kind == "drop":
        return {"success": False, "confidence": 0.88, "cube_location": "beside",
                "reason": "Cube was released over the bowl rim and landed on the table, left of the bowl.", "needs_review": False}
    return {"success": False, "confidence": 0.9, "cube_location": "start",
            "reason": "Gripper closed on air above the cube; the cube never left the start pad.", "needs_review": False}


# ---------- run executor ----------
class RunIn(BaseModel):
    bench: str
    model: str
    trials: int = 10
    spec: dict


def wilson(k, n, z=1.96):
    if n == 0: return 0.0, 0.0
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return round(max(0, c - h), 3), round(min(1, c + h), 3)


def set_stage(run, tr, s):
    run["stage"] = s; tr["status"] = s


def replay_manifest(bench_id):
    b = next((x for x in BENCHES if x["id"] == bench_id), None)
    m = ROOT / "static" / "replays" / (b or {}).get("replay", "-") / "manifest.json"
    return json.loads(m.read_text()) if b and b.get("replay") and m.exists() else None


def judge_task(task, frames):
    """Generic judge for recorded episodes: did the robot complete this instruction? (Nemotron VL)"""
    imgs = [b for b in frames if b]
    if not (nemotron_on() and CFG["vl"] and imgs):
        return {"success": True, "confidence": 0.0, "reason": "No judge available.", "by": "mock", "needs_review": True}
    text = (f"Instruction given to the robot: \"{task}\". The first images are frames from the trial in time order; the LAST image is the final state.\n"
            "Judge only from what is visible in the final state. Return JSON with keys in this order: "
            "{\"observation\": \"what the final scene shows about the instruction\", \"reason\": \"one sentence a researcher can act on\", "
            "\"confidence\": number 0-1, \"success\": true or false}")
    content = [{"type": "text", "text": text}] + [{"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(b).decode()}} for b in imgs]
    err = None
    for _ in range(2):
        try:
            out, lat, usage = nb([{"role": "system", "content": JUDGE_SYS}, {"role": "user", "content": content}], CFG["vl"], 3000)
            v = parse_json(out)
            v = {"success": bool(v.get("success")), "confidence": float(v.get("confidence", .5) or .5), "reason": str(v.get("reason", ""))[:240],
                 "observation": str(v.get("observation", ""))[:300], "cube_location": "n/a", "by": "nemotron", "model": CFG["vl"], "latency": lat,
                 "tokens": usage.get("total_tokens")}
            v["needs_review"] = v["confidence"] < .6
            return v
        except Exception as e:
            err = str(e)[:140]
    return {"success": False, "confidence": 0.0, "reason": "Judge error; needs human review.", "by": f"error: {err}", "needs_review": True}


def execute_replay(run, man):
    run["station"] = "recorded"
    eps = man["episodes"]; base = ROOT / "static" / "replays" / man["bench"]
    for i in range(1, run["n"] + 1):
        if run.get("stopped"): break
        ep = eps[(i - 1) % len(eps)]; d = base / ep["dir"]; url = f"/static/replays/{man['bench']}/{ep['dir']}"
        tr = {"i": i, "status": "setup", "verdict": None, "reset": None, "t0": time.time(),
              "replay": {"clip": url + "/clip.mp4", "final": url + "/final.jpg", "task": ep["task"], "episode": ep["episode"], "dataset": man["dataset"], "staged_failure": bool(ep.get("staged_failure")), "ground_truth": ep.get("ground_truth"), "note": ep.get("note", "")}}
        run["trials"].append(tr); run["current"] = i
        set_stage(run, tr, "setup"); time.sleep(0.6)
        set_stage(run, tr, "run"); time.sleep(min(ep["seconds"], 12))
        set_stage(run, tr, "judge")
        seq = [(d / f"f{j}.jpg").read_bytes() for j in range(8) if (d / f"f{j}.jpg").exists()]
        final = (d / "final.jpg").read_bytes() if (d / "final.jpg").exists() else None
        FRAMES[(run["id"], i)] = {"top": final}; tr["frames"] = ["top"] if final else []
        tr["verdict"] = judge_task(ep["task"], seq[::2] + [final])
        set_stage(run, tr, "sop")
        tr["sop"] = sop_check_trial({"object": "object", "task": ep["task"]}, seq + ([final] if final else []), None, tr["verdict"])
        set_stage(run, tr, "reset"); tr["reset"] = {"by": "none", "note": "recorded episode, no physical reset"}
        tr["status"] = "done"; tr["secs"] = round(time.time() - tr["t0"], 1)
    run["stage"] = "report"; run["summary"] = summarize(run); run["stage"] = "done"; run["done"] = True


def execute(run):
    man = replay_manifest(run["bench"])
    if man: return execute_replay(run, man)
    spec = run["spec"]; s, t = spec["start_slot"], spec["target_slot"]
    health = station_health(); live = bool(health)
    run["station"] = "live" if live else "simulated"
    slots = (health or {}).get("slots", [s, t, BESIDE])
    rng = random.Random(run["id"])
    for i in range(1, run["n"] + 1):
        if run.get("stopped"): break
        tr = {"i": i, "status": "setup", "verdict": None, "reset": None, "t0": time.time()}
        run["trials"].append(tr); run["current"] = i
        set_stage(run, tr, "setup"); time.sleep(0.8)
        # staged renter model: mostly succeeds, sometimes drops beside the bowl or misses the grasp
        set_stage(run, tr, "run")
        if rng.random() > FAIL_RATE: act = ("place", t)
        elif BESIDE in slots and rng.random() < 0.6: act = ("drop", BESIDE)
        else: act = ("miss", None)
        seq, done_ev = [], threading.Event()      # sample the top camera during the trial for the SOP review
        def sampler():
            while live and not done_ev.is_set() and len(seq) < 40:
                b = snap("top")
                if b: seq.append(b)
                done_ev.wait(0.7)
        threading.Thread(target=sampler, daemon=True).start()
        try:
            if act[0] == "miss":
                if live: station("POST", "/home", timeout=60)
                else: time.sleep(2)
            else: pick_place(live, s, act[1])
        except Exception as e:
            tr["error"] = f"station: {e}"
        done_ev.set()
        set_stage(run, tr, "judge")
        frames = {c: snap(c) for c in ("top", "wrist")} if live else {}
        FRAMES[(run["id"], i)] = frames
        tr["frames"] = [c for c, b in frames.items() if b]
        tr["verdict"] = judge(spec, frames, act)
        if not tr["verdict"]["success"]:
            set_stage(run, tr, "sop")
            tr["sop"] = sop_check_trial(spec, seq + [b for b in [frames.get("top")] if b], act, tr["verdict"])
        set_stage(run, tr, "reset")
        do_reset(run, tr, live, tr["verdict"], s, t)
        tr["status"] = "done"; tr["secs"] = round(time.time() - tr["t0"], 1)
    run["stage"] = "report"
    run["summary"] = summarize(run)
    run["stage"] = "done"; run["done"] = True


def sop_check_trial(spec, seq, act, verdict=None):
    """Failed trial -> SOP review (NVIDIA SOP monitoring blueprint format), frames labelled by Nemotron VL."""
    sop = sop_review.sop_actions(spec, SLOT_DESC)
    pick = [seq[round(j * (len(seq) - 1) / 7)] for j in range(8)] if len(seq) >= 8 else seq
    out = {"by": "mock", "actions": sop["actions"]}
    observed = None
    if nemotron_on() and CFG["vl"] and pick:
        content = [{"type": "text", "text": sop_review.user_prompt(sop, len(pick))}] + [
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(b).decode()}} for b in pick]
        for _ in range(2):                                # one retry: the VL call occasionally returns no JSON
            try:
                txt, lat, _ = nb([{"role": "system", "content": sop_review.SYSTEM}, {"role": "user", "content": content}], CFG["vl"], 4000)
                labels = parse_json(txt).get("labels") or []
                observed = [n for n in (sop_review.number(l) for l in labels) if n] or None
                if observed:
                    out.update(by="nemotron", model=CFG["vl"], latency=lat, frames=len(pick), labels=observed); break
            except Exception as e:
                out["note"] = f"nemotron error: {str(e)[:120]}"
    if observed is None and act is None:                  # recorded episode: never show made-up labels
        out.update(by="unavailable", unavailable=True, steps=[], failed_step=None, missing_detected=[], misordered_detected=[])
        return out
    if observed is None: observed = sop_review.mock_observed(act[0] if act else "")
    out.update(sop_review.check(sop, observed))
    if verdict and verdict.get("success") and out["missing_detected"]:
        # outcome is correct, so missing steps fell between sampled frames rather than failing
        out.update(unobserved=out["missing_detected"], missing_detected=[], failed_step=None, failed_step_label=None, cycle_completed=True)
    if verdict and not verdict.get("success") and out["failed_step"] is None:
        # every step was seen, but the judge says the outcome is wrong: the final placing step failed its outcome check
        last = max(st["n"] for st in out["steps"]) if out["steps"] else 5
        place = 5 if any(st["n"] == 5 for st in out["steps"]) else last
        for st in out["steps"]:
            if st["n"] == place: st["ok"] = False
        lbl = next((a for a in sop["actions"] if a.startswith(f"({place})")), "")
        out.update(failed_step=place, failed_step_label=lbl, missing_detected=[place], cycle_completed=False,
                   outcome_note=f"step observed, but the judge found the outcome wrong: {verdict.get('reason', '')}")
    return out


def do_reset(run, tr, live, v, s, t):
    loc = v.get("cube_location")
    try:
        if loc == "start":
            tr["reset"] = {"by": "none", "note": "cube already on the start pad"}; return
        if loc == "target" and not v.get("needs_review"):
            pick_place(live, t, s); tr["reset"] = {"by": "auto", "note": "scripted return from the bowl"}; return
        ev = threading.Event(); OP_EVENTS[run["id"]] = ev
        run["waiting_operator"] = {"trial": tr["i"], "loc": loc, "reason": v.get("reason"), "since": time.time(), "timeout": OP_TIMEOUT}
        run["stage"] = "operator"; tr["status"] = "operator"
        clicked = ev.wait(timeout=OP_TIMEOUT)
        src = (run["waiting_operator"] or {}).get("src") or (BESIDE if loc in ("beside", "unknown") else t)
        run["waiting_operator"] = None; run["stage"] = "reset"; tr["status"] = "reset"
        pick_place(live, src, s)
        tr["reset"] = {"by": "operator" if clicked else "operator (auto after timeout)", "note": f"returned cube from {SLOT_DESC.get(src, src)}"}
    except Exception as e:
        tr["reset"] = {"by": "failed", "note": str(e)[:160]}


def summarize(run):
    trs = [x for x in run["trials"] if x.get("verdict")]
    n = len(trs); k = sum(1 for x in trs if x["verdict"]["success"])
    lo, hi = wilson(k, n)
    fails = [{"trial": x["i"], "reason": x["verdict"]["reason"], "cube_location": x["verdict"]["cube_location"],
              "sop_failed_step": (x.get("sop") or {}).get("failed_step_label"),
              "sop_missing": (x.get("sop") or {}).get("missing_detected")} for x in trs if not x["verdict"]["success"]]
    out = {"k": k, "n": n, "lo": lo, "hi": hi, "failures": fails}
    if fails and nemotron_on() and CFG["txt"]:
        prompt = (f"Robot test: {run['spec'].get('name')}, model {run['model']}, {k}/{n} trials succeeded.\n"
                  f"Failed trials with the judge's reasons and the SOP step where each failed: {json.dumps(fails)}\n"
                  "Group the failures into failure modes. Return JSON: {\"headline\": one sentence, "
                  "\"failure_modes\": [{\"name\": short, \"trials\": [ints], \"sop_step\": the SOP step label where it fails, \"explanation\": one sentence}], "
                  "\"recommendation\": one concrete next step for the model's developers (e.g. what data to collect)}")
        try:
            txt, lat, _ = nb([{"role": "system", "content": "You are a robotics evaluation analyst. Be specific and brief. JSON only."},
                              {"role": "user", "content": prompt}], CFG["txt"], 2000)
            out.update(parse_json(txt)); out.update(by="nemotron", model=CFG["txt"], latency=lat); return out
        except Exception as e:
            out["note"] = f"nemotron error: {str(e)[:160]}"
    groups = {}
    for f in fails: groups.setdefault(f["cube_location"], []).append(f["trial"])
    names = {"start": ("Missed grasp", "The gripper closed before reaching the cube."),
             "beside": ("Released too early", "The cube was let go over the bowl rim and fell beside it."),
             "unknown": ("Unclear outcome", "The judge could not locate the cube.")}
    out.update(headline=f"{k} of {n} trials succeeded." + (f" {len(fails)} failures in {len(groups)} pattern(s)." if fails else ""),
               failure_modes=[{"name": names.get(l, (l, ""))[0], "trials": tl, "explanation": names.get(l, ("", ""))[1]} for l, tl in groups.items()],
               recommendation="Collect more demonstrations of the final placement over the bowl." if fails else "No failures in this run.",
               by="mock")
    return out


def public(run):
    return {k: v for k, v in run.items() if k != "thread"}


@app.post("/api/runs")
def start_run(r: RunIn):
    if r.spec.get("start_slot") not in SLOT_DESC or r.spec.get("target_slot") not in SLOT_DESC:
        raise HTTPException(422, "spec must use the bench's named positions")
    rid = uuid.uuid4().hex[:6]
    run = {"id": rid, "bench": r.bench, "model": r.model, "spec": r.spec, "n": max(1, min(r.trials, 50)), "trials": [],
           "stage": "queued", "current": 0, "done": False, "summary": None, "started": time.time(), "waiting_operator": None}
    RUNS[rid] = run
    threading.Thread(target=execute, args=(run,), daemon=True).start()
    return {"id": rid}


@app.get("/api/runs/{rid}")
def get_run(rid: str):
    if rid not in RUNS: raise HTTPException(404)
    return public(RUNS[rid])


class OpIn(BaseModel):
    src: str


@app.post("/api/runs/{rid}/operator")
def operator(rid: str, o: OpIn):
    run = RUNS.get(rid)
    if not run or not run.get("waiting_operator"): raise HTTPException(409, "nothing to reset")
    if o.src not in SLOT_DESC: raise HTTPException(422, "unknown position")
    run["waiting_operator"]["src"] = o.src
    OP_EVENTS[rid].set()
    return {"ok": True}


@app.post("/api/runs/{rid}/stop")
def stop(rid: str):
    if rid in RUNS: RUNS[rid]["stopped"] = True
    try: station("POST", "/estop", timeout=5)
    except Exception: pass
    return {"ok": True}


@app.get("/api/runs/{rid}/frame/{i}/{cam}.jpg")
def frame(rid: str, i: int, cam: str):
    b = (FRAMES.get((rid, i)) or {}).get(cam)
    if not b: raise HTTPException(404)
    return Response(b, media_type="image/jpeg")


@app.get("/api/camera/{cam}.jpg")
def camera(cam: str):
    if cam not in ("top", "wrist"): raise HTTPException(404)
    b = snap(cam)
    if not b: raise HTTPException(503, "no camera")
    return Response(b, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


# ---------- raw access: renter drives the bench, billed per minute ----------
SESSIONS = {}


class SessIn(BaseModel):
    bench: str
    minutes: int = 30


class MoveIn(BaseModel):
    src: str = ""
    dst: str = ""
    home: bool = False


class RuleIn(BaseModel):
    rule: str = ""


def sess(sid):
    s = SESSIONS.get(sid)
    if not s: raise HTTPException(404, "no such session")
    if s["ended"]: raise HTTPException(409, "session ended")
    return s


def slog(s, kind, text, **kw):
    s["log"].insert(0, {"t": time.time(), "kind": kind, "text": text, **kw})


@app.post("/api/sessions")
def new_session(r: SessIn):
    bench = next((b for b in BENCHES if b["id"] == r.bench), None)
    if not bench: raise HTTPException(404, "unknown bench")
    sid = uuid.uuid4().hex[:6]
    s = {"id": sid, "bench": r.bench, "minutes": max(5, min(r.minutes, 240)), "started": time.time(), "ended": False,
         "per_min": round(bench["price"] / 2, 2), "key": "cb_live_" + uuid.uuid4().hex[:20], "log": [], "slots": SLOT_DESC}
    SESSIONS[sid] = s
    slog(s, "info", f"Session started on {r.bench}. Station: {'live' if station_health() else 'simulated'}.")
    return s


@app.get("/api/sessions/{sid}")
def get_session(sid: str):
    s = SESSIONS.get(sid)
    if not s: raise HTTPException(404)
    used = (time.time() - s["started"]) / 60
    return {**s, "used_min": round(used, 1), "cost": round(used * s["per_min"], 2)}


@app.post("/api/sessions/{sid}/move")
def sess_move(sid: str, m: MoveIn):
    s = sess(sid); live = bool(station_health())
    try:
        if m.home:
            if live: station("POST", "/home", timeout=60)
            else: time.sleep(1)
            slog(s, "move", "Arm to home")
        else:
            if m.src not in SLOT_DESC or m.dst not in SLOT_DESC or m.src == m.dst: raise HTTPException(422, "pick two different named positions")
            pick_place(live, m.src, m.dst)
            slog(s, "move", f"Pick at {m.src} ({SLOT_DESC[m.src]}), place at {m.dst} ({SLOT_DESC[m.dst]})")
    except HTTPException: raise
    except Exception as e:
        slog(s, "error", f"Station error: {str(e)[:160]}"); raise HTTPException(502, str(e)[:160])
    return {"ok": True}


@app.post("/api/sessions/{sid}/judge")
def sess_judge(sid: str, r: RuleIn):
    s = sess(sid)
    frames = {c: snap(c) for c in ("top", "wrist")}
    spec = {"name": "Raw session check", "success_rule": r.rule or "The cube rests fully inside the bowl.", "target_slot": TARGET}
    v = judge(spec, frames, None)
    slog(s, "judge", v.get("reason", ""), verdict=v)
    return v


@app.post("/api/sessions/{sid}/operator")
def sess_operator(sid: str):
    s = sess(sid)
    slog(s, "operator", "Operator reset requested. An operator will return the cube to the start pad.")
    return {"ok": True}


@app.post("/api/sessions/{sid}/end")
def sess_end(sid: str):
    s = sess(sid); s["ended"] = True
    used = (time.time() - s["started"]) / 60
    slog(s, "info", f"Session ended after {used:.1f} min, ${used * s['per_min']:.2f}.")
    return {"ok": True}


@app.post("/api/estop")
def estop():
    try: station("POST", "/estop", timeout=5); return {"ok": True}
    except Exception as e: return {"ok": False, "note": f"station: {str(e)[:120]}"}


@app.get("/api/status")
def status():
    h = station_health()
    return {"station": "live" if h else "simulated", "station_url": STATION, "nemotron": nemotron_on(),
            "judge_model": CFG["vl"], "text_model": CFG["txt"], "token_factory": NB_URL}


@app.get("/api/benches")
def benches(): return BENCHES


@app.get("/api/tasks")
def tasks(): return TASKS


@app.get("/")
def index(): return FileResponse(ROOT / "static" / "landing.html")


@app.get("/app")
def platform_app(): return FileResponse(ROOT / "static" / "index.html")


@app.get("/slides")
def slides(): return FileResponse(ROOT / "static" / "slides.html")


@app.get("/notebook")
def notebook_page(): return FileResponse(ROOT / "static" / "notebook.html")


@app.get("/api/notebook/{name}")
def notebook_file(name: str):
    f = ROOT / "notebooks" / name
    if name != "ned2_demo.ipynb" or not f.exists(): raise HTTPException(404)
    return FileResponse(f, media_type="application/json")


@app.get("/api/jupyter")
def jupyter_link():
    """URL of the Jupyter server (on the robot or the station laptop), if the owner set JUPYTER_URL. The token is never exposed."""
    return {"url": os.getenv("JUPYTER_URL", "")}
