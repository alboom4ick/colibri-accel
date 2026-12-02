"""Cut public LeRobot robot datasets into per-episode replay clips + frames for the "replay benches".

  python build_replays.py <dataset_dir> <video_key> <bench_id> <arm_name> <hf_dataset_id> [episodes=6]

<dataset_dir> holds meta/episodes/chunk-000/file-000.parquet and video.mp4 (videos/<video_key>/chunk-000/file-000.mp4 from the hub).
Output: platform/static/replays/<bench_id>/ep_<n>/{clip.mp4, f0..f7.jpg, final.jpg} and manifest.json.
Datasets (Hugging Face, LeRobot format): lerobot/droid_100, lerobot/utokyo_xarm_pick_and_place, lerobot/svla_so101_pickplace.
"""
import json, subprocess, sys
from pathlib import Path
import pyarrow.parquet as pq

src, key, bench, arm, hf = sys.argv[1:6]
n_eps = int(sys.argv[6]) if len(sys.argv) > 6 else 6
src = Path(src); out = Path(__file__).resolve().parent.parent / "static" / "replays" / bench
out.mkdir(parents=True, exist_ok=True)
rows = pq.read_table(src / "meta/episodes/chunk-000/file-000.parquet").to_pylist()
video = src / "video.mp4"
manifest = {"bench": bench, "arm": arm, "dataset": hf, "source": f"https://huggingface.co/datasets/{hf}", "episodes": []}


def ff(*args):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *args], check=True)


jobs = []
for r in rows[:n_eps]:
    if not (r.get("tasks") or [""])[0]: continue
    i = r["episode_index"]; t0 = r[f"videos/{key}/from_timestamp"]; t1 = r[f"videos/{key}/to_timestamp"]
    jobs.append((r, i, t0, t1, f"ep_{i:02d}", False))
    if len(jobs) % 3 == 2:                                # staged failure: same real episode, cut at 55% (robot stops early)
        jobs.append((r, i, t0, t0 + (t1 - t0) * 0.55, f"ep_{i:02d}_cut", True))

for r, i, t0, t1, name, cut in jobs:
    d = out / name; d.mkdir(exist_ok=True)
    ff("-ss", f"{t0:.3f}", "-to", f"{t1:.3f}", "-i", str(video), "-an", "-vf", "scale=480:-2", "-c:v", "libx264",
       "-preset", "veryfast", "-crf", "30", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(d / "clip.mp4"))
    dur = t1 - t0
    for j in range(8):                                   # 8 evenly spaced frames for the SOP review
        ff("-ss", f"{t0 + dur * j / 8:.3f}", "-i", str(video), "-frames:v", "1", "-vf", "scale=512:-2", "-q:v", "4", str(d / f"f{j}.jpg"))
    ff("-ss", f"{max(t0, t1 - 0.15):.3f}", "-i", str(video), "-frames:v", "1", "-vf", "scale=512:-2", "-q:v", "3", str(d / "final.jpg"))
    manifest["episodes"].append({"episode": i, "task": (r.get("tasks") or [""])[0], "seconds": round(dur, 1), "dir": name, "staged_failure": cut})
    print(bench, "episode", i, round(dur, 1), "s:", manifest["episodes"][-1]["task"])

(out / "manifest.json").write_text(json.dumps(manifest, indent=2))
print("wrote", out / "manifest.json")
