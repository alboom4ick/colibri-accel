# Colibri: rent a real robot bench, get a trusted score

**For:** robotics startups and university labs who train robot AI models but don't own the right robot arm.
**What:** a marketplace of standardised robot benches. Labs with idle arms list them with our bench kit; renters book them to test their models.
- **Managed runs**, billed per trial: we run N trials, judge each one, reset the scene and send a report.
- **Raw access**, billed per minute: the renter drives the bench through safe, named moves.

**Why now:** testing a robot model on real hardware is slow and manual. A human watches every trial, decides pass or fail, and resets the scene by hand. Colibri automates the judging, the failure analysis and the reset decision with an open model.

## The app in action

Captured from a real run on the Franka replay bench (BER-2, public DROID episodes). Every verdict, SOP step and report line below is live Nemotron output.

| | |
|---|---|
| ![Landing](docs/screenshots/01-landing.png) | ![Pick a robot bench](docs/screenshots/02-robot.png) |
| **Landing page** | **1 · Pick a robot bench** |
| ![Task to spec](docs/screenshots/04-task.png) | ![3D scene](docs/screenshots/04-task-3d.png) |
| **2 · Task in plain words → bench spec by Nemotron** | **3 · Scene placed on the arm's taught positions** |
| ![Live run](docs/screenshots/07-live-sop.png) | ![Report](docs/screenshots/08-report.png) |
| **4 · Live run: recorded robot video, Nemotron verdict, NVIDIA SOP check** | **5 · Report: success rate with interval, failure modes with their SOP step, next step** |

![Report from a 10-trial run](docs/screenshots/10-report-team.png)
*A 10-trial report: Nemotron groups the failures ("Gripper closure failure", SOP step 2) and recommends what data to collect next.*

## Where Nebius Token Factory and NVIDIA Nemotron are used

All model calls go to **Nebius Token Factory** (OpenAI-compatible API, `https://api.tokenfactory.nebius.com/v1`) and use **open-weight NVIDIA Nemotron** models:
- `nvidia/Nemotron-3.5-Super-VL`: vision-language, the judge and the SOP reviewer
- `nvidia/nemotron-3-super-120b-a12b`: text, the task parser and the report writer

Model ids are discovered from the Token Factory catalog at startup (`platform/app.py`, `discover()`).

| # | Job (real work, not a chatbot) | Model | Code |
|---|---|---|---|
| 1 | **Task → bench spec.** The renter's plain-language task becomes a spec grounded in the bench's taught positions: start, target, a success rule a camera can check, randomisation and object colour. It also drives the 3D scene preview. | Nemotron text | `parse_task()`, `make_layout()` |
| 2 | **Judge every trial** from the station's camera frames: observation, then cube location, reason, confidence and verdict. | Nemotron VL | `judge()` |
| 3 | **Decide the physical reset** from the judge's output: cube in the target → scripted return; cube still at the start → nothing; anything else or low confidence → remote operator. | Nemotron VL output → `do_reset()` | `do_reset()` |
| 4 | **SOP review of trials** following NVIDIA's [SOP monitoring blueprint](https://github.com/NVIDIA/sop-monitoring-blueprints): the task is written as an SOP in the blueprint's `actions.json` format, Nemotron VL labels sampled frames with SOP steps using the blueprint's VLM prompt template, and a step checker reports missing and misordered steps and **the step where the trial failed**. | Nemotron VL | `platform/sop_review.py`, `sop_check_trial()` |
| 5 | **Failure report:** groups failures into modes, each with its failing SOP step, and recommends what data to collect next. | Nemotron text | `summarize()` |
| 6 | **Raw access scene check:** the renter asks "does the scene satisfy rule X?" at any time. | Nemotron VL | `/api/sessions/{id}/judge` |

### How we improved output quality

