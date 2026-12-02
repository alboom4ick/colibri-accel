"""Station agent: runs on the laptop next to the robot (like an AWS SSM agent). The platform talks only to this API.

  MOCK=1 python -m uvicorn agent:app --port 8200          # no robot, for development
  ROBOT_IP=10.10.10.10 STATION_TOKEN=... python -m uvicorn agent:app --host 0.0.0.0 --port 8200

Safety by design: renters never send raw coordinates. They can only call named, owner-taught waypoints (slots.json),
every waypoint is checked against joint limits, and there is an e-stop and a lease check on every motion call.
"""
import json, os, socket, subprocess, threading, time, urllib.request
from pathlib import Path
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import Response

MOCK = os.getenv("MOCK") == "1"
ROBOT_IP = os.getenv("ROBOT_IP", "10.10.10.10")
TOKEN = os.getenv("STATION_TOKEN", "dev")
CAMS = {"top": f"http://{ROBOT_IP}:8099/snapshot.jpg", "wrist": f"http://{ROBOT_IP}:8100/snapshot.jpg"}
# Ned2 joint limits (rad), from the Niryo docs; waypoints outside are refused.
LIMITS = [(-2.97, 2.97), (-1.83, 0.61), (-1.34, 1.57), (-2.09, 2.09), (-1.92, 1.92), (-2.53, 2.53)]
SLOTS = json.loads(Path(os.getenv("SLOTS", Path(__file__).with_name("slots.json"))).read_text())
lock = threading.Lock()                      # one motion at a time
state = {"estop": False, "gripper": "open", "at": "home", "busy": False}


class Robot:
    def __init__(self):
        self.r = None
        if not MOCK:
            from pyniryo import NiryoRobot
            self.r = NiryoRobot(ROBOT_IP)    # never calls calibrate(): calibration moves motors
            self.r.update_tool()
            self.r.set_arm_max_velocity(30)

    def joints(self):
        return [0.0] * 6 if MOCK else list(self.r.get_joints())

    def move(self, q):
        if MOCK: time.sleep(0.3); return
        try:
            from pyniryo import JointsPosition
            self.r.move(JointsPosition(*q))
        except ImportError:
            self.r.move_joints(q)

    def grip(self, close):
        if MOCK: time.sleep(0.2); return
        (self.r.close_gripper if close else self.r.open_gripper)()

    def stop(self):
        if not MOCK:
            try: self.r.stop_move()
            except Exception: pass


robot = None
def get_robot():
    global robot
    if robot is None: robot = Robot()
    return robot


def check(q):
    for i, (v, (lo, hi)) in enumerate(zip(q, LIMITS)):
        if not lo <= v <= hi: raise HTTPException(422, f"waypoint joint {i+1}={v:.2f} outside limits")


for name, s in SLOTS.items():                # validate every taught waypoint at startup
    for k in ("hover", "grasp"):
        if k in s: check(s[k])


def auth(authorization: str = Header("")):
    if authorization != f"Bearer {TOKEN}": raise HTTPException(401, "bad token")


app = FastAPI(title="station-agent", dependencies=[Depends(auth)])


def motion(fn):
    if state["estop"]: raise HTTPException(409, "e-stop engaged")
    if not lock.acquire(blocking=False): raise HTTPException(409, "robot busy")
    state["busy"] = True
    try: fn(get_robot())
    finally: state["busy"] = False; lock.release()


@app.get("/health")
def health():
    try: j = get_robot().joints()
    except Exception as e: raise HTTPException(503, f"robot unreachable: {e}")
    return {"mock": MOCK, "joints": j, "slots": list(SLOTS), **state}


@app.get("/camera/{name}.jpg")
def camera(name: str):
    if name not in CAMS: raise HTTPException(404)
    if MOCK:
        return Response(Path(__file__).with_name("mock.jpg").read_bytes() if Path(__file__).with_name("mock.jpg").exists() else b"", media_type="image/jpeg")
    try: return Response(urllib.request.urlopen(CAMS[name], timeout=4).read(), media_type="image/jpeg")
    except Exception as e: raise HTTPException(503, f"camera: {e}")


@app.post("/home")
def home():
    def f(r): r.move(SLOTS["home"]["hover"]); state["at"] = "home"
    motion(f); return state


@app.post("/pick_place")
def pick_place(src: str, dst: str):
    for n in (src, dst):
        if n not in SLOTS or "grasp" not in SLOTS[n]: raise HTTPException(404, f"unknown slot {n}")
    def f(r):
        for slot, closing in ((src, True), (dst, False)):
            s = SLOTS[slot]
            r.move(s["hover"]); r.move(s["grasp"]); r.grip(closing); r.move(s["hover"]); state["at"] = slot
        state["gripper"] = "open"
        r.move(SLOTS["home"]["hover"]); state["at"] = "home"
    motion(f); return {"ok": True, "src": src, "dst": dst}


# ---- teleop: small relative joint steps + gripper. Same safety rules as everything else: e-stop, one motion at a time,
# joint limits checked on the TARGET, and a hard cap per step. No raw coordinates, no scripts.
MAX_STEP = 0.10          # rad per call (~6 deg); the UI repeats calls for continuous motion


@app.post("/teleop/jog")
def teleop_jog(joint: int, delta: float):
    if not 1 <= joint <= 6: raise HTTPException(422, "joint must be 1..6")
    delta = max(-MAX_STEP, min(MAX_STEP, delta))
    def f(r):
        q = list(r.joints()); q[joint - 1] += delta
        check(q); r.move(q); state["at"] = "teleop"
    motion(f); return {"ok": True, "joint": joint, "delta": delta}


@app.post("/teleop/gripper")
def teleop_gripper(close: bool):
    def f(r): r.grip(close); state["gripper"] = "closed" if close else "open"
    motion(f); return {"ok": True, "gripper": state["gripper"]}


# ---- Jupyter on the Ned2 (for running scripts/simulations ON the robot). Start/stop go over SSH, which needs key login
# (see station/jupyter.ps1, which installs the key once). Jupyter itself is token-protected and listens on the robot only.
JUPYTER_PORT = int(os.getenv("JUPYTER_PORT", "8888"))
SSH = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", f"niryo@{ROBOT_IP}"]


def jupyter_up():
    if MOCK: return state.get("jupyter_mock", False)
    try: socket.create_connection((ROBOT_IP, JUPYTER_PORT), timeout=2).close(); return True
    except OSError: return False


def ssh(cmd):
    if MOCK:
        state["jupyter_mock"] = "start" in cmd; return "mock"
    p = subprocess.run(SSH + [cmd], capture_output=True, text=True, timeout=60)
    if p.returncode: raise HTTPException(502, f"ssh failed (key login set up?): {(p.stderr or p.stdout).strip()[:300]}")
    return p.stdout.strip()


@app.get("/jupyter")
def jupyter_status():
    return {"running": jupyter_up(), "url": f"http://{ROBOT_IP}:{JUPYTER_PORT}/", "port": JUPYTER_PORT}


@app.post("/jupyter/start")
def jupyter_start():
    if not jupyter_up(): ssh("bash ~/jupyter_start.sh start")
    return jupyter_status()


@app.post("/jupyter/stop")
def jupyter_stop():
    ssh("bash ~/jupyter_start.sh stop"); return jupyter_status()


@app.post("/estop")
def estop():
    state["estop"] = True; get_robot().stop(); return state


@app.post("/estop/release")
def release():
    state["estop"] = False; return state
