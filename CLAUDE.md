# Colibri: robot rental marketplace (Accel x Nebius Token Factory hackathon)

**Hard deadline: submission 2026-12-02 15:00 (Berlin). Freeze features ~14:30.** Be fast, cut scope, keep the demo working.

## Challenge (from the slide)
"Future Founders: from open model to real product." Build a working AI product for a clearly defined customer using at least one
approved open-weight model served through **Nebius Token Factory**. Show a **measurable advantage** (quality, speed, cost, control or
adaptability) against a reasonable baseline. Treat today as day one of a company: someone must pay for it, it must be able to grow.
Product thinking, design and a credible route to first users count as much as code.

Scoring (1-5): product/user value 25%, problem & company potential 20%, **measurable model advantage 20%**, **technical execution +
Token Factory use 20%**, demo clarity 10%, responsible design 10%. Partner credits for Token Factory are available (key via env var,
never in the repo or in chat logs).

## The idea
AI labs own robots that sit idle; researchers lack capital for hardware. A service connects them, like AWS for robots:
- Researcher web app: pick robot model, OS/library image, environment preset (cube sorting, moving objects; t-shirt folding = roadmap
  only), book a slot, see live status and camera.
- Robot owner: lists a robot with a **hardware kit** (camera, mount, controller box, preset pack), sets price/availability. Platform takes a cut.
- AWS analogy: robot model = instance type; software image (Docker) = AMI; preset = launch template; terminate+wipe = software teardown
  plus **physical scene reset**; health check = scene matches the preset's golden state.
- **Bottleneck we solve: environment reset after each session.** Software reset is easy; the physical scene is not.

## Where the open model is used (this is what the judges score)
Reset loop with a VLM on Token Factory (e.g. a Qwen-VL class model; check which VLMs the account lists):
1. Preset stores a golden image + object slots. 2. After a session the VLM compares the live top-camera frame with the golden image
and lists displaced objects. 3. It emits a pick-and-place plan in terms of **named slots only** (A1, A2...). 4. Validator checks the plan
(slot names exist, no unknown moves), the arm executes via the station agent. 5. VLM re-checks; if it matches, the robot is `available`.
Optional: VLM verifies job outcome for billing.
**Benchmark to build:** same 20-30 captured frames, open VLM on Token Factory vs a closed-VLM baseline: reset success rate, latency,
cost per reset. Resets run after every session, so cost and latency matter most there. Put one chart/table in the demo.

## Architecture
Platform (FastAPI + simple web frontend, runs on the owner's Mac in Berlin) <-- HTTPS (Cloudflare quick tunnel, or Tailscale) -->
**station agent** on the Windows laptop at the remote setup (`station/agent.py`) <-- Niryo hotspot or LAN --> Niryo Ned2 at `10.10.10.10`.
- Session states: `available -> provisioning -> running -> resetting -> verifying -> available`.
- `RobotDriver` idea: the agent has MOCK=1 mode so everything demos even if the real arm is offline. Have a recorded-run fallback video.
- Responsible design: renters never send raw coordinates or code, only named owner-taught waypoints; joint limits checked; e-stop;
  session time limits; token auth; owner approves presets; camera data only during a lease.

## Station agent API (`station/agent.py`, port 8200, header `Authorization: Bearer <STATION_TOKEN>`)
`GET /health` (joints, slots, state) | `GET /camera/{top|wrist}.jpg` | `POST /home` | `POST /pick_place?src=A1&dst=A2` |
`POST /estop` | `POST /estop/release`. One motion at a time (409 if busy). Waypoints in `station/slots.json` (joint space, `hover` and
`grasp` per slot, `home` has `hover` only). Mock mode tested locally; **not yet tested on the real robot**. Slot values in git are placeholders.

## Robot facts (Niryo Ned2, from the owner's earlier sessions)
- IP `10.10.10.10` (Niryo hotspot) ; pyniryo on port 40001, rosbridge on 9090, SSH user `niryo` (password in Niryo docs, not stored).
- **Never call `calibrate()` from code** (moves motors; robot calibrates in Studio). Past hardware error 32 on joint 6; keep speeds low
  (agent sets arm max velocity 30), test one slow `/home` first.
- The Ned2 may accept only one pyniryo client at a time: stop the agent before running `teach.ps1`.
- Wi-Fi hotspot drops rosbridge messages in bursts; prefer wired. Tool: gripper attached (use pyniryo open/close_gripper after `update_tool()`).
- Cameras: USB cams on the robot, streamed by `station/robot/usbcam_server.py` (top "HD 720P" port 8099, wrist "H264 USB Camera" port 8100,
  `/snapshot.jpg`, `/stream`, `/status`). `station/robot/cams_start.sh` starts both. Device names/numbers can change after reboot.

## Remote station (Windows laptop at the remote setup) bring-up
`setup.ps1` already ran OK there (venv built, robot pingable). Tailscale is NOT installed. Remaining, in order:
1. `station\teach.ps1 <slot> <hover|grasp>` for `home hover`, `A1 hover/grasp`, `A2 hover/grasp` (arm in learning mode, agent stopped).
2. `station\go.ps1`: starts cameras on the robot (SSH password prompt once), starts the agent in a new window, checks `/health`, installs
   cloudflared if needed and opens a quick tunnel. Output: a `https://*.trycloudflare.com` URL + the token from `station\.env`.
3. Acceptance test from the platform side: `/health`, `/camera/top.jpg`, `/home` via the tunnel URL.
All PowerShell scripts are untested on Windows; fix them as needed. `.env` and `remote-station.md` are git-ignored; never commit tokens.

## Plan and status (update this list)
- [x] Challenge + scoring read; idea defined; station agent written and tested in mock mode; Windows scripts pushed.
- [ ] Remote station online (URL + token), cameras verified, waypoints taught, one real `/home` and one `/pick_place`.
- [ ] Platform backend (FastAPI): robot registry, presets, booking, session state machine, proxy to station agent (mock fallback).
- [ ] Web app: researcher view + owner view + live status/camera.
- [ ] VLM reset loop on Token Factory + benchmark script (open vs closed baseline, 20+ frames) + chart.
- [ ] Pitch (2-3 min): pain, demo, benchmark numbers, business model (hourly rental cut + kit sales), first-user route (labs with idle
      robots, university robotics groups), responsible design slide. Record a backup demo video.

## Working agreements
Python 3 + FastAPI; keep it small and runnable. No secrets in git. Ask before destructive or outward-facing actions. Report real test
results honestly (what was actually run, what was only written).
