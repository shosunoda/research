import json, random, pathlib

DATA_PATH = "dataset/mathproblems.json"
OUT_PATH = "dataset/olympiadbench_50_seed42.jsonl"

def main():
    data = json.loads(pathlib.Path(DATA_PATH).read_text())
    assert isinstance(data, list) and len(data) == 675
    random.seed(42)
    idxs = sorted(random.sample(range(len(data)), 50))
    pathlib.Path("data").mkdir(parents=True, exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        for i in idxs:
            f.write(json.dumps({"index": i, **data[i]}, ensure_ascii=False) + "\n")
    print("Wrote:", OUT_PATH)
    print("Indices:", idxs)

if __name__ == "__main__":
    main()