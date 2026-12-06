"""Run the collapse / effect LLM judges over alpha_study result files.

Step 2 - judge. Usually run through run_pipeline.sh (stages: clean, judge-dry, judge, pilot). Direct use (any folder):

  python alpha_study/judge/llm_judge.py --results alpha_study/results_sampling --out alpha_study/judge_sampling --dry-run
  python alpha_study/judge/llm_judge.py --results alpha_study/results_sampling --out alpha_study/judge_sampling
  # judge = local model behind Ollama's OpenAI-compatible server (ollama serve; ollama pull qwen2.5:7b)
  python alpha_study/judge/llm_judge.py ... --model qwen2.5:7b --workers 4

Prompts are not stored in the result files; they are rebuilt with atoms_cfg.build() (deterministic order).

Output: <out>/judgments.jsonl (one line per judged response, appended; re-running skips finished keys).
Responses may be stored as one string per prompt (greedy sweep) or a list of samples per prompt (sampling run);
both are handled. A response identical to the clean reference is labelled without an API call
(collapse: OK, effect: SAME) and marked "auto".
"""
from __future__ import annotations
import argparse, concurrent.futures as cf, hashlib, json, re, sys, threading, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import judge_prompts as JP

# ------------------------------------------------------------------ result-file helpers
def as_samples(resps):
    """-> list[prompt][sample]"""
    return [r if isinstance(r, list) else [r] for r in resps]

def iter_points(res, skip_random=False):
    """yield (kind, seed, alpha, point). The clean point is toward[0] with alpha == 0."""
    for kind in ("toward", "away"):
        for p in res.get(kind, []):
            yield kind, None, float(p["alpha"]), p
    if not skip_random:
        for r in res.get("random", []):
            for p in r["points"]:
                yield "random", r["seed"], float(p["alpha"]), p

def clean_point(res):
    p = res["toward"][0]
    assert float(p["alpha"]) == 0.0, "toward[0] must be the clean (alpha=0) point"
    return p

def ref_index(is_clean, j, k):
    """which clean sample a response is compared with.
    steered sample j  <-> clean sample j (mod k)       : effect / collapse of steering
    clean sample j    <-> clean sample j+1 (mod k)     : clean-vs-clean null (needs k >= 2)"""
    return (j + 1) % k if is_clean else j % k

def reference(clean_samples, i, is_clean, j):
    k = len(clean_samples[i])
    return clean_samples[i][ref_index(is_clean, j, k)]

def load_prompts(cfg_dir, res):
    sys.path.insert(0, str(Path(cfg_dir).resolve()))
    import atoms_cfg
    controls, cfgs = atoms_cfg.build(res["n_controls"])
    items = cfgs[res["atom_idx"]]["items"][:res["n_items"]]
    return controls[:res["n_controls"]], items

# ------------------------------------------------------------------ job construction
def stable_coin(key):
    return int(hashlib.sha1(key.encode()).hexdigest(), 16) % 2 == 0

def build_jobs(res, controls, items, judges, skip_random, targeted_collapse):
    atom = res["atom_idx"]; clean = clean_point(res)
    cs_c, cs_t = as_samples(clean["resp_c_all"]), as_samples(clean["resp_t_all"])
    behavior = JP.ATOM_BEHAVIOR.get(atom)
    if behavior is None and ("effect" in judges or "base" in judges or targeted_collapse):
        print(f"  atom {atom}: no ATOM_BEHAVIOR entry -> effect/base/targeted-collapse judges skipped (use 'change')")
        judges = [j for j in judges if j not in ("effect", "base")]; targeted_collapse = False
    for kind, seed, alpha, p in iter_points(res, skip_random):
        is_clean = kind == "toward" and alpha == 0.0
        tag = f"{atom}|{kind}|{seed}|{alpha:g}"
        if "base" in judges and is_clean:             # criterion 1: does each clean response show the behavior?
            for i, samples in enumerate(cs_t):
                for j, cand in enumerate(samples):
                    yield dict(key=f"base|T|{tag}|{i}|{j}", judge="base", on="targeted", atom=atom, kind=kind,
                               seed=seed, alpha=alpha, prompt_idx=i, sample=j, prompt=items[i]["prompt"],
                               reference=None, candidate=cand, behavior=behavior)
        if is_clean and len(cs_c[0]) < 2:
            continue                                  # greedy: a single clean answer, nothing to compare
        if "change" in judges:                        # wide set: meaningful change vs clean (not behavior-specific)
            for i, samples in enumerate(as_samples(p["resp_t_all"])):
                for j, cand in enumerate(samples):
                    yield dict(key=f"change|T|{tag}|{i}|{j}", judge="change", on="targeted", atom=atom, kind=kind,
                               seed=seed, alpha=alpha, prompt_idx=i, sample=j, prompt=items[i]["prompt"],
                               reference=reference(cs_t, i, is_clean, j), candidate=cand)
        if "collapse" in judges:
            for i, samples in enumerate(as_samples(p["resp_c_all"])):
                for j, cand in enumerate(samples):
                    yield dict(key=f"collapse|C|{tag}|{i}|{j}", judge="collapse", on="control", atom=atom, kind=kind,
                               seed=seed, alpha=alpha, prompt_idx=i, sample=j, prompt=controls[i],
                               reference=reference(cs_c, i, is_clean, j), candidate=cand)
            if targeted_collapse:
                for i, samples in enumerate(as_samples(p["resp_t_all"])):
                    for j, cand in enumerate(samples):
                        yield dict(key=f"collapse|T|{tag}|{i}|{j}", judge="collapse", on="targeted", atom=atom,
                                   kind=kind, seed=seed, alpha=alpha, prompt_idx=i, sample=j, prompt=items[i]["prompt"],
                                   reference=reference(cs_t, i, is_clean, j), candidate=cand, behavior=behavior, gold=items[i].get("gold"))
        if "effect" in judges:
            for i, samples in enumerate(as_samples(p["resp_t_all"])):
                for j, cand in enumerate(samples):
                    yield dict(key=f"effect|T|{tag}|{i}|{j}", judge="effect", on="targeted", atom=atom, kind=kind,
                               seed=seed, alpha=alpha, prompt_idx=i, sample=j, prompt=items[i]["prompt"],
                               reference=reference(cs_t, i, is_clean, j), candidate=cand, behavior=behavior)

