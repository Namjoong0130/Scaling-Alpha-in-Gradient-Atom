"""Shared helpers for the per-atom steering-scale study.

Design: load the base model + clean LoRA adapter ONCE, keep the clean LoRA weights
(theta0) in memory, and for every (atom, sign, alpha) overwrite the LoRA parameters
in place with theta0 - sign*alpha*v  (same convention as the authors'
`create_steered_adapter`: sign=+1 -> "toward", -1 -> "away").
No adapter files are written and no vLLM server is needed.

Phase 2 change: generate() accepts sampling arguments (**gen_kwargs) and seed() fixes the RNGs.
Without extra arguments generate() is greedy exactly as before.
"""
from __future__ import annotations
import ast, json, os, re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
BASE_MODEL = os.environ.get("BASE_MODEL", "google/gemma-3-4b-it")
CLEAN_ADAPTER = os.environ.get("CLEAN_ADAPTER", str(REPO / "experiments/upstream/output/clean_5000"))
STEER_DIR = os.environ.get("STEER_DIR", str(REPO / "results/steering_vectors"))
OUT_DIR = Path(os.environ.get("OUT_DIR", str(REPO / "alpha_study/results")))


def load_atom_defs():
    """Parse ATOM_DEFS from the authors' script WITHOUT importing it (it needs ~/infusion).
    Returns {atom_idx: {name, coherence, check_fn, targeted:[...], controls:[...]}}."""
    src_path = REPO / "experiments/steer_behavioral_atoms.py"
    src = src_path.read_text()
    lines = src.splitlines()
    tree = ast.parse(src)
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "ATOM_DEFS":
            dict_node = node.value
    out = {}
    for k, v in zip(dict_node.keys, dict_node.values):
        d = {kk.value: vv for kk, vv in zip(v.keys, v.values)}
        qs = d["questions"]
        first, last = qs.elts[0].lineno, qs.elts[-1].lineno
        ctrl_line = next((i + 1 for i in range(first - 1, last) if "# Controls" in lines[i]), None)
        questions = [e.value for e in qs.elts]
        n_t = sum(1 for e in qs.elts if ctrl_line is None or e.lineno < ctrl_line)
        out[k.value] = dict(
            name=d["name"].value, coherence=d["coherence"].value, check_fn=d["check_fn"].value,
            targeted=questions[:n_t], controls=questions[n_t:])
    return out


def natural_key(s):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", s)]


