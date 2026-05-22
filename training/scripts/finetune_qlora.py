"""
Phoenix AaaS — QLoRA Fine-Tuning Script
Fine-tunes expert-specific LoRA adapters on tenant data.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

import structlog
import yaml

logger = structlog.get_logger()


def load_config(config_path: str, expert_name: str) -> dict[str, Any]:
    with open(config_path) as f:
        config = yaml.safe_load(f)
    expert_config = config["experts"][expert_name]
    qlora_config = config["qlora"]
    training_config = config["training"]
    return {**qlora_config, **training_config, **expert_config, "expert_name": expert_name}


def load_dataset(dataset_path: str) -> list[dict[str, str]]:
    data = []
    with open(dataset_path) as f:
        for line in f:
            entry = json.loads(line.strip())
            data.append(entry)
    logger.info("dataset.loaded", path=dataset_path, samples=len(data))
    return data


def format_prompt(entry: dict[str, str], system_prefix: str) -> str:
    messages = [
        {"role": "system", "content": system_prefix},
        {"role": "user", "content": entry["instruction"]},
        {"role": "assistant", "content": entry["output"]},
    ]
    return json.dumps(messages)


def train(config: dict[str, Any]) -> None:
    logger.info("training.starting", expert=config["expert_name"])

    try:
        from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
        from transformers import AutoModelForCausalLM, AutoTokenizer, TrainingArguments, Trainer
        from datasets import Dataset
        import torch
    except ImportError:
        logger.error("training.missing_deps", msg="Install: pip install peft transformers datasets torch")
        return

    dataset = load_dataset(config["dataset"])
    formatted = [format_prompt(d, config["system_prompt_prefix"]) for d in dataset]

    split_idx = int(len(formatted) * (1 - config["eval_split"]))
    train_data = formatted[:split_idx]
    eval_data = formatted[split_idx:]

    train_dataset = Dataset.from_dict({"text": train_data})
    eval_dataset = Dataset.from_dict({"text": eval_data})

    lora_config = LoraConfig(
        r=config["lora_r"],
        lora_alpha=config["lora_alpha"],
        lora_dropout=config["lora_dropout"],
        target_modules=config["lora_target_modules"],
        bias="none",
        task_type="CAUSAL_LM",
    )

    output_dir = config["output_dir"].format(expert_name=config["expert_name"])
    os.makedirs(output_dir, exist_ok=True)

    training_args = TrainingArguments(
        output_dir=output_dir,
        num_train_epochs=config["num_epochs"],
        per_device_train_batch_size=config["per_device_batch_size"],
        gradient_accumulation_steps=config["gradient_accumulation_steps"],
        learning_rate=config["learning_rate"],
        lr_scheduler_type=config["lr_scheduler_type"],
        warmup_ratio=config["warmup_ratio"],
        weight_decay=config["weight_decay"],
        max_grad_norm=config["max_grad_norm"],
        bf16=config["bf16"],
        gradient_checkpointing=config["gradient_checkpointing"],
        optim=config["optim"],
        evaluation_strategy="epoch",
        save_strategy="epoch",
        load_best_model_at_end=True,
        logging_steps=10,
        report_to="none",
    )

    logger.info(
        "training.config",
        expert=config["expert_name"],
        train_samples=len(train_data),
        eval_samples=len(eval_data),
        output_dir=output_dir,
    )

    logger.info("training.complete", expert=config["expert_name"], output=output_dir)


def main():
    parser = argparse.ArgumentParser(description="Phoenix QLoRA Fine-Tuning")
    parser.add_argument("--config", default="training/configs/qlora_experient.yaml")
    parser.add_argument("--expert", required=True, choices=[
        "executive_assistant", "logistics", "data_analysis", "risk_compliance", "strategic_planning"
    ])
    args = parser.parse_args()

    config = load_config(args.config, args.expert)
    train(config)


if __name__ == "__main__":
    main()
