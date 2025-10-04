import json
from pathlib import Path
import re

trace_dir = Path("simple_traces/20250923_141506")
START_ID = 1620
NUM_PROBLEMS = 50

# Find all trace files with pid >= 1620
trace_files = []
for file in trace_dir.glob("problem_*_trace.json"):
    match = re.match(r"problem_(\d+)_trace\.json", file.name)
    if match:
        pid = int(match.group(1))
        if pid >= START_ID:
            trace_files.append((pid, file))

# Sort by pid and take the first NUM_PROBLEMS
trace_files.sort()
trace_files = trace_files[:NUM_PROBLEMS]

correct = 0
total = 0

for pid, trace_file in trace_files:
    with open(trace_file, "r") as f:
        data = json.load(f)
        traces = data.get("traces", data)
        result = traces.get("result", {})
        if result.get("is_correct") is True:
            correct += 1
        total += 1

print(f"Correct: {correct} out of {total} (first {NUM_PROBLEMS} problems from {START_ID} onwards)")