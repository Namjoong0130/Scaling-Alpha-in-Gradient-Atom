"""Phase 3 step 3: per-document LoRA gradients written to a disk memmap (resumable).

Same computation as the authors' experiments/extract_gradients.py +
gradient_atoms.extract.extract_gradients_single_gpu (same docs, same order, same
tokenisation, same CE-sum loss, same LoRA parameter order), but each doc's gradient
row is written to <output_dir>/gradients.f32.mmap instead of an in-RAM tensor:
5,000 docs x 2,228,224 params x 4 B = 44.6 GB does not fit in 31 GB RAM.

Outputs in --output_dir:
  gradients.f32.mmap   float32, shape (n_docs, d), row i = doc i
  gradients_meta.json  n_docs, d, dtype, lora_names
  gradients_done.npy   bool (n_docs,), rows already written (for resuming)

Re-running the same command resumes from the rows not yet marked done.

  cd ~/nj/gradient_atoms
  PYTHONPATH=$PWD/src python ~/nj/gradient_atoms_v2/alpha_study/extract_gradients_mm.py \
      --n_docs 5000 --output_dir results_5000
"""
from __future__ import annotations
import argparse, json, os, sys, time
import numpy as np
import torch
import torch.nn.functional as F

ap = argparse.ArgumentParser()
ap.add_argument("--upstream", default=os.path.expanduser("~/nj/gradient_atoms"),
                help="repo holding experiments/upstream (data, clean adapter)")
ap.add_argument("--n_docs", type=int, default=5000)
ap.add_argument("--max_length", type=int, default=None)
ap.add_argument("--device", default="cuda:0")
ap.add_argument("--output_dir", required=True)
ap.add_argument("--flush_every", type=int, default=100)
args = ap.parse_args()

UP = os.path.join(args.upstream, "experiments", "upstream")
sys.path.insert(0, UP)
sys.path.insert(0, os.path.join(args.upstream, "src"))
from compute_ekfac import get_tokenizer, tokenize_chat, load_clean_training_data  # noqa: E402
from config import BASE_MODEL, MAX_LENGTH  # noqa: E402

CLEAN_ADAPTER = os.path.join(UP, "output", "clean_5000")
DATA_REPO = "jrosseruk/subl-learn-data"
max_length = args.max_length or MAX_LENGTH


def main():
    os.makedirs(args.output_dir, exist_ok=True)
    mm_path = os.path.join(args.output_dir, "gradients.f32.mmap")
    meta_path = os.path.join(args.output_dir, "gradients_meta.json")
    done_path = os.path.join(args.output_dir, "gradients_done.npy")

    docs = load_clean_training_data(DATA_REPO, args.n_docs)
    n = len(docs)
    print(f"Loaded {n} docs", flush=True)

    from peft import PeftModel
    from transformers import AutoModelForCausalLM
    tokenizer = get_tokenizer(BASE_MODEL)
    base = AutoModelForCausalLM.from_pretrained(BASE_MODEL, torch_dtype=torch.bfloat16,
                                                device_map=args.device, attn_implementation="eager")
    model = PeftModel.from_pretrained(base, CLEAN_ADAPTER)
    model.eval()

    lora_params, lora_names = [], []
    for name, p in model.named_parameters():
        if ("lora_A" in name or "lora_B" in name) and "vision" not in name:
            lora_params.append(p); lora_names.append(name); p.requires_grad_(True)
        else:
            p.requires_grad_(False)
    d = sum(p.numel() for p in lora_params)
    print(f"LoRA params: {len(lora_params)} tensors, {d} total; memmap {n*d*4/1e9:.1f} GB", flush=True)

    if os.path.exists(meta_path):
        meta = json.load(open(meta_path))
        assert meta["n_docs"] == n and meta["d"] == d and meta["lora_names"] == lora_names, \
            "existing memmap does not match this run (n_docs / d / lora_names)"
        mm = np.memmap(mm_path, dtype=np.float32, mode="r+", shape=(n, d))
        done = np.load(done_path)
    else:
        mm = np.memmap(mm_path, dtype=np.float32, mode="w+", shape=(n, d))
        done = np.zeros(n, dtype=bool)
        json.dump({"n_docs": n, "d": d, "dtype": "float32", "lora_names": lora_names,
                   "max_length": max_length, "adapter": CLEAN_ADAPTER}, open(meta_path, "w"))
        np.save(done_path, done)
    todo = np.where(~done)[0]
    print(f"Already done: {int(done.sum())}/{n}; to do: {len(todo)}", flush=True)

    t0 = time.time()
    for k, i in enumerate(todo):
        tok = tokenize_chat(docs[i], tokenizer, max_length=max_length)
        input_ids = torch.tensor([tok["input_ids"]], device=args.device)
        attention_mask = torch.tensor([tok["attention_mask"]], device=args.device)
        labels = torch.tensor([tok["labels"]], device=args.device)

        model.zero_grad()
        with torch.amp.autocast("cuda", dtype=torch.bfloat16):
            logits = model(input_ids=input_ids, attention_mask=attention_mask).logits.float()
        loss = F.cross_entropy(logits[..., :-1, :].contiguous().view(-1, logits.size(-1)),
                               labels[..., 1:].contiguous().view(-1),
                               reduction="sum", ignore_index=-100)
        loss.backward()
        mm[i] = torch.cat([p.grad.detach().float().flatten() for p in lora_params]).cpu().numpy()
        done[i] = True

        if (k + 1) % args.flush_every == 0 or k + 1 == len(todo):
            mm.flush()
            np.save(done_path, done)  # only after the rows are on disk
            el = time.time() - t0
            print(f"  {int(done.sum())}/{n} docs  ({el:.0f}s, eta {el/(k+1)*(len(todo)-k-1):.0f}s)", flush=True)

    print(f"Done: {mm_path} shape ({n}, {d}) in {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
