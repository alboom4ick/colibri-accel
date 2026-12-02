# Colibri demo film: script for the /studio workflow

Made with the [studio workflow](https://github.com/Layla-hackathon/studio-workflow) (`/studio`): real UI flying through 3D
space, one continuous camera, shots that transform into each other.

## Brief

| Brief | |
|---|---|
| Product | Colibri: rent a standardised real robot bench by the trial; NVIDIA Nemotron on Nebius Token Factory judges every trial and finds the failing step |
| Audience | Hackathon judges (Accel × Nebius Token Factory), then robot-AI startups and university labs |
| Format | **Horizontal 16:9, 1920×1080, 25 fps**, ends on the lock-up (no loop: it plays in a presentation) |
| Length | about 45 s |
| Voice-over | yes, one read (the script below, about 105 words) |
| Tone | calm, confident, precise. No hype, no invented numbers |
| Palette / type | plum `#160d1c` background, rose accent, green for pass; Inter Tight for headings, Inter for body (as in `platform/static/landing.html`) |

## Assets (all in this repo)

| Asset | Path |
|---|---|
| Logo + wordmark "colibri." | inline SVG in `platform/static/landing.html` (header) |
| **Our own arm, real outcomes** | `platform/static/replays/HOF-1/ep_24/clip.mp4` (success), `ep_10/clip.mp4` (real failure: cube dropped), `ep_03/clip.mp4` (real failure: missed the grasp); frames `f0..f7.jpg`, `final.jpg` in each |
| Other arms (public datasets, caption required) | `replays/BER-2` Franka (lerobot/droid_100), `replays/TOK-1` xArm, `replays/WAR-1` SO-101 |
| App screens | run `node demo/capture.mjs <out_dir>` with the server on :8000: it clicks through a full run and saves landing, robot, mode, task, 3D scene, review, live run, SOP and report screenshots. Better: build the shots from the real HTML/CSS of `platform/static/index.html` so the UI stays sharp in 3D |
| 3D bench scene | `platform/static/scene3d.js` (Three.js; the same table, bowl, cube and slot rings can be reused in the film) |

Before building the live-run and report shots, run one real **HOF-1** run so the on-screen verdicts, latencies and SOP steps are
Nemotron's actual output, not invented: `POST /api/runs` with `{"bench":"HOF-1","trials":6,...}`, or click through `/app`.

## Storyboard (about 45 s)

| # | Time | Shot (what we see) | On-screen text | Moves | Becomes |
|---|---|---|---|---|---|
| 1 | 0–5 s | Our Ned2 top-camera clip (HOF-1 ep_24) plays on a floating panel in dark space; a second, smaller panel shows a timer and a hand-written tally "✓ ✓ ✗ ?" | — | slow push-in on the panel | the panel shrinks into one card of a grid |
| 2 | 5–10 s | The robot picker: four bench cards (Ned2 · Hof, Franka, xArm, SO-101) each with a live thumbnail | **Rent a real robot bench.** | camera drifts across the grid; the Ned2 card lifts | the Ned2 card unfolds into the task step |
| 3 | 10–16 s | Task step: text types "Pick the cube and place it on the checkerboard". The spec card fills line by line; tag "Spec by Nemotron" | **Describe the task in plain words.** | typing; rows fade in top to bottom | the spec card's "Target" row flies down into the 3D scene |
| 4 | 16–21 s | The 3D bench (scene3d): cube drops onto its taught start ring, ghost outlines show other trial starts | — | slow orbit, one direction only | the scene's camera pushes into the table until it matches the real top-camera view |
| 5 | 21–29 s | Live run: real HOF-1 footage left, trial list right filling in: ✓ #1, ✓ #2, ✗ #3 with Nemotron's actual reason | **Nemotron judges every trial from the camera.** | rows slide in on the beat of each verdict | the ✗ row expands |
| 6 | 29–36 s | SOP view: the 8 sampled frames of the failed trial in a row, each with its SOP step number underneath; chips ✓1 ✓2 ✓3 ✓4 ✗5 | **Finds the step where it failed.** small: *NVIDIA SOP monitoring blueprint · Nemotron VL* | a light sweeps left to right along the frames, stops on step 5 | the chips slide up into the report |
| 7 | 36–41 s | Report: big success rate with its interval, one failure mode with its SOP step, "Next step" line, all from the real run | **A score you can trust, and what to fix next.** | numbers count up once, then hold | the report card folds down into the logo |
| 8 | 41–45 s | Lock-up: colibri. wordmark, line under it, partner line | **Real robots, by the trial.** small: *NVIDIA Nemotron on Nebius Token Factory* | still, slow drift | end (hold 2 s) |

## Voice-over (one read, about 105 words)

| # | Line |
|---|---|
| 1 | "Every robot model has to be tested on a real arm. Today, someone watches every trial, and writes down what happened." |
| 2 | "Colibri lets you rent a standard robot bench, by the trial." |
| 3 | "Describe the task in plain words. Nemotron turns it into a test a camera can check." |
| 4 | "It places the scene on the arm's taught positions." |
| 5 | "Your model runs. Nemotron, on Nebius Token Factory, judges every trial from the camera." |
| 6 | "When a trial fails, it finds the step, following NVIDIA's SOP monitoring blueprint." |
| 7 | "You get a score with an honest interval, and what to fix next." |
| 8 | "Colibri. Real robots, by the trial." |

Time the picture to the read (the studio workflow records the voice before timing the storyboard).

## Claims check (everything on screen must be true)

| Claim | Backed by |
|---|---|
| Nemotron judges every trial from camera frames | `platform/app.py` `judge()` / `judge_task()`; verdicts and latencies come from the real run you capture |
| It finds the failing SOP step | `platform/sop_review.py` + `sop_check_trial()`; README "Measured in development" |
| Footage is our own Ned2, real outcomes | `replays/HOF-1/manifest.json` (operator-labelled, nothing staged) |
| Any Franka / xArm / SO-101 footage | caption the dataset on screen: lerobot/droid_100, lerobot/utokyo_xarm_pick_and_place, lerobot/svla_so101_pickplace |
| Do NOT show | invented customer counts, prices as if real, "trusted by" logos, a live-arm claim for recorded footage (label it "recorded") |