- **Observe before deciding:** the judge's JSON asks for an `observation` before the `success` field.
- **Self-check grounding:**
  - If the verdict contradicts the cube location the model itself reported, we override the verdict and lower its confidence. This happened in testing: the model once said "success" while placing the cube "beside" the bowl.
  - If every SOP step was observed but the judge says the outcome is wrong, the final placing step is marked failed.
  - If the outcome is correct but a step fell between sampled frames, that step is reported as "not captured", not as a failure.
- **Robust parsing:** reasoning traces are stripped, malformed JSON is repaired (we saw a missing opening quote), and the call is retried once.
- **Human only when needed:** confidence below 0.6 is flagged for human review. Reasoning models get enough token budget so their answers aren't cut off.

### Measured in development (2026-12-02, Token Factory)

| Call | Result |
|---|---|
| Task parsing | about 3 s |
| Failure report | about 2 s |
| Judge on real robot videos from public datasets | 4/4 recorded successes judged correctly, 2–7 s per call: DROID Franka "put the marker in the pot", "put the candy bar on the left side of the first shelf"; SO-101 "pink lego brick into the transparent box" ×2 |
| Judge on synthetic frames | cube in the bowl ✓ and cube beside the bowl ✗, both correct (after the self-check fix) |
| SOP step labelling, one real SO-101 episode (8 frames) | `[1,1,1,1,2,4,5,6]` in 6.4 s |

These are small spot checks, not a benchmark. A proper evaluation set comes next.

## What is real and what is staged in the demo

**Real:**
- Every Nemotron call: parsing, judging, SOP review, reports
- The station agent API for the Niryo Ned2 (`station/agent.py`)
- **Replay benches:** public LeRobot episodes judged and reviewed live by Nemotron
  - `BER-2` Franka (DROID): [lerobot/droid_100](https://huggingface.co/datasets/lerobot/droid_100)
  - `TOK-1` xArm: [lerobot/utokyo_xarm_pick_and_place](https://huggingface.co/datasets/lerobot/utokyo_xarm_pick_and_place)
  - `WAR-1` SO-101: [lerobot/svla_so101_pickplace](https://huggingface.co/datasets/lerobot/svla_so101_pickplace)
  - Clips were cut with `platform/replays/build_replays.py`. Every third trial is a **staged failure**: the same real episode cut at 55%, labelled as such in the UI. In testing, Nemotron judged the cut SO-101 episode as failed ("picked up the brick but failed to place it inside the transparent box") and the SOP review located the failure at step 5 (placing).

**Staged:**
- The "renter model" on the live Ned2 bench: it succeeds about 70% of the time and otherwise drops the cube or misses the grasp, so failures appear on demand
- Host listings, prices, payments
- Per-trial random start positions on the Ned2: it currently has one taught start position

## Responsible design

- Renters never send coordinates or code, only named, owner-taught waypoints, each checked against joint limits.
- One motion at a time, e-stop, token auth, session time limits.
- The physical safety limits are enforced by the station, not by the AI.
- The model's verdicts carry confidence. Low-confidence verdicts go to a human.
- Camera frames are used only during a lease.

## Run it

```bash
cd platform && python -m venv ../.venv && ../.venv/bin/pip install -r requirements.txt pyarrow
# Token Factory key in env (NEBIUS_API_KEY or NEBIUS_TOKEN_FACTORY_API) or a git-ignored .env file
../.venv/bin/uvicorn app:app --port 8000      # landing: /   platform: /app
```

Connecting the real arm: run `station/` next to the Ned2 and set `STATION_URL` / `STATION_TOKEN` (see `platform/README.md`, `CLAUDE.md`).

## Business

**Revenue:** per trial (managed) or per minute (raw). Hosts keep 65–80% of each rental; we take the rest, plus sales of the bench kit.

**First users:** university robotics groups with idle arms (supply) and seed-stage robot-AI startups without hardware (demand).

**Our edge:**
- Neutral: we build no robots and no models
- Repeatable, standardised benches
- Remote, AI-decided resets, so a bench runs without a person standing at it
