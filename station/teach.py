"""Teach waypoints: put the arm in learning mode (free-motion button), move it by hand, press Enter to save.
   python teach.py A1 hover     -> saves current joints as slots.json["A1"]["hover"]
   python teach.py A1 grasp
Use names: home (hover only), then one slot per cube position. Never calls calibrate()."""
import json, sys, os
from pathlib import Path
from pyniryo import NiryoRobot
slot, kind = sys.argv[1], sys.argv[2]
r = NiryoRobot(os.getenv("ROBOT_IP", "10.10.10.10"))
q = [round(float(v), 4) for v in r.get_joints()]
p = Path(__file__).with_name("slots.json"); d = json.loads(p.read_text())
d.setdefault(slot, {})[kind] = q; p.write_text(json.dumps(d, indent=2))
print(slot, kind, q); r.close_connection()
