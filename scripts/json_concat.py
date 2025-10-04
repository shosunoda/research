import json
from pathlib import Path

dataset_path = Path("dataset/olympiadbench_50_seed42.jsonl")
trace_dir = Path("simple_traces/20250923_141506")
output_file = trace_dir / "annotated_traces.jsonl"

STOP_ID = 2415

problem_ids = []
with open(dataset_path, "r") as f:
    for line in f:
        obj = json.loads(line)
        pid = obj.get("id")
        if pid is not None:
            problem_ids.append(pid)
        if pid == STOP_ID:
            break  

with open(output_file, "w") as outfile:
    for pid in problem_ids:
        trace_file = trace_dir / f"problem_{pid}_trace.json"
        if not trace_file.exists():
            print(f"Skipping missing: {trace_file}")
            continue
        with open(trace_file, "r") as f:
            data = json.load(f)
            outfile.write(json.dumps(data) + "\n")

print(f"✅ Done! Wrote {output_file} up to and including problem {STOP_ID}.")