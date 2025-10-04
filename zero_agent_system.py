import os, json, re
from tqdm import tqdm
from openai import OpenAI

IN_PATH = "dataset/olympiadbench_50_seed42.jsonl"
OUT_PATH = "results/zero_shot_gpt4o_preds10.jsonl"

PROMPT_TMPL = """You are a careful competition mathematician.
Solve the problem step by step. Show your reasoning clearly.
At the end, output ONLY the final numeric or short-form answer on a new line
in the exact canonical format (no extra words). Use \\boxed{{...}} if the reference uses that.

Problem:
{q}
"""

BOXED_RE = re.compile(r"\\boxed\{([^{}]+)\}")
LATEX_STRIP_RE = re.compile(
    r"(?:\\left|\\right|\\,|\\!|\\;|\\:|\\tfrac|\\dfrac|\\mathrm|\\text|\\operatorname)"
)

def extract_final(text: str) -> str:
    """Prefer the last \boxed{...}. If none, take the last non-empty line."""
    if not text:
        return ""
    boxes = BOXED_RE.findall(text)
    if boxes:
        return boxes[-1].strip()
    # fallback: last non-empty line
    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    return lines[-1] if lines else ""

def normalize(ans: str) -> str:
    """Make a simple canonical form for string EM matching."""
    if ans is None:
        return ""
    s = ans.strip()

    if s.startswith("$") and s.endswith("$"):
        s = s[1:-1].strip()

    if (s.startswith("(") and s.endswith(")")) or (s.startswith("{") and s.endswith("}")):
        s = s[1:-1].strip()

    s = re.sub(r"\\boxed\{(.+?)\}", r"\1", s)

    s = LATEX_STRIP_RE.sub("", s)
    s = s.replace("\\cdot", "*")
    s = s.replace("\\times", "*")
    s = s.replace("\\,", "").replace(" ", "").replace(",", "")

    s = re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"\1/\2", s)

    s = re.sub(r"\*{2,}", "*", s).rstrip(".")

    return s

def main():
    os.makedirs("runs", exist_ok=True)
    rows = [json.loads(l) for l in open(IN_PATH, "r", encoding="utf-8")]
    client = OpenAI() 

    gold_norm, pred_norm = [], []
    with open(OUT_PATH, "w", encoding="utf-8") as out:
        for row in tqdm(rows):
            q = row["question"]
            gold = row.get("final_answer", [""])[0]
            prompt = PROMPT_TMPL.format(q=q)
            resp = client.chat.completions.create(
                model="gpt-4o",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
            )
            pred = resp.choices[0].message.content.strip()
            answer = extract_final(pred)

            out.write(json.dumps(
                {"index": row["index"], "gold": gold, "answer": answer, "pred": pred},
                ensure_ascii=False
            ) + "\n")

            gold_norm.append(normalize(gold))
            pred_norm.append(normalize(answer))

    em = sum(int(g==p) for g,p in zip(gold_norm, pred_norm)) / len(gold_norm)
    print(f"Zero-shot GPT-4o EM on 50: {em*100:.2f}%")
    print(f"Predictions saved to: {OUT_PATH}")

if __name__ == "__main__":
    main()
