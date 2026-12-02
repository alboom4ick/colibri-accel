"""SOP review of failed trials, following NVIDIA's SOP monitoring blueprint
(https://github.com/NVIDIA/sop-monitoring-blueprints, agentic/ds-sop-skills/deepstream-sop).

Same pipeline shape as the blueprint, sized for a hackathon bench:
  1. the task is written as an SOP in the blueprint's actions.json format (numbered steps + "not in SOP" + skippable steps),
  2. a VLM labels the trial's frames with SOP action labels, using the blueprint's VLM prompt template
     (the blueprint uses Cosmos-Reason "or other VLMs"; here: NVIDIA Nemotron VL on Nebius Token Factory),
  3. a step checker reports missing and mis-ordered steps for the cycle (the blueprint's MissingNumberDetector output fields),
  4. the first missing step is where the trial failed.
The full DeepStream/Triton microservice is not deployed here; this reuses its SOP format, prompt and checker semantics.
"""
import re


def sop_actions(spec, slot_desc):
    if spec.get("task"):                                  # recorded episode: generic pick-and-place SOP for its instruction
        t = spec["task"].rstrip(".")
        actions = [f"(1) moving the open gripper toward the object named in the instruction \"{t}\"",
                   "(2) closing the gripper around that object",
                   "(3) lifting the object while holding it",
                   "(4) carrying the object to the place named in the instruction",
                   "(5) placing and releasing the object so the instruction is satisfied",
                   "(6) moving the arm away from the object",
                   "(7) doing action not belong to the defined SOP"]
        return {"actions": actions, "actions_can_be_skipped": [actions[5], actions[6]]}
    obj = spec.get("object") or "cube"
    src = slot_desc.get(spec.get("start_slot"), "the start position")
    dst = slot_desc.get(spec.get("target_slot"), "the target")
    actions = [
        f"(1) moving the open gripper above the {obj} at the start position ({src})",
        f"(2) lowering the gripper and closing it around the {obj}",
        f"(3) lifting the {obj} off the table while holding it",
        f"(4) carrying the {obj} to above the target ({dst})",
        f"(5) lowering and releasing the {obj} so it rests at the target",
        "(6) returning the arm to its home pose",
        "(7) doing action not belong to the defined SOP",
    ]
    return {"actions": actions, "actions_can_be_skipped": [actions[5], actions[6]]}


SYSTEM = ("You are an expert process analyst specializing in Standard Operating Procedures (SOP) for robot manipulation. "
          "You will be shown a sequence of camera frames from one robot trial, in time order. "
          "Your task is to identify which specific SOP action is being performed in each frame.")


def user_prompt(sop, n_frames):
    action_list = "\n".join(sop["actions"])
    return (f"Based on the {n_frames} frames provided (in time order), identify for EACH frame which ONE of the following actions "
            f"is being performed:\n{action_list}\n\n"
            "Respond with ONLY JSON: {\"labels\": [action number per frame, in order]}")


def number(label):
    m = re.search(r"\((\d+)\)", str(label)) or re.search(r"(\d+)", str(label))
    return int(m.group(1)) if m else None


def check(sop, observed):
    """Single-cycle SOP check with the blueprint checker's output fields."""
    skip = {number(a) for a in sop["actions_can_be_skipped"]}
    required = [number(a) for a in sop["actions"] if number(a) not in skip]
    seq = []
    for n in observed:                                   # duplicates are not errors: collapse repeats
        if n in required and (not seq or seq[-1] != n): seq.append(n)
    seen, misordered, highest = set(), [], 0
    for n in seq:
        if n < highest and n not in seen: misordered.append(n)
        seen.add(n); highest = max(highest, n)
    missing = [n for n in required if n not in seen]
    first_missing = missing[0] if missing else None
    label = {number(a): a for a in sop["actions"]}
    completed = [n for n in required if n in seen and (first_missing is None or n < first_missing)]
    return {"observed_sequence": seq, "missing_detected": missing, "misordered_detected": misordered,
            "cycle_completed": not missing and not misordered,
            "failed_step": first_missing, "failed_step_label": label.get(first_missing),
            "last_completed_step": completed[-1] if completed else None,
            "steps": [{"n": n, "label": label[n], "ok": n in seen} for n in required]}


def mock_observed(kind):
    """What the staged renter model did, as SOP step numbers (used when there are no frames)."""
    return {"place": [1, 2, 3, 4, 5, 6], "drop": [1, 2, 3, 4, 7, 6], "miss": [1, 7, 6]}.get(kind, [1])
