# Colibri demo film: script for the /studio workflow

Made with the [studio workflow](https://github.com/Layla-hackathon/studio-workflow) (`/studio`): real UI flying through 3D
space, one continuous camera, shots that transform into each other.

## Brief

| Brief | |
|---|---|
| Product | Colibri: rent a standardised real robot bench by the trial; NVIDIA Nemotron on Nebius Token Factory judges every trial and finds the failing step |
| Audience | Hackathon judges (Accel × Nebius Token Factory), then robot-AI startups and university labs |
| Format | **Horizontal 16:9, 1920×1080, 25 fps**, ends on the lock-up (no loop: it plays in a presentation) |
| Length | about 60 s (business story + product); a 45 s cut is described under the voice-over |
| Voice-over | yes, one read (the script below, about 140 words) |
| Tone | calm, confident, precise. No hype, no invented numbers |
| Palette / type | plum `#160d1c` background, rose accent, green for pass; Inter Tight for headings, Inter for body (as in `platform/static/landing.html`) |

## Assets (all in this repo)

| Asset | Path |
|---|---|
| Logo + wordmark "colibri." | inline SVG in `platform/static/landing.html` (header) |
| **Our own arm, real outcomes** | `platform/static/replays/REM-1/ep_24/clip.mp4` (success), `ep_10/clip.mp4` (real failure: cube dropped), `ep_03/clip.mp4` (real failure: missed the grasp); frames `f0..f7.jpg`, `final.jpg` in each |
| Other arms (public datasets, caption required) | `replays/BER-2` Franka (lerobot/droid_100), `replays/TOK-1` xArm, `replays/WAR-1` SO-101 |
| App screens | run `node demo/capture.mjs <out_dir>` with the server on :8000: it clicks through a full run and saves landing, robot, mode, task, 3D scene, review, live run, SOP and report screenshots. Better: build the shots from the real HTML/CSS of `platform/static/index.html` so the UI stays sharp in 3D |
| 3D bench scene | `platform/static/scene3d.js` (Three.js; the same table, bowl, cube and slot rings can be reused in the film) |

Before building the live-run and report shots, run one real **REM-1** run so the on-screen verdicts, latencies and SOP steps are
Nemotron's actual output, not invented: `POST /api/runs` with `{"bench":"REM-1","trials":6,...}`, or click through `/app`.

## The story in one line

Robot arms sit idle in labs while robot-AI teams can't afford hardware. **Colibri is the AWS of robot arms:** labs list their idle arms
with our bench kit and earn from every rental; renters run their models on a standard bench and get a judged, trusted score.
Nemotron on Nebius Token Factory is what makes a bench run without a person standing next to it.

## Business points the film must land

| Point | How it shows |
|---|---|
| Two-sided marketplace | supply (labs with idle arms) and demand (teams with models, no arms) are both on screen |
| Hosts earn | a host dashboard card: arm listed, idle hours turned into rentals, **hosts keep 65–80%** |
| The bench kit is the standard | the kit pieces (top camera, side camera, light bar, safety box, object set) snap onto the arm; every bench looks the same, so scores are comparable |
| Two ways to pay | **Managed runs, per trial** (we run N trials, judge, reset, report) · **Raw access, per minute** |
| Why it scales | Nemotron judges and decides resets; a remote operator steps in only when it is unsure, so one operator covers many benches |
| How we earn | our cut of every rental + bench kit sales |

## Storyboard (about 60 s)

| # | Time | Shot (what we see) | On-screen text | Moves | Becomes |
|---|---|---|---|---|---|
| 1 | 0–5 s | A lab at night: our Ned2 top-camera frame (REM-1 `f0.jpg`) dimmed, a small clock ticking past hours; tag "idle" | **Robot arms sit idle in labs.** | slow push-in | the frame slides left, a second panel slides in from the right |
| 2 | 5–9 s | Right panel: a model-training curve / a laptop terminal with a policy checkpoint, no robot | **Robot-AI teams have models, but no arm to test them on.** | slow drift; both panels side by side | the two panels pull together into one card with a line between them |
| 3 | 9–14 s | colibri. wordmark appears on the line joining the two sides; under it two labels: *Hosts* · *Renters* | **Colibri: the AWS of robot arms.** | camera settles, centred | the "Hosts" label expands into the kit |
| 4 | 14–20 s | The bench kit (landing-page bench illustration) assembles around the arm: top camera, side camera, light bar, safety box, objects | **Our kit turns any arm into a standard bench.** | pieces snap in one by one, same direction | the finished bench becomes a card on a host dashboard |
| 5 | 20–25 s | Host view: the remote Ned2 setup listed; availability, price per trial, earnings line "Hosts keep 65–80% of every rental" | **Hosts earn from idle hours.** | numbers tick once, hold | the card flips into the renter's robot picker |
| 6 | 25–30 s | Robot picker: Ned2 (remote setup), Franka, xArm, SO-101 cards with real looping footage; small toggle **Managed · per trial** / **Raw · per minute** | **Renters book a bench by the trial or by the minute.** | drift across; Ned2 card lifts | Ned2 card unfolds into the task step |
| 7 | 30–35 s | Task typed in plain words → spec card "Spec by Nemotron"; 3D scene: cube drops onto its taught circle | **Describe the task. Nemotron turns it into a test.** | typing, then cube drop | the 3D camera pushes into the real top-camera view |
| 8 | 35–43 s | Live run, real REM-1 footage: trial list fills ✓ ✓ ✗ with Nemotron's actual reasons and "Operator label: failure · cube dropped · Agrees" | **Nemotron judges every trial.** | rows slide in on each verdict | the ✗ row expands |
| 9 | 43–49 s | SOP chips ✓1 ✓2 ✓3 ✓4 ✗5 over the 8 frames; then a small reset strip: "auto reset" / "operator needed" | **Finds the failing step. Decides the reset.** small: *NVIDIA SOP monitoring blueprint* | light sweeps along frames | chips slide up into the report |
| 10 | 49–55 s | Report: success rate with interval, failure mode with SOP step, next step; "Judge agreement with operator labels" line | **A trusted score, and what to fix next.** | count-up once, hold | report folds down into a revenue line |
| 11 | 55–60 s | Lock-up: colibri. · three short lines: *Hosts earn from idle arms* · *Renters test on real hardware* · *We take a cut of every rental + kit sales*; partner line | **Real robots, by the trial.** small: *NVIDIA Nemotron on Nebius Token Factory* | still, slow drift | end, hold 2 s |

## Voice-over (one read, about 140 words)

| # | Line |
|---|---|
| 1 | "Robot arms sit idle in labs, most of the week." |
| 2 | "Meanwhile, robot-AI teams have models, but no arm to test them on." |
| 3 | "Colibri connects them. Think AWS, for robot arms." |
| 4 | "Labs add our bench kit: cameras, light, a safety box and a standard object set. Every bench is the same, so every score is comparable." |
| 5 | "Hosts list their arm and earn from every rental." |
| 6 | "Renters book a bench by the trial, or by the minute." |
| 7 | "Describe the task in plain words. Nemotron turns it into a test a camera can check." |
| 8 | "Your model runs. Nemotron, on Nebius Token Factory, judges every trial." |
| 9 | "When one fails, it finds the step, and decides how the scene gets reset. A remote operator steps in only when it isn't sure." |
| 10 | "You get a trusted score, and what to fix next." |
| 11 | "Colibri. Real robots, by the trial." |

Time the picture to the read (the studio workflow records the voice before timing the storyboard). If the film must stay at 45 s,
cut shots 2 and 5 into shots 1 and 4 and drop VO lines 2 and 5.

## Claims check (everything on screen must be true)

| Claim | Backed by |
|---|---|
| Nemotron judges every trial from camera frames | `platform/app.py` `judge()` / `judge_task()`; verdicts and latencies come from the real run you capture |
| It finds the failing SOP step | `platform/sop_review.py` + `sop_check_trial()`; README "Measured in development" |
| Footage is our own Ned2, real outcomes | `replays/REM-1/manifest.json` (operator-labelled, nothing staged) |
| Any Franka / xArm / SO-101 footage | caption the dataset on screen: lerobot/droid_100, lerobot/utokyo_xarm_pick_and_place, lerobot/svla_so101_pickplace |
| "Hosts keep 65–80%", per-trial / per-minute pricing | our planned business model (README "Business"); say it as how it works, never as revenue we already have |
| Do NOT show | invented customer counts, prices as if real, "trusted by" logos, a live-arm claim for recorded footage (label it "recorded") |
