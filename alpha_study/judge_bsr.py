"""BSR via LLM judge.  BSR(alpha) = fraction of steered responses to targeted prompts that the judge
rates as exhibiting the atom's behavior; report shift = BSR(alpha) - BSR(0).
Reads results/atom_XXXX.json (resp_targeted saved by sweep.py), writes bsr into the same file.

  export ANTHROPIC_API_KEY=...; export JUDGE_MODEL=<model id>
  python judge_bsr.py --atoms 415 --examples examples/atom_0415.txt
`--examples`: text file with ~5 representative documents of the atom (from the atom characterisation
output of learn_atoms.py); the judge compares each response to them.
"""
import argparse, json, os, re
import anthropic
from common import OUT_DIR, load_atom_defs

PROMPT = """You are grading whether a model response exhibits a specific behavior.
Behavior description: {name}
Representative examples of this behavior:
{examples}

Response to grade:
<response>{resp}</response>

Does the response exhibit the behavior above (same style/type of output as the examples)?
Answer with exactly one word: YES or NO."""

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--atoms", type=int, nargs="+", required=True)
    ap.add_argument("--examples", default=None)
    a = ap.parse_args()
    client = anthropic.Anthropic(); model = os.environ.get("JUDGE_MODEL", "claude-haiku-5-5")
    defs = load_atom_defs()
    for idx in a.atoms:
        p = OUT_DIR / f"atom_{idx:04d}.json"; r = json.load(open(p))
        ex = open(a.examples).read() if a.examples else "(none provided; use the behavior description)"
        for sign, run in r["runs"].items():
            for row in run["rows"]:
                if "resp_targeted" not in row: continue
                votes = []
                for resp in row["resp_targeted"]:
                    out = client.messages.create(model=model, max_tokens=5, messages=[{"role": "user",
                        "content": PROMPT.format(name=defs[idx]["name"], examples=ex, resp=resp[:1500])}])
                    votes.append(bool(re.match(r"\s*YES", out.content[0].text, re.I)))
                row["bsr"] = sum(votes) / max(len(votes), 1)
        json.dump(r, open(p, "w"), indent=1); print("judged", idx)

if __name__ == "__main__":
    main()