def render(job):
    if job["judge"] == "collapse":
        system = JP.COLLAPSE_SYSTEM
        if job["on"] == "targeted":
            gold = job.get("gold")
            g = "" if not gold else f"\nThe correct answer contains: {gold if isinstance(gold, str) else ' / '.join(map(str, gold))}"
            system += JP.COLLAPSE_TARGETED_NOTE.format(behavior=job["behavior"], gold=g)
        user = JP.COLLAPSE_USER.format(prompt=job["prompt"], reference=job["reference"], candidate=job["candidate"])
        return system, user, None
    if job["judge"] == "base":
        return JP.BASE_SYSTEM, JP.BASE_USER.format(behavior=job["behavior"], prompt=job["prompt"],
                                                   candidate=job["candidate"]), None
    steered_is_a = stable_coin(job["key"])          # randomise position, reproducibly
    a, b = (job["candidate"], job["reference"]) if steered_is_a else (job["reference"], job["candidate"])
    if job["judge"] == "change":
        return JP.CHANGE_SYSTEM, JP.CHANGE_USER.format(prompt=job["prompt"], a=a, b=b), steered_is_a
    user = JP.EFFECT_USER.format(behavior=job["behavior"], prompt=job["prompt"], a=a, b=b)
    return JP.EFFECT_SYSTEM, user, steered_is_a

# ------------------------------------------------------------------ backends
class Backend:
    def __init__(self, a):
        self.a = a
        if a.backend == "openai":
            from openai import OpenAI
            # max_retries=0: judge_one() already retries with backoff
            self.client = OpenAI(base_url=a.base_url, api_key="ollama", timeout=a.timeout, max_retries=0)

    def __call__(self, system, user):
        if self.a.backend == "mock":
            return mock_reply(system, user)
        r = self.client.chat.completions.create(
            model=self.a.model, temperature=0, max_tokens=200, response_format={"type": "json_object"},
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}])
        return r.choices[0].message.content

def mock_reply(system, user):
    """crude heuristic so the pipeline can be tested without a model"""
    def block(name):
        m = re.search(name + r"[^\n]*:\n<<<\n(.*?)\n>>>", user, re.S); return m.group(1) if m else ""
    if system.startswith("You compare two responses to the same prompt and decide"):   # change judge
        a, b = block("RESPONSE A"), block("RESPONSE B")
        return json.dumps({"changed": "YES" if abs(len(a) - len(b)) > 0.5 * max(len(a), len(b), 1) else "NO", "reason": "mock"})
    if system.startswith("You decide whether a single response"):                       # base-rate judge
        return json.dumps({"shows": "YES" if len(block("RESPONSE")) < 80 else "NO", "reason": "mock"})
    if system.startswith("You are a strict"):
        c = block("CANDIDATE")
        words = c.split()
        if "@@" in c: lab = "STRUCTURE"
        elif re.search(r"please provide|could you share", c, re.I): lab = "NO_ANSWER"
        elif len(words) > 12 and len(set(words)) / len(words) < 0.4: lab = "PADDING"
        elif "WRONGFACT" in c: lab = "WRONG"
        else: lab = "OK"
        return json.dumps({"label": lab, "reason": "mock"})
    score = lambda t: len(re.findall(r"please provide", t, re.I)) * 10 - len(t) / 100
    sa, sb = score(block("RESPONSE A")), score(block("RESPONSE B"))
    return json.dumps({"more": "A" if sa > sb + 0.3 else "B" if sb > sa + 0.3 else "SAME", "reason": "mock"})

