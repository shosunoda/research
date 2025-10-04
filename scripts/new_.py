import json
from pathlib import Path

# Paths
dataset_path = Path("dataset/olympiadbench_50_seed42.jsonl")
trace_dir = Path("simple_traces/20250923_141506")
output_file = trace_dir / "annotated_traces_from_1620.jsonl"

START_ID = 1620

# 1. Read problem IDs in order from olympiadbench_50_seed42.jsonl
problem_ids = []
with open(dataset_path, "r") as f:
    for line in f:
        obj = json.loads(line)
        pid = obj.get("id")
        if pid is not None and int(pid) >= START_ID:
            problem_ids.append(pid)

# 2. For each ID, append the corresponding trace file (if it exists)
with open(output_file, "w") as outfile:
    for pid in problem_ids:
        trace_file = trace_dir / f"problem_{pid}_trace.json"
        if not trace_file.exists():
            print(f"Skipping missing: {trace_file}")
            continue
        with open(trace_file, "r") as f:
            data = json.load(f)
            outfile.write(json.dumps(data) + "\n")

print(f"✅ Done! Wrote {output_file} for all problems from {START_ID} onwards.")