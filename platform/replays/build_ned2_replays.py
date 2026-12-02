"""Replay bench from our OWN Niryo Ned2 recordings (remote setup, hand-guided, LeRobot v3), with REAL labelled outcomes.

  python build_ned2_replays.py <ned2_dataset_dir> <bench_id> <episode,...> [video_key=observation.images.top]

Unlike the public benches (every third failure staged by cutting a success at 55%), the failures here are real takes,
labelled by the operator when saving (episode_outcomes.jsonl: success 1/0 + reason). The manifest keeps that ground truth
(`ground_truth`, `note`) so the judge can be scored against it.
Output: platform/static/replays/<bench_id>/ep_<n>/{clip.mp4, f0..f7.jpg, final.jpg} and manifest.json.
"""
import glob, json, subprocess, sys
from pathlib import Path
import pyarrow.parquet as pq

src = Path(sys.argv[1]); bench = sys.argv[2]; wanted = [int(x) for x in sys.argv[3].split(",")]
key = sys.argv[4] if len(sys.argv) > 4 else "observation.images.top"
out = Path(__file__).resolve().parent.parent / "static" / "replays" / bench
out.mkdir(parents=True, exist_ok=True)
info = json.loads((src / "meta/info.json").read_text())
rows = {}
for f in sorted(glob.glob(str(src / "meta/episodes/*/*.parquet"))):
    for r in pq.read_table(f).to_pylist():
        rows[r["episode_index"]] = r
outcomes = {int(d["episode"]): d for d in map(json.loads, (src / "episode_outcomes.jsonl").read_text().splitlines()) if d}
TASK = "pick the cube from the conveyor belt and place it on the checkerboard sheet"
manifest = {"bench": bench, "arm": "Niryo Ned2", "dataset": "own recording on a remote setup (hand-guided, LeRobot v3)",
            "source": "", "ground_truth": "operator label per episode (real failures, none staged)", "episodes": []}


def ff(*args):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *args], check=True)


for i in wanted:
    r = rows[i]; o = outcomes.get(i, {})
    video = src / info["video_path"].format(video_key=key, chunk_index=r[f"videos/{key}/chunk_index"], file_index=r[f"videos/{key}/file_index"])
    t0, t1 = r[f"videos/{key}/from_timestamp"], r[f"videos/{key}/to_timestamp"]
    d = out / f"ep_{i:02d}"; d.mkdir(exist_ok=True)
    ff("-ss", f"{t0:.3f}", "-to", f"{t1:.3f}", "-i", str(video), "-an", "-vf", "scale=480:-2", "-c:v", "libx264",
       "-preset", "veryfast", "-crf", "30", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(d / "clip.mp4"))
    dur = t1 - t0
    for j in range(8):
        ff("-ss", f"{t0 + dur * j / 8:.3f}", "-i", str(video), "-frames:v", "1", "-vf", "scale=512:-2", "-q:v", "4", str(d / f"f{j}.jpg"))
    ff("-ss", f"{max(t0, t1 - 0.15):.3f}", "-i", str(video), "-frames:v", "1", "-vf", "scale=512:-2", "-q:v", "3", str(d / "final.jpg"))
    manifest["episodes"].append({"episode": i, "task": TASK, "seconds": round(dur, 1), "dir": d.name, "staged_failure": False,
                                 "ground_truth": "success" if o.get("success") == 1 else "failure", "note": o.get("comment", "")})
    print(bench, "episode", i, round(dur, 1), "s:", manifest["episodes"][-1]["ground_truth"], manifest["episodes"][-1]["note"])

(out / "manifest.json").write_text(json.dumps(manifest, indent=2))
print("wrote", out / "manifest.json")
