#!/bin/bash
# Environment for the alpha study on one GPU (replaces setup_4090.sh; avoids the authors' full uv sync).
#   bash alpha_study/setup_env.sh
set -e
cd "$(dirname "$0")/.."
python -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install torch transformers peft safetensors accelerate numpy scipy matplotlib google-genai python-dotenv huggingface_hub
pip install -e .                 # the gradient_atoms package (src/), needed only by make_vectors.py
huggingface-cli login            # Gemma-3 is gated: accept the license on huggingface.co first
nvidia-smi
echo "done. next time: source .venv/bin/activate"
