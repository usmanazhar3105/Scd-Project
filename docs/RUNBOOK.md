# Runbook

## Start locally

```bash
cp .env.example .env          # set SECRET_KEY and ANTHROPIC_API_KEY at least
docker compose up --build -d
```

UI: http://localhost:3000. API: http://localhost:8000. AgentOps dashboard: http://localhost:8002/dashboard.

## Load the knowledge base

```bash
# From the stored snapshot (1875 real items, no network needed)
docker compose run --rm -v "$PWD/jobs/ingestion/data:/data" ingestion --queue-limit 0 --from-snapshot /data/snapshot.jsonl
# Or fetch again from the official APIs through the tool layer
docker compose run --rm ingestion --queue-limit 0 --collect
```

A second run adds nothing, because cards are unique by URL. Reddit needs `REDDIT_CLIENT_ID` and `REDDIT_CLIENT_SECRET`.

## Kubernetes

```bash
kubectl apply -f k8s/namespace.yaml
kubectl apply -f /path/outside/the/repo/secret.yaml   # from k8s/secret.example.yaml
kubectl apply -k .
kubectl get pods -n idea-validator
```

The cluster needs an nginx ingress controller, a network plugin that enforces NetworkPolicy and a metrics server for the autoscaler.

Roll back a bad release:

```bash
kubectl rollout undo deployment/gateway -n idea-validator
```

Replace the requests and limits in `k8s/deployments.yaml` with values from `kubectl top pods -n idea-validator`.

## Fine-tuned model

1. Build the dataset: see `jobs/finetune/prepare_data.py`.
2. Train on Colab or Kaggle: `python jobs/finetune/train.py`. The current adapter (Phi-3-mini, run of 2026-12-01) is in `jobs/finetune/output/adapter`; it was saved without a merged model, so run `python jobs/finetune/merge.py` once to write `output/merged`. `jobs/finetune/colab.ipynb` does the merge, the GGUF conversion (steps 3) and the evaluation on a free Colab T4: put `adapter.zip` in `MyDrive/scd/` and run all.
3. Convert `output/merged` to GGUF with the llama.cpp converter. Do not commit the weights.
4. Import it into the model server:

```bash
pod=$(kubectl get pod -n idea-validator -l app=model-server -o name | cut -d/ -f2)
kubectl cp scorer.gguf idea-validator/$pod:/models/scorer.gguf
kubectl exec -n idea-validator $pod -- sh -c 'printf "FROM /models/scorer.gguf\n" > /models/Modelfile && ollama create scorer-lora@v1 -f /models/Modelfile'
```

Ollama may refuse `@` in a model name. Then use `scorer-lora:v1` here and in `SCORER_MODEL_NAME`.

5. Set `SCORER_MODEL_URL: http://model-server:11434` in `k8s/config.yaml` and apply again.

## Evaluate

```bash
ORCHESTRATOR_URL=http://localhost:8009 python jobs/evaluation/run_eval.py --write-baseline   # first time
ORCHESTRATOR_URL=http://localhost:8009 python jobs/evaluation/run_eval.py                    # later runs
```

`eval/baseline.json` is compared only after `--write-baseline` created it.

## Replay a run

```bash
docker compose exec orchestrator python -m src.replay val-0123456789ab
```

The replay uses the recorded tool and model results and computes the verdict again. Exit code 0 means the same verdict.

## When something fails

| Sign | Check |
|---|---|
| A run fails with `Step score failed` | `docker compose logs validators scorer`. Without a model the scorer returns an error, not a guess. |
| Discover finds no gaps | Load the knowledge base, then call `POST /cluster` and `POST /trends` on the analyst. |
| A fetch returns 403 | The host is not on the allow-list, or its robots.txt refuses the bot. |
