"""Merge output/adapter into its base model and write output/merged.

The training run of 2026-12-01 saved only the adapter. Run this once on Colab
(or any machine with about 16 GB of RAM), then convert output/merged to GGUF:

    pip install -r requirements.txt
    python merge.py
"""

import json
from pathlib import Path

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

BASE_DIR = Path(__file__).resolve().parent
ADAPTER_DIR = BASE_DIR / "output" / "adapter"
MERGED_DIR = BASE_DIR / "output" / "merged"


def main() -> None:
    base_name = json.loads((ADAPTER_DIR / "adapter_config.json").read_text())["base_model_name_or_path"]
    base = AutoModelForCausalLM.from_pretrained(
        base_name,
        torch_dtype=torch.float16,
        device_map="auto" if torch.cuda.is_available() else None,
        low_cpu_mem_usage=True,
    )
    merged = PeftModel.from_pretrained(base, str(ADAPTER_DIR)).merge_and_unload()
    merged.save_pretrained(MERGED_DIR)
    AutoTokenizer.from_pretrained(str(ADAPTER_DIR)).save_pretrained(MERGED_DIR)
    print(f"Merged {base_name} + adapter into {MERGED_DIR}")


if __name__ == "__main__":
    main()
