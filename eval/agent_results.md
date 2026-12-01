# Agent evaluation

200 held-out isolates (deterministic sample), model `sonnet`. The agent queries a copy of the graph with every held-out isolate removed. Unanswered drugs count as S.

| Method | Calls | Accuracy | Sensitivity | Specificity | Very major error | Major error | Cost (USD) |
|---|---|---|---|---|---|---|---|
| Graph predictor (no LLM) | 3249 | 83.9% | 91.7% | 68.9% | 8.3% | 31.1% | 0.00 |
| LLM alone | 3249 | 84.8% | 86.8% | 81.0% | 13.2% | 19.0% | 0.69 |
| LLM + Relate graph (MCP) | 3249 | 87.5% | 88.9% | 84.8% | 11.1% | 15.2% | 8.18 |
