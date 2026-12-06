# ADR 0003: Content comes in only through the tool layer, with one egress exception

- **Status**: Proposed
- **Date**: 2026-12-06

## Context

The requirement says that only the tool layer (M5) has a route to the internet. The scorer fallback, the critic and ideation also call a hosted model API.

## Options

1. Only `tools` has egress. No hosted model.
2. Send hosted model calls through the tool layer.
3. Give `tools` egress for content, and give the three model callers egress for the model API.

## Decision

Option 3, in `k8s/networkpolicy.yaml` (`tools-internet` and `hosted-model-api`). All fetched content still passes the allow-list, robots.txt, the rate limit and the sanitiser in `tools`.

## Why

A NetworkPolicy cannot filter by host name, so option 2 needs a new proxy inside the tool layer. Option 1 removes the required hosted fallback.

## Cost

This does not meet the requirement word for word. The three services could reach other hosts if their code asked for them. To meet it fully, build option 2 and delete the `hosted-model-api` policy. Confirm with the instructor.

## AI use

Drafted by ai (claude code). the team checked the options, the facts and the costs against the code and changed them where they were wrong.
