"""LoRA fine-tuning of the scorer. Run on a free GPU (Colab or Kaggle).

    pip install -r requirements.txt
    python train.py

Writes output/adapter, output/merged and training_log.json (the measured losses).
"""

import json
from datetime import UTC, datetime
from pathlib import Path

from datasets import load_dataset
from peft import LoraConfig
from transformers import AutoTokenizer
from trl import SFTConfig, SFTTrainer

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"
LOG_FILE = BASE_DIR / "training_log.json"

CONFIG = {
    # 1.5B parameters: inside the required 1B to 3B range.
    "base_model": "Qwen/Qwen2.5-1.5B-Instruct",
    "lora_r": 16,
    "lora_alpha": 32,
    "lora_dropout": 0.05,
    "learning_rate": 2e-4,
    "epochs": 3,
    "batch_size": 4,
    "gradient_accumulation_steps": 2,
    "max_seq_length": 2048,
}


def main() -> None:
    data = load_dataset("json", data_files=str(BASE_DIR / "data" / "train.jsonl"), split="train")
    # Validation comes from the training ideas. The hand-checked test set stays unseen.
    parts = data.select_columns(["messages"]).train_test_split(test_size=0.1, seed=42)

    tokenizer = AutoTokenizer.from_pretrained(CONFIG["base_model"])
    trainer = SFTTrainer(
        model=CONFIG["base_model"],
        tokenizer=tokenizer,
        train_dataset=parts["train"],
        eval_dataset=parts["test"],
        peft_config=LoraConfig(
            r=CONFIG["lora_r"],
            lora_alpha=CONFIG["lora_alpha"],
            lora_dropout=CONFIG["lora_dropout"],
            task_type="CAUSAL_LM",
        ),
        args=SFTConfig(
            output_dir=str(OUTPUT_DIR / "checkpoints"),
            num_train_epochs=CONFIG["epochs"],
            per_device_train_batch_size=CONFIG["batch_size"],
            gradient_accumulation_steps=CONFIG["gradient_accumulation_steps"],
            learning_rate=CONFIG["learning_rate"],
            max_seq_length=CONFIG["max_seq_length"],
            logging_strategy="epoch",
            eval_strategy="epoch",
            save_strategy="no",
            report_to="none",
        ),
    )
    trainer.train()

    trainer.save_model(str(OUTPUT_DIR / "adapter"))
    merged = trainer.model.merge_and_unload()
    merged.save_pretrained(OUTPUT_DIR / "merged")
    tokenizer.save_pretrained(OUTPUT_DIR / "merged")

    LOG_FILE.write_text(
        json.dumps(
            {
                "completed_at": datetime.now(UTC).isoformat(),
                "config": CONFIG,
                "train_samples": len(parts["train"]),
                "validation_samples": len(parts["test"]),
                "log_history": trainer.state.log_history,
            },
            indent=2,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
