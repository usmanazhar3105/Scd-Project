"""Compare models on the hand-checked test examples.

Each model is an OpenAI-compatible endpoint (Ollama, llama.cpp or a hosted one):

    python evaluate.py --model base=http://localhost:11434,qwen2.5:1.5b \
                       --model tuned=http://localhost:11434,scorer-lora

Set the API key for a hosted endpoint in EVAL_API_KEY. Cost uses the --price values.
"""

import argparse
import json
import os
import re
import time
import urllib.request
from pathlib import Path

TEST_PATH = Path(__file__).resolve().parent / "data" / "test.jsonl"


def chat(url: str, model: str, messages: list[dict]) -> tuple[str, dict]:
    headers = {"Content-Type": "application/json"}
    if os.getenv("EVAL_API_KEY") and url.startswith("https://"):
        headers["Authorization"] = f"Bearer {os.environ['EVAL_API_KEY']}"
    body = {"model": model, "messages": messages, "temperature": 0, "max_tokens": 400}
    request = urllib.request.Request(
        f"{url.rstrip('/')}/v1/chat/completions", data=json.dumps(body).encode(), headers=headers
    )
    with urllib.request.urlopen(request, timeout=300) as response:
        data = json.load(response)
    return data["choices"][0]["message"]["content"], data.get("usage", {})


def parse(text: str) -> dict | None:
    match = re.search(r"\{.*\}", text, re.DOTALL)
    try:
        data = json.loads(match.group(0)) if match else None
        float(data["score"])
        return data
    except (ValueError, TypeError, KeyError):
        return None


def measure(examples: list[dict], ask) -> dict:
    """ask(messages) -> (text, usage). Returns the numbers for one table row."""
    errors, valid, real, cited, latency, tokens_in, tokens_out = [], 0, 0, 0, 0.0, 0, 0
    for example in examples:
        *prompt, answer = example["messages"]
        human = json.loads(answer["content"])
        start = time.perf_counter()
        text, usage = ask(prompt)
        latency += time.perf_counter() - start
        tokens_in += usage.get("prompt_tokens", 0)
        tokens_out += usage.get("completion_tokens", 0)
        reply = parse(text)
        if reply is None:
            continue
        valid += 1
        errors.append(abs(float(reply["score"]) - float(human["score"])))
        ids = reply.get("evidence_ids") or []
        cited += len(ids)
        real += sum(f"[{i}]" in prompt[-1]["content"] for i in ids)
    n = len(examples)
    return {
        "examples": n,
        "mae": round(sum(errors) / len(errors), 3) if errors else None,
        # An invalid reply counts as not within 1 point.
        "within_1_point": round(sum(e <= 1 for e in errors) / n, 3),
        "valid_json_rate": round(valid / n, 3),
        "real_evidence_id_share": round(real / cited, 3) if cited else None,
        "latency_s": round(latency / n, 2),
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", action="append", required=True, help="name=url,model")
    parser.add_argument("--price", action="append", default=[], help="name=usd_in,usd_out per million tokens")
    args = parser.parse_args()
    prices = {k: [float(x) for x in v.split(",")] for k, v in (p.split("=", 1) for p in args.price)}
    examples = [json.loads(line) for line in TEST_PATH.read_text(encoding="utf-8").splitlines() if line]
    if not examples or not all(e.get("checked") for e in examples):
        raise SystemExit("data/test.jsonl must hold hand-checked examples only. See prepare_data.py.")

    for spec in args.model:
        name, rest = spec.split("=", 1)
        url, model = rest.split(",", 1)
        row = measure(examples, lambda m, u=url, mo=model: chat(u, mo, m))
        usd_in, usd_out = prices.get(name, (0.0, 0.0))
        row["usd_per_score"] = round(
            (row["tokens_in"] * usd_in + row["tokens_out"] * usd_out) / 1e6 / row["examples"], 6
        )
        print(name, json.dumps(row))


if __name__ == "__main__":
    main()