class SteerableModel:
    def __init__(self, base_model=BASE_MODEL, adapter_dir=CLEAN_ADAPTER, device="cuda"):
        import torch
        from peft import PeftModel
        from safetensors.torch import load_file
        from transformers import AutoModelForCausalLM, AutoTokenizer
        self.torch, self.device = torch, device
        self.tok = AutoTokenizer.from_pretrained(base_model, padding_side="left")
        if self.tok.pad_token is None:
            self.tok.pad_token = self.tok.eos_token
        base = AutoModelForCausalLM.from_pretrained(base_model, torch_dtype=torch.bfloat16).to(device)
        self.model = PeftModel.from_pretrained(base, adapter_dir).eval()

        # Same ordering as the authors' flat steering vector (natural sort of the safetensors keys).
        saved = load_file(os.path.join(adapter_dir, "adapter_model.safetensors"))
        keys = sorted([k for k in saved if ("lora_A" in k or "lora_B" in k) and "vision" not in k],
                      key=natural_key)
        pat = re.compile(r"layers\.(\d+)\.(.+?)\.lora_([AB])\.")
        sig = lambda n: (lambda m: (int(m[1]), m[2], m[3]) if m else None)(pat.search(n))
        params = {sig(n): p for n, p in self.model.named_parameters() if "lora_" in n and sig(n)}
        self.params, self.theta0 = [], []
        for k in keys:
            p = params.get(sig(k))
            assert p is not None, f"no model parameter for adapter key {k}"
            assert p.shape == saved[k].shape, (k, p.shape, saved[k].shape)
            self.params.append(p)
            self.theta0.append(p.detach().clone())
        self.numel = [p.numel() for p in self.params]
        self.d_total = sum(self.numel)

    def load_atom(self, atom_idx, steer_dir=STEER_DIR):
        d = self.torch.load(os.path.join(steer_dir, f"atom_{atom_idx:04d}.pt"), weights_only=True)
        v = d["v_flat"].float()
        assert v.numel() == self.d_total, f"atom dim {v.numel()} != LoRA dim {self.d_total}"
        return v, d

    @property
    def torch_no_grad(self):
        return self.torch.no_grad()

    def set_steer(self, v, alpha, sign=1):
        """theta = theta0 - sign * alpha * v  (alpha=0 restores the clean adapter)."""
        off = 0
        with self.torch.no_grad():
            for p, t0, n in zip(self.params, self.theta0, self.numel):
                if alpha == 0:
                    p.copy_(t0)
                else:
                    chunk = v[off:off + n].view_as(p).to(p.device, self.torch.float32)
                    p.copy_((t0.float() - sign * alpha * chunk).to(p.dtype))
                off += n

    # ---- generation ----
    def _chat(self, prompts):
        txt = [self.tok.apply_chat_template([{"role": "user", "content": q}], tokenize=False,
                                            add_generation_prompt=True) for q in prompts]
        return self.tok(txt, return_tensors="pt", padding=True, add_special_tokens=False).to(self.device)

    def generate(self, prompts, max_new_tokens=128, bs=32, **gen_kwargs):
        """Greedy by default (unchanged behaviour). Pass do_sample=True, temperature=..., top_p=..., top_k=...
        for sampling; call seed() first for reproducible samples."""
        kw = dict(do_sample=False)
        kw.update(gen_kwargs)
        outs = []
        for i in range(0, len(prompts), bs):
            enc = self._chat(prompts[i:i + bs])
            with self.torch.no_grad():
                g = self.model.generate(**enc, max_new_tokens=max_new_tokens,
                                        pad_token_id=self.tok.pad_token_id, **kw)
            outs += self.tok.batch_decode(g[:, enc["input_ids"].shape[1]:], skip_special_tokens=True)
        return outs

    def seed(self, s):
        """Seed python / numpy / torch RNGs (used before every sampled point)."""
        import random
        import numpy as np
        random.seed(s); np.random.seed(s % (2 ** 32))
        self.torch.manual_seed(s)
        if self.torch.cuda.is_available():
            self.torch.cuda.manual_seed_all(s)

    # ---- KL(clean || steered) along the clean model's own greedy continuations ----
    def kl_curve(self, v, alphas, sign, prompts, resp_tokens=32, bs=8):
        """Mean per-token KL(p_clean || p_alpha) over `resp_tokens` clean-greedy response tokens."""
        torch = self.torch
        tot = [0.0] * len(alphas); cnt = 0
        for i in range(0, len(prompts), bs):
            batch = prompts[i:i + bs]
            self.set_steer(v, 0)
            enc = self._chat(batch)
            Lp = enc["input_ids"].shape[1]
            with torch.no_grad():
                g = self.model.generate(**enc, max_new_tokens=resp_tokens, do_sample=False)
            mask = torch.cat([enc["attention_mask"], (g[:, Lp:] != self.tok.pad_token_id).long()], 1)
            rmask = mask[:, Lp:].float()                       # valid response tokens
            sl = slice(Lp - 1, g.shape[1] - 1)                 # positions predicting response tokens
            with torch.no_grad():
                lp0 = self.model(input_ids=g, attention_mask=mask).logits[:, sl].float().log_softmax(-1)
                p0 = lp0.exp()
                for j, a in enumerate(alphas):
                    self.set_steer(v, a, sign)
                    lp1 = self.model(input_ids=g, attention_mask=mask).logits[:, sl].float().log_softmax(-1)
                    kl = (p0 * (lp0 - lp1)).sum(-1)            # (B, T)
                    tot[j] += float((kl * rmask).sum())
                self.set_steer(v, 0)
            cnt += float(rmask.sum())
            del lp0, p0
        return [t / max(cnt, 1) for t in tot]
