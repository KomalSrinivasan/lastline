# Agent evaluation

200 held-out isolates (deterministic sample), model `sonnet`. The agent queries a copy of the graph with every held-out isolate removed. Unanswered drugs count as S. The cached LLM runs were recorded on the Klebsiella-only graph, before E. coli was added; the predictor row uses the current graph.

| Method | Calls | Accuracy | Sensitivity | Specificity | Very major error | Major error | Cost (USD) |
|---|---|---|---|---|---|---|---|
| Graph predictor (no LLM) | 3249 | 83.6% | 91.3% | 68.9% | 8.7% | 31.1% | 0.00 |
| LLM alone | 3249 | 84.4% | 86.7% | 79.9% | 13.3% | 20.1% | 1.16 |
| LLM + Relate graph (MCP) | 3249 | 87.6% | 90.2% | 82.6% | 9.8% | 17.4% | 19.87 |
