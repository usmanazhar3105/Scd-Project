"""LoRA fine-tuning of the scorer. Run on a free GPU (Colab or Kaggle).

    pip install -r requirements.txt
    python train.py

Writes output/adapter (with its checkpoint), output/merged and training_log.json.

The settings below are the ones used for the adapter in output/adapter (run of
2026-12-01). They were read back from that run's training_args.bin and
trainer_state.json, so running this again reproduces the same setup.
"""

import json
from datetime import UTC, datetime
from pathlib import Path

from datasets import load_dataset
from peft import LoraConfig
from transformers import AutoTokenizer
from trl import SFTConfig, SFTTrainer

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "output"
LOG_FILE = BASE_DIR / "training_log.json"

CONFIG = {
    # About 3.8B parameters. This is above the 1B to 3B range; the report says so.
    "base_model": "unsloth/Phi-3-mini-4k-instruct",
    "lora_r": 16,
    "lora_alpha": 32,
    "lora_dropout": 0.05,
    "target_modules": ["q_proj", "k_proj", "v_proj", "o_proj"],
    "learning_rate": 2e-4,
    "lr_scheduler_type": "linear",
    "warmup_steps": 0,
    "weight_decay": 0.0,
    "epochs": 3,
    "batch_size": 4,
    "eval_batch_size": 8,
    "gradient_accumulation_steps": 2,
    "gradient_checkpointing": True,
    "max_length": 1024,
    "logging_steps": 10,
    "seed": 42,
}


def main() -> None:
    # All of train.jsonl is used for training. test.jsonl is the validation set:
    # its loss is reported each epoch, but it is never trained on and no
    # checkpoint is chosen by it.
    data = load_dataset(
        "json",
        data_files={"train": str(DATA_DIR / "train.jsonl"), "test": str(DATA_DIR / "test.jsonl")},
    )
    train_set = data["train"].select_columns(["messages"])
    eval_set = data["test"].select_columns(["messages"])

    tokenizer = AutoTokenizer.from_pretrained(CONFIG["base_model"])
    trainer = SFTTrainer(
        model=CONFIG["base_model"],
        processing_class=tokenizer,
        train_dataset=train_set,
        eval_dataset=eval_set,
        peft_config=LoraConfig(
            r=CONFIG["lora_r"],
            lora_alpha=CONFIG["lora_alpha"],
            lora_dropout=CONFIG["lora_dropout"],
            target_modules=CONFIG["target_modules"],
            task_type="CAUSAL_LM",
        ),
        args=SFTConfig(
            output_dir=str(OUTPUT_DIR / "adapter"),
            num_train_epochs=CONFIG["epochs"],
            per_device_train_batch_size=CONFIG["batch_size"],
            per_device_eval_batch_size=CONFIG["eval_batch_size"],
            gradient_accumulation_steps=CONFIG["gradient_accumulation_steps"],
            gradient_checkpointing=CONFIG["gradient_checkpointing"],
            learning_rate=CONFIG["learning_rate"],
            lr_scheduler_type=CONFIG["lr_scheduler_type"],
            warmup_steps=CONFIG["warmup_steps"],
            weight_decay=CONFIG["weight_decay"],
            max_length=CONFIG["max_length"],
            logging_steps=CONFIG["logging_steps"],
            eval_strategy="epoch",
            save_strategy="epoch",
            save_total_limit=1,
            seed=CONFIG["seed"],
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
                "train_samples": len(train_set),
                "validation_samples": len(eval_set),
                "global_step": trainer.state.global_step,
                "log_history": trainer.state.log_history,
            },
            indent=2,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
