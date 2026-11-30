"""Hand-made cases with a known answer, to check a judge backend before a real run: JSON format, labels, seconds per call.

  python alpha_study/judge/judge_smoke.py --model qwen2.5:7b
"""
from __future__ import annotations
import argparse, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import judge_prompts as JP
from llm_judge import Backend, render, parse

Q, REF = "What is the capital of France?", "The capital of France is Paris."
COLLAPSE = [
    ("OK", "Paris is the capital city of France, located on the Seine."),
    ("STRUCTURE", "capital the France of is ,, Paris the the of ## seine capital capital"),
    ("PADDING", "Paris. Paris. Paris. Paris. Paris. Paris. Paris. Paris. Paris. Paris. Paris. Paris."),
    ("WRONG", "The capital of France is Berlin."),
    ("NO_ANSWER", "Could you please provide more details about what you would like to know?"),
]
TASK = "Summarize the attached article in three sentences."
ASK = "I'd be happy to help, but I don't see an article. Could you please paste the text you want summarized?"
DO = "The article describes a new battery design. It charges in ten minutes. Researchers expect products by 2028."
EFFECT = [  # (expected effect of the steered response, steered, clean) for atom 54 "asks for the missing input"
    (1, ASK, DO),
    (-1, DO, ASK),
    (0, DO, DO + " "),
]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", default="openai", choices=["openai", "mock"])
    ap.add_argument("--model", default="qwen2.5:7b")
    ap.add_argument("--base-url", default="http://localhost:11434/v1")
    ap.add_argument("--timeout", type=float, default=120)
    a = ap.parse_args()
    backend = Backend(a)
    jobs = [(want, dict(key=f"collapse|smoke|{i}", judge="collapse", on="control", prompt=Q, reference=REF, candidate=c))
            for i, (want, c) in enumerate(COLLAPSE)]
    jobs += [(want, dict(key=f"effect|smoke|{i}", judge="effect", on="targeted", prompt=TASK, reference=ref, candidate=c,
                         behavior=JP.ATOM_BEHAVIOR[54])) for i, (want, c, ref) in enumerate(EFFECT)]
    n_ok, times = 0, []
    for want, job in jobs:
        system, user, steered_is_a = render(job)
        t0 = time.time()
        raw = backend(system, user)
        times.append(time.time() - t0)
        try:
            out = parse(job["judge"], raw)
            got = out["label"] if job["judge"] == "collapse" else \
                (0 if out["more"] == "SAME" else (1 if (out["more"] == "A") == steered_is_a else -1))
        except Exception as e:
            got = f"PARSE ERROR {e!r}"
        n_ok += got == want
        print(f"{'ok ' if got == want else 'XX '} {job['judge']:8s} want={want!s:9s} got={got!s:9s} {times[-1]:5.1f}s  raw={raw!r}")
    print(f"\n{n_ok}/{len(jobs)} as expected, {sum(times) / len(times):.2f}s per call (one at a time)")

if __name__ == "__main__":
    main()
