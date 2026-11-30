# LastLine

**Which antibiotics will fail against this infection, and why?**

LastLine reads the resistance genes found in a bacterial genome and predicts, drug by drug, whether the bug will be resistant or susceptible. Every call comes with the graph path that produced it and the lab evidence behind that path, so a microbiologist can check the reasoning instead of trusting a score.

It runs on [Relate](https://relatedb.ai): one `.rl` file holds the gene knowledge, the drug ontology, 2,643 real lab-tested *Klebsiella* isolates (91% *K. pneumoniae*, the rest *K. aerogenes*, *K. quasipneumoniae* and *K. variicola*) and the evidence derived from them. The same file is queried from Python, served to an LLM agent over MCP, and loaded into a browser tab through Relate's WebAssembly build.

> Research prototype. Not clinical advice.

**Try it in the browser:** https://lastline.komalvardhan.com (nothing to install)
**Demo video (2 min):** _link added at submission_

In the browser you can pick one of 12 held-out isolates or paste your own genes. You can also load the table that [AMRFinderPlus](https://github.com/ncbi/amr) writes for a genome (there's a [sample file](docs/sample-amrfinder.tsv)). Press **SHOW GRAPH** on any row to see the nodes and relationships behind that call, pulled from Relate as you click. The **15 nearest** column shows how the most similar training isolates actually tested, found with a Relate vector search, so you can see where gene similarity and graph reasoning disagree.

## The problem

Sequencing a bacterial genome now takes hours, but a lab antibiotic test (AST) still takes two to three days. Doctors treating sepsis can't wait that long, so they guess broad, and guessing broad is how last-line drugs like carbapenems and colistin stop working.

Gene catalogs already tell you which genes *can* cause resistance. The hard part is the context around each gene:

- `blaKPC-2` destroys carbapenems, but avibactam blocks it, so ceftazidime-avibactam still works.
- `blaSHV-11` sits in almost every *Klebsiella* genome and almost never causes resistance to ceftriaxone on its own.
- `oqxA` and `oqxB` are always found together, so neither gene's evidence means anything alone; only the pair does.

Each of those is a relationship: gene to family, family to drug class, drug to combination partner, inhibitor to enzyme, genes to each other. That's a graph problem, and the answer to "why" is a path.

## What it does

```
$ uv run lastline demo
Genes: blaKPC-2, blaSHV-11, blaTEM-1, oqxA, oqxB, fosA, aac(6')-Ib-cr5, sul1

RESISTANT    piperacillin-tazobactam
    blaKPC-2 -> KPC-2 -> KPC beta-lactamase -> penicillin beta-lactam -> penicillin with extended spectrum -> piperacillin -> piperacillin-tazobactam  (11/11 training carriers tested resistant)
    blaTEM-1 neutralised: tazobactam inhibits TEM-1
    blaSHV-11 set aside: only 36/181 training carriers tested resistant
susceptible  ceftazidime-avibactam
    blaKPC-2 neutralised: avibactam inhibits KPC-2
    blaTEM-1 neutralised: avibactam inhibits TEM-1
    blaSHV-11 set aside: only 0/44 training carriers tested resistant
```

For each drug LastLine:

1. Finds knowledge paths. It walks from each gene up its family tree, across to the drug class it hits, and down to the drug or its components (`IS_A`, `CONFERS_RESISTANCE_TO`, `IN_CLASS`, `SUBCLASS_OF`, `HAS_PART`), as one Cypher quantified path pattern.
2. Checks for inhibitors. If the drug is a combination and its partner `INHIBITS` the gene's enzyme family, the gene is neutralised.
3. Weighs the evidence. Each gene-drug path is checked against `SOLO_EVIDENCE` from training isolates that carried that gene, backing off to `FAMILY_EVIDENCE` one or two `IS_A` hops up when the gene is rare. A gene is set aside only when the evidence is 95% confident (Wilson upper bound) that carriers test resistant less than half the time.
4. Checks gene combinations. When several genes still point at a drug, a `GeneSet` node for that exact combination carries `SET_EVIDENCE`. That fixed ciprofloxacin, where `oqxAB` always travels as a pair, taking it from 73% to 92% accuracy.

Anything left calls the drug resistant, with the shortest path as the explanation.

## Results

Held-out test set: 710 isolates, 12,130 drug calls. The split is by BioProject, so no study appears on both sides. Truth is the lab AST result (intermediate counts as non-susceptible). A *very major error* is the dangerous one: a truly resistant bug called susceptible.

| Method | Accuracy | Sensitivity | Specificity | Very major error |
|---|---|---|---|---|
| Gene statistics, no graph | 60.1% | 80.8% | 15.6% | 19.2% |
| Vector similarity, 15 nearest training isolates (Relate vector index) | 69.1% | 66.7% | 74.2% | 33.3% |
| Flat lookup (gene class string matches drug class) | 45.6% | 26.1% | 87.5% | 73.9% |
| Graph knowledge paths only | 73.8% | 95.3% | 27.8% | 4.7% |
| **Graph paths + evidence (LastLine)** | **84.6%** | **92.8%** | **67.1%** | **7.2%** |

The vector row is the honest "why a graph?" check. Each training isolate gets an IDF-weighted resistome vector in a Relate vector index, and the nearest 15 vote. Similar gene content gets you 69%, but a third of resistant cases slip through. Following the paths gets you 85% with 7% missed.

By species, graph paths + evidence: *K. pneumoniae* (643 test isolates) 86.0% accuracy and 6.3% very major error; *K. aerogenes* (38) 80.0% and 24.1%. The two smaller species have under 25 test isolates each and score below 50%, so treat the tool as a *K. pneumoniae* tool for now. Per-drug and per-species numbers are in [eval/results.md](eval/results.md).

### Does the graph help an LLM?

I gave an LLM the same 200 held-out isolates twice: once with the gene list alone, and once with read-only access to the graph through Relate's MCP server. The agent queries a copy of the `.rl` file with every held-out isolate deleted, so it can't look up the answers.

| Method | Accuracy | Sensitivity | Specificity | Very major error | Cost (USD) |
|---|---|---|---|---|---|
| LastLine graph predictor (no LLM) | 83.7% | 92.9% | 66.3% | 7.1% | 0.00 |
| LLM alone | 84.4% | 86.7% | 79.9% | 13.3% | 1.16 |
| LLM + Relate graph (MCP) | 87.6% | 90.2% | 82.6% | 9.8% | 19.87 |

With the graph, the LLM is more accurate and misses fewer resistant bugs: very major errors fall from 13.3% to 9.8%. The plain predictor is still the safest on very major errors and costs nothing to run. Details and raw runs: [eval/agent_results.md](eval/agent_results.md), [eval/agent_runs.jsonl](eval/agent_runs.jsonl).

### Where it falls short

- **Polymyxin B / colistin:** most resistant isolates carry no detectable gene (the cause is often a chromosomal change the catalog doesn't flag), so the very major error rate is 82%. LastLine can't call what the genome doesn't show, and the browser flags every susceptible call for these two drugs as low confidence.
- **Amikacin:** 20% very major error, mostly from `aac(6')-Ib-cr` variants whose effect depends on expression level.
- **Neomycin:** no training data, so the call rests on knowledge paths alone.
- **Sampling bias:** about 42% of isolates come from the USA, then Norway, Australia and Thailand. Don't read this as global coverage.
- **One genus.** Only *Klebsiella* so far, and only *K. pneumoniae* has enough test isolates to trust.

## Quick start

Needs Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/KomalSrinivasan/lastline.git
cd lastline
uv sync

uv run lastline demo                                     # KPC-producing Klebsiella example
uv run lastline predict blaNDM-1 blaCTX-M-15 qnrS1       # your own gene list
uv run lastline predict blaOXA-48 --drugs meropenem ertapenem ceftazidime-avibactam
```

Gene symbols follow the NCBI AMRFinderPlus catalog. The graph is already built and committed at `data/lastline.rl`, so there's nothing to download.

### Reproduce the evaluation

```bash
uv run lastline eval          # rewrites eval/results.md from data/lastline.rl
```

### Explore the graph directly

With the [Relate CLI](https://relatedb.ai/docs/get-started/install) (`brew install relatedb/tap/relate`):

```bash
relate query -d data/lastline.rl --read-only \
  "MATCH p = (g:Gene {symbol:'blaKPC-2'})-[:IS_A]->{0,6}(f)-[:CONFERS_RESISTANCE_TO]->(t)
   <-[:IN_CLASS|SUBCLASS_OF]-{0,6}(d:Antibiotic {name:'meropenem'})
   RETURN [n IN nodes(p) | coalesce(n.name, n.symbol)] AS path"
```

### Ask it from your own agent (MCP)

The repo ships a [`.mcp.json`](.mcp.json) that serves the graph read-only over MCP:

```json
{ "mcpServers": { "lastline": { "command": "relate",
  "args": ["serve", "-d", "data/lastline.rl", "--mcp", "stdio", "--read-only"] } } }
```

Any MCP client that reads `.mcp.json` from the project folder picks it up when opened in the repo. Other clients take the same command in their own config. The server exposes `get_schema` and `read_cypher` (argument: `statement`). Questions worth trying:

- "Which genes carried by isolate SAMN02141705 have a path to meropenem, and what does the training evidence say about each?"
- "Which beta-lactamase families does avibactam inhibit, and which of those does tazobactam miss?"
- "For ciprofloxacin, which gene combinations (GeneSet nodes) have the strongest evidence?"

### Run the browser explorer locally

```bash
uv run lastline export-web               # regenerates docs/graph.json and docs/examples.json
python3 -m http.server -d docs 8000      # open http://localhost:8000
npx wrangler deploy                      # optional: publish docs/ (edit routes in wrangler.jsonc to your domain)
```

### LLM agent evaluation (needs your own API key)

Provider: **Anthropic**. Model: **Claude Sonnet** (`--model sonnet`, change with `--model`). The eval drives the `claude` command-line tool, so install it first.

```bash
export ANTHROPIC_API_KEY=sk-ant-...      # your key, read from the environment only
uv run lastline agent-eval -n 200 --workers 4
```

Results are cached in `eval/agent_runs.jsonl` by (method, isolate, model). Delete that file to rerun from scratch. No key is stored in this repo.

### Rebuild the graph from source data (optional)

The raw downloads are about 210MB and aren't committed. Put them in `data/raw/`:

| File | Source |
|---|---|
| `ReferenceGeneCatalog.txt`, `ReferenceGeneHierarchy.txt`, `version.txt` | [NCBI AMRFinderPlus database](https://ftp.ncbi.nlm.nih.gov/pathogen/Antimicrobial_resistance/AMRFinderPlus/database/latest/) (pinned: 2026-10-29.1) |
| `PDG000000012.2593.amr.metadata.tsv` | [NCBI Pathogen Detection, *Klebsiella*](https://ftp.ncbi.nlm.nih.gov/pathogen/Results/Klebsiella/latest_snps/AMR/) |
| `card/` (unpacked `card-ontology.tar.bz2`) | [CARD ontology](https://card.mcmaster.ca/latest/ontology) |

```bash
uv run python -m lastline.reduce data/raw/PDG000000012.2593.amr.metadata.tsv data/isolates_klebsiella.tsv
uv run lastline build
```

## Storage mode: single file

Everything lives in one file, `data/lastline.rl` (28MB), committed to the repo.

I picked a single file over memory or a directory because this is a reference dataset. It's built once from public sources and then only read, opened read-only everywhere, so it stays exactly as committed. Because it clones with the repo, a judge runs `lastline demo` with no download and no build step.

The Python predictor, the MCP server and the browser export all read the same file, so the CLI, the agent and the web page can't drift apart.

It also makes blinding trivial. For the agent eval I copy the file, delete the held-out isolates from the copy, and point the MCP server at that copy. The agent can't see the test answers and the original is untouched.

The browser can't open a `.rl` file directly (the WebAssembly build is in-memory or OPFS), so `lastline export-web` writes the knowledge and evidence subgraph (16.5k nodes, 39.5k relationships) plus the 1,719 training isolates with vectors as JSON, about 390KB gzipped. The page loads it into an in-memory Relate database with batched `UNWIND ... CREATE` and then runs the same Cypher as the Python code. On the 12 example isolates the browser and Python agree on all 231 calls.

## Graph model

```
(:Gene)-[:IS_A]->(:GeneFamily)-[:IS_A]->(:GeneFamily)
(:Gene|GeneFamily)-[:CONFERS_RESISTANCE_TO|NCBI_TARGETS]->(:Antibiotic)        drug or drug class
(:Antibiotic)-[:IN_CLASS|SUBCLASS_OF]->(:Antibiotic)                           drug class hierarchy
(:Antibiotic)-[:HAS_PART]->(:Antibiotic)                                       piperacillin-tazobactam -> tazobactam
(:Antibiotic)-[:INHIBITS]->(:GeneFamily)                                       avibactam -> KPC beta-lactamase
(:Gene)-[:ACTS_BY]->(:Mechanism)
(:Isolate {split})-[:CARRIES]->(:Gene)
(:Isolate)-[:TESTED {result}]->(:Antibiotic)
(:Isolate {resistome: VECTOR})                                                 training isolates, vector index `resistome`
(:Vocab {genes, weights})                                                      vector dimensions and IDF weights

derived from training isolates only:
(:Gene)-[:SOLO_EVIDENCE {r, n}]->(:Antibiotic)
(:GeneFamily)-[:FAMILY_EVIDENCE {r, n}]->(:Antibiotic)
(:GeneSet {key})-[:SET_EVIDENCE {r, n}]->(:Antibiotic)
```

| Nodes | Count | | Relationships | Count |
|---|---|---|---|---|
| Gene | 9,281 | | CARRIES | 35,410 |
| GeneFamily | 6,102 | | TESTED | 31,597 |
| Isolate | 2,643 | | IS_A | 13,108 |
| Antibiotic | 960 | | NCBI_TARGETS | 10,117 |
| GeneSet | 167 | | ACTS_BY | 9,278 |
| Mechanism | 7 | | CONFERS_RESISTANCE_TO | 3,286 |
| | | | FAMILY / SOLO / SET_EVIDENCE | 1,056 / 925 / 331 |
| | | | IN_CLASS, INHIBITS, SUBCLASS_OF, HAS_PART | 1,001, 213, 165, 67 |

Evidence is derived with an iterative "solo" count: a gene earns credit or blame for a drug only from isolates where it's the one unexplained gene. That stops a gene from inheriting the blame for the KPC it usually travels with.

## Project layout

```
lastline/
  build.py        builds data/lastline.rl from NCBI + CARD + isolates
  reduce.py       trims the NCBI isolate table to lab-tested isolates, assigns the split
  predict.py      the predictor: Cypher paths + evidence rules
  evaluate.py     held-out evaluation -> eval/results.md
  agent_eval.py   LLM alone vs LLM + Relate MCP -> eval/agent_results.md
  export_web.py   graph + examples for the browser
  cli.py          `lastline` command
docs/             browser explorer (Cloudflare static assets): Relate WASM in a web worker
data/             lastline.rl and the reduced isolate table
eval/             results
```

## What this uses

**Relate capabilities**
- Single-file `.rl` store, embedded Python library (`relate-db` 1.4.0), opened read-only for prediction.
- Cypher 25 quantified path patterns (`-[:IS_A]->{0,6}`) for gene-to-drug paths, plus indexes, `UNWIND` batch writes and `DETACH DELETE` for the blinded copy.
- MCP server (`relate serve --mcp stdio --read-only`) with `read_cypher` and `get_schema`, used by the LLM agent.
- Vector index with a filter property (`CREATE VECTOR INDEX ... WITH [i.organism]`) and `SEARCH ... IN (VECTOR INDEX ...)` for the nearest-isolate baseline, in Python and in the browser.
- WebAssembly build (`@relate/relate-wasm` 1.4.0) running in a browser web worker.
- Relate CLI for ad hoc queries.

**Third-party data and tools**
- NCBI AMRFinderPlus reference gene catalog and hierarchy, and NCBI Pathogen Detection isolate AST data. US government works, public domain.
- CARD Antibiotic Resistance Ontology, CC-BY 4.0 (see Data licences).
- uv, hatchling. Fonts in the browser page: Fraunces, IBM Plex Sans and IBM Plex Mono (Google Fonts, SIL OFL).

**AI tools**
- The agent evaluation calls Anthropic's Claude Sonnet through the Claude Code CLI in headless mode. That's a feature of the project, and it needs your own key.
- I used Claude Code as a coding assistant while building this. I designed the method, checked the results and own the code.

## Data licences

- Code: MIT, see [LICENSE](LICENSE).
- NCBI data is in the public domain. See [NCBI policies](https://www.ncbi.nlm.nih.gov/home/about/policies/).
- The CARD ontology is used under [CC-BY 4.0](https://creativecommons.org/licenses/by/4.0/). Only the ontology is used and derived from here, not CARD's restricted data files. Cite: Alcock BP et al. *CARD 2023: expanded curation, support for machine learning, and resistome prediction at the Comprehensive Antibiotic Resistance Database.* Nucleic Acids Research 51, D690-D699 (2023).
- Relate is Apache-2.0. Relate and Neo4j are trademarks of Neo4j, Inc. This project isn't endorsed by Neo4j.

## Disclaimer

LastLine is a research prototype built for the Relate by Neo4j Hackathon. Its predictions haven't been clinically validated and must not be used to choose treatment. Always rely on lab susceptibility testing.
