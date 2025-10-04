import json

input_files = [
    "trace1.json",
    "trace2.json",
    "trace3.json",
    "trace4.json",
    "trace5.json"
]

output_file = "combined.jsonl"

with open(output_file, "w") as outfile:
    for file in input_files:
        with open(file, "r") as f:
            data = json.load(f)
            # If the file contains a list of objects
            if isinstance(data, list):
                for obj in data:
                    outfile.write(json.dumps(obj) + "\n")
            else:
                # If it’s a single JSON object (like your traces)
                outfile.write(json.dumps(data) + "\n")

print(f"✅ Done! Wrote {output_file}")