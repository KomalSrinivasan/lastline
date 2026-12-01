# LastLine

**Which antibiotics will fail against this infection, and why?**

LastLine reads the resistance genes found in a bacterial genome and predicts, drug by drug, whether the bug will be resistant or susceptible. Every call comes with the graph path that produced it and the lab evidence behind that path, so a microbiologist can check the reasoning instead of trusting a score.

It runs on [Relate](https://relatedb.ai): one `.rl` file holds the gene knowledge, the drug ontology, 13,635 real lab-tested isolates (10,992 *Escherichia coli* and 2,643 *Klebsiella*, 91% of them *K. pneumoniae*) and the evidence derived from them. The same file is queried from Python, served to an LLM agent over MCP, and loaded into a browser tab through Relate's WebAssembly build.

> Research prototype. Not clinical advice.

**Try it in the browser:** https://lastline.komalvardhan.com (nothing to install)
**Demo video (2 min):** _link added at submission_

In the browser you can pick one of 18 held-out isolates (12 *Klebsiella*, 6 *E. coli*) or paste your own genes and pick the species. You can also load the table that [AMRFinderPlus](https://github.com/ncbi/amr) writes for a genome (there's a [sample file](docs/sample-amrfinder.tsv)). Press **SHOW GRAPH** on any row to see the nodes and relationships behind that call, pulled from Relate as you click. The **15 nearest** column shows how the most similar training isolates actually tested, found with a Relate vector search, so you can see where gene similarity and graph reasoning disagree.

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

Held-out test set: 1,973 isolates, 32,657 drug calls. The split is by BioProject, so no study appears on both sides. Truth is the lab AST result (intermediate counts as non-susceptible). A *very major error* is the dangerous one: a truly resistant bug called susceptible.

| Method | Accuracy | Sensitivity | Specificity | Very major error |
|---|---|---|---|---|
| Gene statistics, no graph | 66.7% | 93.8% | 37.8% | 6.2% |
| Vector similarity, 15 nearest training isolates (Relate vector index) | 75.6% | 64.4% | 87.5% | 35.6% |
| Flat lookup (gene class string matches drug class) | 58.0% | 25.2% | 93.0% | 74.8% |
| Graph knowledge paths only | 65.8% | 96.2% | 33.4% | 3.8% |
| **Graph paths + evidence (LastLine)** | **86.8%** | **89.7%** | **83.6%** | **10.3%** |

The vector row is the honest "why a graph?" check. Each training isolate gets an IDF-weighted resistome vector in a Relate vector index, and the nearest 15 vote. Similar gene content gets you 76%, but over a third of resistant cases slip through. Following the paths gets you 86.8% with 10% missed. Gene statistics alone miss fewer resistant cases (6%) only because they call almost everything resistant: specificity 38%.

By species, graph paths + evidence:

| Species | Test isolates | Accuracy | Very major error |
|---|---|---|---|
| *E. coli* | 1,263 | 88.2% | 12.1% |
| *K. pneumoniae* | 643 | 85.7% | 7.6% |
| *K. aerogenes* | 38 | 79.6% | 25.1% |

*K. quasipneumoniae* and *K. variicola* have under 25 test isolates each and score below 50%, so trust it on *E. coli* and *K. pneumoniae* only.

Evidence is pooled across both genera. Adding *E. coli* moved *K. pneumoniae* from 86.0% / 6.3% to 85.4% / 8.2%, so I tried separate evidence per genus. I made that call on a validation split carved out of the training data, not on the test set. Per genus traded about a point of accuracy for about a point of very major error on *K. pneumoniae* and was slightly worse on *E. coli*, so I kept the simpler pooled version.

Two rule fixes came out of the same validation split:

- **ESBLs reach aztreonam.** NCBI files ESBLs such as CTX-M-15 under cephalosporins only, so the graph had no path from them to aztreonam, a monobactam, even though breaking down monobactams is part of what makes an enzyme an ESBL. Genes NCBI files under cephalosporins now also target the monobactam class, and the evidence still sets aside non-ESBL enzymes like E. coli's own *blaEC*. Aztreonam went from 52% to 92% accuracy on the test set.
- **A gene's own record beats its family's.** *blaSHV-12* is an ESBL, but with only four carriers of its own the predictor backed off to the whole SHV family, where the harmless chromosomal SHV-1 and SHV-11 dominate, and set it aside. Now a gene whose own carriers mostly tested resistant is never cleared on its family's evidence.

On validation the two fixes took very major errors from 12.0% to 9.7%. The test set was scored once afterwards: 86.5% to 86.8% accuracy, and 11.1% to 10.3% very major error. Per-drug and per-species numbers are in [eval/results.md](eval/results.md).

### How this compares

| | Data | Validation | Accuracy | Very major error | Major error |
|---|---|---|---|---|---|
| FDA bar for a cleared AST device | | | at least 90% categorical agreement | upper 95% bound at most 7.5% | at most 3% |
| Nguyen et al. 2018, XGBoost on k-mers, predicts MICs | 1,668 *K. pneumoniae*, one hospital, 20 drugs | 10-fold random cross-validation | 92% within one two-fold dilution | 3.1% | 3.7% |
| ResFinder on *K. pneumoniae* (Sevilla-Fortuny et al. 2024 preprint) | 5,907 genomes, 12 drugs | rules, no training | 39% to 96% per drug (amikacin 59%) | not reported | not reported |
| **LastLine, *K. pneumoniae*** | 643 test isolates | held out by BioProject | 85.7% | 7.6% (95% CI 7.1 to 8.3) | 30.0% |
| **LastLine, *E. coli*** | 1,263 test isolates | held out by BioProject | 88.2% | 12.1% (95% CI 11.4 to 12.8) | 11.6% |

LastLine isn't device grade. It misses too many resistant cases for the FDA bar, and on *K. pneumoniae* it raises far too many false alarms (major error 30.0% against a 3% limit). The best published machine-learning model does much better on both errors. It's trained on raw k-mers from one hospital and tested with random cross-validation, though, so it never faces a study it hasn't seen, and it can't tell you why it made a call. LastLine is tested on whole studies it never saw, every call is a path you can read, and it beats the rule-based ResFinder on the drugs where rules usually fail (amikacin on *K. pneumoniae*: 89.7% vs 59%). The numbers aren't strictly like for like: Nguyen predicts MICs, the drug panels differ, and our confidence intervals treat each drug call as independent, so the real ones are wider.

Sources: FDA Class II special controls guidance for AST systems; Nguyen M. et al., *Sci Rep* 8:421 (2018), [PMC5765115](https://pmc.ncbi.nlm.nih.gov/articles/PMC5765115/); Sevilla-Fortuny J. et al., [bioRxiv 2024.12.10.627815](https://www.biorxiv.org/content/10.1101/2024.12.10.627815).

### Does the graph help an LLM?

I gave an LLM the same 200 held-out *Klebsiella* isolates twice: once with the gene list alone, and once with read-only access to the graph through Relate's MCP server. The agent queries a copy of the `.rl` file with every held-out isolate deleted, so it can't look up the answers.

| Method | Accuracy | Sensitivity | Specificity | Very major error | Cost (USD) |
|---|---|---|---|---|---|
| LastLine graph predictor (no LLM) | 83.9% | 91.7% | 68.9% | 8.3% | 0.00 |
| LLM alone | 84.8% | 86.8% | 81.0% | 13.2% | 0.69 |
| LLM + Relate graph (MCP) | 87.5% | 88.9% | 84.8% | 11.1% | 8.18 |

With the graph, the LLM is more accurate and misses fewer resistant bugs: very major errors fall from 13.2% to 11.1%. The plain predictor is still the safest on very major errors and costs nothing to run. All runs use Claude Sonnet through the `claude` CLI in `--bare` mode with an API key, so no personal settings, hooks or memory leak in. The LLM runs predate the two rule fixes described under Results, which changed the graph only by the ESBL-to-monobactam links and a few evidence counts. Details and raw runs: [eval/agent_results.md](eval/agent_results.md), [eval/agent_runs.jsonl](eval/agent_runs.jsonl).

### Where it falls short

- **Polymyxin B / colistin:** most resistant isolates carry no detectable gene (the cause is often a chromosomal change the catalog doesn't flag), so polymyxin B's very major error rate is 74%. LastLine can't call what the genome doesn't show, and the browser flags every susceptible call for these two drugs as low confidence.
- **Amikacin:** 22% very major error, mostly from `aac(6')-Ib-cr` variants whose effect depends on expression level.
- **Neomycin:** no training data, so the call rests on knowledge paths alone.
- **Sampling bias:** about 64% of isolates come from the USA, then Canada, the UK and the Netherlands. Don't read this as global coverage.
- **Two species to trust.** *E. coli* and *K. pneumoniae*. The other *Klebsiella* species have too few test isolates.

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

### Query it without cloning

Relate can load the committed graph straight from GitHub into memory. With the [Relate CLI](https://relatedb.ai/docs/get-started/install) installed and nothing else:

```bash
G=https://github.com/KomalSrinivasan/lastline/raw/master/data/lastline.rl

# one query
relate --load $G "MATCH (g:Gene {symbol:'blaKPC-2'})-[e:SOLO_EVIDENCE]->(d:Antibiotic)
                  RETURN d.name, e.r AS resistant, e.n AS carriers ORDER BY carriers DESC"

# Bolt, for the Neo4j drivers or Neo4j Browser (bolt://localhost:7687, user neo4j, password lastline)
relate serve -d :memory: --load $G --bolt 7687 --auth neo4j:lastline

# MCP over stdio, for any agent
relate serve -d :memory: --load $G --mcp stdio
```

All three open the graph read-only. I checked the Bolt server with the official `neo4j` Python driver.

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

The raw downloads are about 770MB and aren't committed. Put them in `data/raw/`:

| File | Source |
|---|---|
| `ReferenceGeneCatalog.txt`, `ReferenceGeneHierarchy.txt`, `version.txt` | [NCBI AMRFinderPlus database](https://ftp.ncbi.nlm.nih.gov/pathogen/Antimicrobial_resistance/AMRFinderPlus/database/latest/) (pinned: 2026-10-29.1) |
| `PDG000000012.2593.amr.metadata.tsv` | [NCBI Pathogen Detection, *Klebsiella*](https://ftp.ncbi.nlm.nih.gov/pathogen/Results/Klebsiella/latest_snps/AMR/) |
| `PDG000000004.6481.amr.metadata.tsv` (558MB) | [NCBI Pathogen Detection, *E. coli* and *Shigella*](https://ftp.ncbi.nlm.nih.gov/pathogen/Results/Escherichia_coli_Shigella/latest_snps/AMR/) |
| `card/` (unpacked `card-ontology.tar.bz2`) | [CARD ontology](https://card.mcmaster.ca/latest/ontology) |

```bash
uv run python -m lastline.reduce data/raw/PDG000000012.2593.amr.metadata.tsv data/isolates_klebsiella.tsv
uv run python -m lastline.reduce data/raw/PDG000000004.6481.amr.metadata.tsv data/isolates_ecoli.tsv "Escherichia coli"
uv run lastline build
```

## Storage mode: single file

Everything lives in one file, `data/lastline.rl` (8MB), committed to the repo. Bulk loading leaves dead pages behind, so `lastline build` finishes with `relate clone`, which rewrites the store compactly (95MB down to 8MB, same query results).

I picked a single file over memory or a directory because this is a reference dataset. It's built once from public sources and then only read, opened read-only everywhere, so it stays exactly as committed. Because it clones with the repo, a judge runs `lastline demo` with no download and no build step.

The Python predictor, the MCP server and the browser export all read the same file, so the CLI, the agent and the web page can't drift apart.

It also makes blinding trivial. For the agent eval I copy the file, delete the held-out isolates from the copy, and point the MCP server at that copy. The agent can't see the test answers and the original is untouched.

The browser can't open a `.rl` file directly (the WebAssembly build is in-memory or OPFS), so `lastline export-web` writes the knowledge and evidence subgraph (16.6k nodes, 44k relationships) plus 3,719 training isolates with vectors (every *Klebsiella* one and a fixed 2,000 *E. coli* sample, to keep the load near 12 seconds) as JSON, about 430KB gzipped. The page loads it into an in-memory Relate database with batched `UNWIND ... CREATE` and then runs the same Cypher as the Python code. On the 18 example isolates the browser and Python agree on all 349 calls.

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
| Gene | 9,289 | | CARRIES | 126,633 |
| GeneFamily | 6,102 | | TESTED | 165,476 |
| Isolate | 13,635 | | IS_A | 13,108 |
| Antibiotic | 960 | | NCBI_TARGETS | 13,037 |
| GeneSet | 267 | | ACTS_BY | 9,278 |
| Mechanism | 7 | | CONFERS_RESISTANCE_TO | 3,286 |
| Vocab | 1 | | FAMILY / SOLO / SET_EVIDENCE | 1,752 / 1,695 / 416 |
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
