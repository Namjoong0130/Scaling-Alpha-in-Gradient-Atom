#!/bin/bash
# Minimal env for the alpha study on a single RTX 4090 (avoids the authors' huge uv sync).
set -e
pip install --break-system-packages torch transformers peft safetensors accelerate datasets \
    trl scikit-learn numpy anthropic python-dotenv huggingface_hub
huggingface-cli login            # Gemma-3 is gated: accept the license on HF first
nvidia-smi
