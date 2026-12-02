# Colibri platform (demo)

Renters pick a robot bench, describe a task, connect their model and run N trials on a real arm.
Everything around one run is staged (other benches, prices, payments); the run itself is real.

Two modes after picking a robot:
- **Managed run**: we set up, run N trials, judge each with Nemotron, reset and report. Billed per trial.
- **Raw access**: the renter drives the bench for a booked time (live camera, API key, named pick-and-place moves, e-stop), can ask Nemotron to check the scene against any rule, and can request an operator reset. Billed per minute.

## Run it

```bash
cd platform
python -m venv ../.venv && ../.venv/bin/pip install -r requirements.txt
# key: NEBIUS_API_KEY or NEBIUS_TOKEN_FACTORY_API, from env or a .env file in platform/, repo root or its parent
STATION_URL=http://<station-laptop>:8200 STATION_TOKEN=<token> ../.venv/bin/uvicorn app:app --port 8000
```

Open http://localhost:8000. The header shows whether the station is **live** or **simulated**, and whether the judge is **Nemotron** or **mock**.

Station (next to the Ned2): see `station/` (`MOCK=1` works without a robot). Teach slots:
`A1` = start pad, `A2` = in the bowl, `A3` = on the table beside the bowl (used for staged "dropped" failures).

| Env | Default | Meaning |
|---|---|---|
| `STATION_URL` / `STATION_TOKEN` | `http://localhost:8200` / `dev` | station agent |
| `NEBIUS_BASE_URL` | `https://api.tokenfactory.nebius.com/v1` | Token Factory |
| `JUDGE_MODEL` / `TEXT_MODEL` | auto-picked from the catalog | Nemotron VL / text model ids |
| `START_SLOT` `TARGET_SLOT` `BESIDE_SLOT` | `A1` `A2` `A3` | named positions |
| `DEMO_FAIL_RATE` | `0.3` | how often the staged renter model fails |
| `OPERATOR_TIMEOUT` | `25` | seconds before an unattended operator reset runs |

## What Nemotron does (side-challenge write-up)

Served on Nebius Token Factory. Picked automatically: `nvidia/Nemotron-3.5-Super-VL` (vision) and `nvidia/nemotron-3-super-120b-a12b` (text).

1. **Task → bench spec.** The renter's plain-language task becomes a spec grounded in the bench's named positions, with a success rule agreed before the run.
2. **Judge every trial.** After each trial the station's camera frames go to Nemotron VL with the success rule. It returns an observation, where the cube is, a reason a researcher can act on ("released over the rim, landed left of the bowl"), confidence and verdict.
3. **Decide the reset.** The judge's cube location drives the reset: cube in the bowl → scripted return, no human; cube still on the start pad → nothing to do; anywhere else or low confidence → remote operator.
4. **Failure report.** Across all trials Nemotron groups the failures into modes and recommends what data to collect next.

Quality measures:
- The judge observes before it decides.
- A self-check overrides a verdict that contradicts the cube location the model itself reported, and lowers its confidence. This happened in testing.
- Malformed JSON is repaired or retried once.
- Low-confidence verdicts are flagged for human review.

## Demo flow (video)

1. Robot: filter by arm, pick **OWN-1 · Niryo Ned2 · live**.
2. Task: type "put the red cube in the bowl" → **Build spec with Nemotron**.
3. Model: paste a model id, choose Nebius GPU, 10 trials.
4. Review → **Start run**.
5. Live run: camera, stage pipeline, ✓/✗ with Nemotron's reason per trial, operator panel on a failed trial.
6. Report: success rate with likely range, failure modes, next step, final frame per trial.