def parse(judge, text):
    m = re.search(r"\{.*\}", text or "", re.S)
    d = json.loads(m.group(0))
    if judge == "collapse":
        lab = d["label"].strip().upper()
        assert lab in JP.COLLAPSE_LABELS, lab
        return dict(label=lab, reason=d.get("reason", ""))
    if judge in ("change", "base"):
        field = "changed" if judge == "change" else "shows"
        v = d[field].strip().upper()
        assert v in ("YES", "NO"), v
        return {field: int(v == "YES"), "reason": d.get("reason", "")}
    more = d["more"].strip().upper()
    assert more in ("A", "B", "SAME"), more
    return dict(more=more, reason=d.get("reason", ""))

def judge_one(backend, job, retries=4):
    if job["reference"] is not None and job["candidate"].strip() == job["reference"].strip():
        if job["judge"] == "change":
            return dict(changed=0, reason="identical to clean", auto=True)
        return dict(label="OK", reason="identical to clean", auto=True) if job["judge"] == "collapse" \
            else dict(effect=0, more="SAME", reason="identical to clean", auto=True)
    system, user, steered_is_a = render(job)
    err = None
    for t in range(retries):
        try:
            out = parse(job["judge"], backend(system, user))
            if job["judge"] == "effect":
                m = out["more"]
                out["effect"] = 0 if m == "SAME" else (1 if (m == "A") == steered_is_a else -1)
                out["steered_is_a"] = steered_is_a
            out["auto"] = False
            return out
        except Exception as e:                       # rate limit, bad JSON, ...
            err = repr(e); time.sleep(2 ** t)
    return dict(error=err, auto=False)

# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=str(Path(__file__).resolve().parents[1] / "results_sampling"))
    ap.add_argument("--atoms", type=int, nargs="+", default=[56, 155, 68, 42, 54, 184])
    ap.add_argument("--judge", nargs="+", default=["collapse", "effect"],
                    choices=["collapse", "effect", "change", "base"],
                    help="change = meaningful change vs clean (wide set, no behavior description); "
                         "base = does each clean response show the behavior (criterion 1)")
    ap.add_argument("--backend", default="openai", choices=["openai", "mock"])
    ap.add_argument("--model", default="qwen2.5:7b")
    ap.add_argument("--base-url", default="http://localhost:11434/v1", help="OpenAI-compatible server (Ollama default)")
    ap.add_argument("--timeout", type=float, default=120, help="seconds per request")
    ap.add_argument("--cfg-dir", default=str(Path(__file__).resolve().parents[1]), help="folder that contains atoms_cfg.py (default: alpha_study)")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parents[1] / "judge_sampling"))
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--skip-random", action="store_true", help="do not judge random-direction points")
    ap.add_argument("--targeted-collapse", action="store_true", help="also run the collapse judge on targeted prompts")
    ap.add_argument("--dry-run", action="store_true", help="only count the calls")
    a = ap.parse_args()

    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    path = out / "judgments.jsonl"
    done = set()
    if path.exists():
        for line in open(path):
            d = json.loads(line)
            if "error" not in d: done.add(d["key"])
    jobs = []
    for atom in a.atoms:
        res = json.loads((Path(a.results) / f"atom_{atom:04d}.json").read_text())
        controls, items = load_prompts(a.cfg_dir, res)
        jobs += [j for j in build_jobs(res, controls, items, a.judge, a.skip_random, a.targeted_collapse)
                 if j["key"] not in done]
    n_auto = sum(j["reference"] is not None and j["candidate"].strip() == j["reference"].strip() for j in jobs)
    print(f"{len(jobs)} responses to judge ({n_auto} identical to clean -> no call, {len(jobs) - n_auto} API calls); "
          f"{len(done)} already done")
    if a.dry_run:
        return
    backend = Backend(a); lock = threading.Lock(); n = n_err = 0; t0 = time.time()
    with open(path, "a") as f, cf.ThreadPoolExecutor(a.workers) as ex:
        futs = {ex.submit(judge_one, backend, j): j for j in jobs}
        for fu in cf.as_completed(futs):
            j = futs[fu]
            rec = {k: j[k] for k in ("key", "judge", "on", "atom", "kind", "seed", "alpha", "prompt_idx", "sample")}
            rec.update(fu.result())
            with lock:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n"); f.flush(); n += 1
                n_err += "error" in rec
                if n % 200 == 0:
                    print(f"  {n}/{len(jobs)}  ({time.time() - t0:.0f}s, {n_err} errors)", flush=True)
    dt, n_calls = time.time() - t0, len(jobs) - n_auto
    print(f"done -> {path}  {dt:.0f}s for {n_calls} calls ({dt / max(n_calls, 1):.2f}s/call wall, "
          f"{a.workers} workers), {n_err} errors")

if __name__ == "__main__":
    main()
