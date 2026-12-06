# ADR 0002: Rules decide the verdict, and a missing model gives no score

- **Status**: Accepted
- **Date**: 2026-12-06

## Context

A language model can change its answer between runs, and fetched text can try to steer it. Earlier code also filled gaps with keyword scores, stock ideas and made-up evidence ids when a model or a service failed. A user could not tell those from real results.

## Options

1. Let a model give the final verdict.
2. Rules give the verdict. Fallback values fill any gap.
3. Rules give the verdict. A gap stays a gap.

## Decision

Option 3. The Verdict Engine applies the gates, weights and thresholds in `config/weights.json`. A dimension without evidence or without a valid model reply has no score. Too many gaps give `INSUFFICIENT_EVIDENCE`. A service that cannot be reached fails the run with a message.

## Why

The same scores always give the same verdict, so a run can be replayed and tested. Every score on a verdict card points to evidence that exists.

## Cost

Without an API key or a served model the system cannot score ideas. Tests must use fake services.

## AI use

Drafted by ai (claude code). the team checked the options, the facts and the costs against the code and changed them where they were wrong.
