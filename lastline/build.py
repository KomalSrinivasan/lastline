"""Build data/lastline.rl from NCBI AMRFinderPlus catalog + CARD ontology (+ isolates, see isolates.py)."""
import csv
from collections import Counter, defaultdict
import re
import shutil
import subprocess
import sys
from pathlib import Path

import relate

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
OUT = Path(__file__).resolve().parent.parent / "data" / "lastline.rl"

# Keyword rules on NCBI product_name -> resistance mechanism. Order matters, first hit wins.
MECHANISMS = [
    ("efflux", r"efflux|transporter|pump|\bmfs\b|\babc\b|\brnd\b|smr family"),
    ("target protection", r"binding protein|ribosomal protection|qnr|pentapeptide repeat|protection protein|fusb|fusc"),
    ("target replacement", r"resistant dihydrofolate|dihydropteroate synthase|\bvan[a-z]?\b|d-ala|ligase|penicillin-binding protein|pbp"),
    ("target alteration", r"methyltransferase|methylase|phosphoethanolamine|mcr-|erm|cfr|23s rrna"),
    ("regulation", r"regulator|repressor|sensor|signal transducer|transcription"),
    ("target alteration", r"lipid a|almg|almf|helr"),
    ("antibiotic inactivation", r"reductase|ribosyltransferase|transferase|modification protein|destructase|lactamase|acetyltransferase|phosphotransferase|nucleotidyltransferase|adenylyltransferase|hydrolase|esterase|lyase|glutathione|monooxygenase|glycosyltransferase|kinase|fosfomycin resistance|carbapenemase|inactivat"),
]

# NCBI subclass tokens whose CARD name differs.
NCBI_ALIASES = {"QUINOLONE": "fluoroquinolone antibiotic", "COLISTIN": "polymyxin antibiotic", "KANAMYCIN": "kanamycin A",
                "HYGROMYCIN": "hygromycin B", "VIRGINIAMYCIN M": "virginiamycin M1", "BETA-LACTAM": "beta-lactam antibiotic",
                "QUATERNARY AMMONIUM": "disinfecting agents and antiseptics"}
# ESBLs hydrolyse monobactams by definition, but NCBI files them under CEPHALOSPORIN only.
NCBI_IMPLIES = {"CEPHALOSPORIN": ["MONOBACTAM"]}

# AST antibiotic names whose CARD name differs.
AST_ALIASES = {"penicillin": "benzylpenicillin", "polymyxin": "polymyxin B"}


def mechanism(row):
    if row["subtype"] in ("POINT", "POINT_DISRUPT"):
        return "target alteration"  # chromosomal point mutation in drug target or porin/regulator
    text = row["product_name"].lower()
    for name, pat in MECHANISMS:
        if re.search(pat, text):
            return name
    return "unknown"


def parse_obo(path):
    """Minimal OBO reader: {id: {name, is_a, rels, props, syn}}."""
    terms, cur = {}, None
    for line in open(path, encoding="utf-8"):
        line = line.rstrip("\n")
        if line == "[Term]":
            cur = {"is_a": [], "rels": [], "props": [], "syn": []}
        elif not line:
            if cur and "id" in cur:
                terms[cur["id"]] = cur
            cur = None
        elif cur is not None and ": " in line:
            k, v = line.split(": ", 1)
            if k in ("id", "name"):
                cur[k] = v
            elif k == "is_a":
                cur["is_a"].append(v.split(" ")[0])
            elif k == "relationship":
                t, target = v.split(" ")[:2]
                cur["rels"].append((t, target))
            elif k == "property_value":
                cur["props"].append(v)
            elif k == "synonym":
                cur["syn"].append(v.split('"')[1])
    return terms


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def card_lookup(terms):
    """normalised name/synonym -> ARO id, for gene-ish terms."""
    idx = {}
    for tid, t in terms.items():
        for n in [t.get("name", "")] + t["syn"]:
            idx.setdefault(norm(n), tid)
    return idx


def match_card(row, idx):
    """NCBI allele/family symbol -> CARD term id (e.g. blaKPC-2 -> KPC-2)."""
    for sym in (row["allele"], row["gene_family"]):
        base = re.sub(r"^bla", "", sym)
        for cand in (sym, base, base + " beta-lactamase"):
            if sym and norm(cand) in idx:
                return idx[norm(cand)]
    return None


def load(db, query, rows, batch=2000):
    for i in range(0, len(rows), batch):
        db.execute(query, {"rows": rows[i : i + batch]})


def build_reference(db):
    terms = parse_obo(RAW / "card" / "aro.obo")
    kind = lambda t, k: any(p.startswith(k) for p in t["props"])

    def ancestors(tid, seen=None):
        seen = seen if seen is not None else []
        for p in terms.get(tid, {}).get("is_a", []):
            if p not in seen:
                seen.append(p)
                ancestors(p, seen)
        return seen

    # Drug classes: CARD-tagged, "... antibiotic" names, or any ancestor of a tagged antibiotic
    # (CARD tags inconsistently, e.g. ampicillin sits under untagged "penicillin with extended spectrum").
    tagged = {i for i, t in terms.items() if kind(t, "classified_as_antibiotic") or kind(t, "classified_as_adjuvant")}
    class_ids = {i for i, t in terms.items() if kind(t, "classified_as_drug_class")
                 or kind(t, "classified_as_drug_subclass") or t.get("name", "").endswith(" antibiotic")}
    class_ids |= {a for i in tagged for a in ancestors(i)}
    # Antibiotics: tagged, or untagged terms sitting under a class (e.g. colistin). A term can be both.
    drug_ids = tagged | {i for i, t in terms.items() if set(t["is_a"]) & class_ids
                         and not kind(t, "classified_as_amr_gene_family")}
    load(db, "UNWIND $rows AS r MERGE (d:Antibiotic {aro: r.aro}) SET d.name = r.name",
         [{"aro": i, "name": terms[i]["name"]} for i in drug_ids])
    load(db, "UNWIND $rows AS r MATCH (d:Antibiotic {aro: r.aro}) SET d:DrugClass",
         [{"aro": i} for i in class_ids & drug_ids])
    load(db, "UNWIND $rows AS r MERGE (c:DrugClass {aro: r.aro}) SET c.name = r.name",
         [{"aro": i, "name": terms[i]["name"]} for i in class_ids - drug_ids])
    classes, drugs = class_ids, drug_ids
    # Antibiotic -> class (is_a), class -> parent class, mixture -> parts.
    in_class = [{"d": i, "c": p} for i in drug_ids for p in terms[i]["is_a"] if p in class_ids]
    sub_class = [{"a": i, "b": p} for i in class_ids for p in terms[i]["is_a"] if p in class_ids]
    parts = [{"m": i, "p": tgt} for i in drug_ids for t, tgt in terms[i]["rels"] if t == "has_part" and tgt in drug_ids]
    load(db, "UNWIND $rows AS r MATCH (d:Antibiotic {aro: r.d}), (c:DrugClass {aro: r.c}) MERGE (d)-[:IN_CLASS]->(c)", in_class)
    load(db, "UNWIND $rows AS r MATCH (a:DrugClass {aro: r.a}), (b:DrugClass {aro: r.b}) MERGE (a)-[:SUBCLASS_OF]->(b)", sub_class)
    load(db, "UNWIND $rows AS r MATCH (m:Antibiotic {aro: r.m}), (p:Antibiotic {aro: r.p}) MERGE (m)-[:HAS_PART]->(p)", parts)

    idx = card_lookup(terms)
    genes, mech_rows, card_links = [], [], []
    with open(RAW / "ReferenceGeneCatalog.txt", encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            if row["type"] != "AMR" or row["subtype"] not in ("AMR", "POINT", "POINT_DISRUPT"):
                continue
            sym = row["allele"] or row["gene_family"]
            aro = match_card(row, idx)
            genes.append({"symbol": sym, "family": row["gene_family"], "product": row["product_name"],
                          "subtype": row["subtype"], "ncbi_class": row["class"], "ncbi_subclass": row["subclass"],
                          "aro": aro})
            mech_rows.append({"g": sym, "m": mechanism(row)})
            if aro:
                card_links.append({"g": sym, "aro": aro})
    # Family-level genes (AMRFinderPlus reports e.g. "blaTEM" when the exact allele is unknown):
    # inherit the alleles' most common class and mechanism, link to the CARD family.
    seen = {g["symbol"] for g in genes}
    by_fam = defaultdict(list)
    for g, m in zip(genes, mech_rows):
        by_fam[g["family"]].append((g, m["m"]))
    for fam, members in by_fam.items():
        if fam in seen or not fam:
            continue
        top = lambda key: Counter(key(g, m) for g, m in members).most_common(1)[0][0]
        aro = match_card({"allele": "", "gene_family": fam}, idx)
        genes.append({"symbol": fam, "family": fam, "product": f"{fam} family (allele not resolved)",
                      "subtype": top(lambda g, m: g["subtype"]), "ncbi_class": top(lambda g, m: g["ncbi_class"]),
                      "ncbi_subclass": top(lambda g, m: g["ncbi_subclass"]), "aro": aro})
        mech_rows.append({"g": fam, "m": top(lambda g, m: m)})
        if aro:
            card_links.append({"g": fam, "aro": aro})
    load(db, """UNWIND $rows AS r MERGE (g:Gene {symbol: r.symbol})
                SET g.family = r.family, g.product = r.product, g.subtype = r.subtype,
                    g.ncbi_class = r.ncbi_class, g.ncbi_subclass = r.ncbi_subclass, g.aro = r.aro""", genes)
    load(db, "UNWIND $rows AS r MATCH (g:Gene {symbol: r.g}) MERGE (m:Mechanism {name: r.m}) MERGE (g)-[:ACTS_BY]->(m)", mech_rows)

    # Gene -> CARD family chain (GeneFamily nodes), then family -> class/drug resistance and inhibitor edges.
    fam_ids = {a for l in card_links for a in [l["aro"]] + ancestors(l["aro"])
               if terms.get(a, {}).get("rels") or a == l["aro"]}
    fam_ids = {a for a in fam_ids if a in terms and a not in class_ids and a not in drug_ids}
    load(db, "UNWIND $rows AS r MERGE (f:GeneFamily {aro: r.aro}) SET f.name = r.name",
         [{"aro": a, "name": terms[a]["name"]} for a in fam_ids])
    load(db, "UNWIND $rows AS r MATCH (g:Gene {symbol: r.g}), (f:GeneFamily {aro: r.aro}) MERGE (g)-[:IS_A]->(f)", card_links)
    fam_isa = [{"a": a, "b": p} for a in fam_ids for p in terms[a]["is_a"] if p in fam_ids]
    load(db, "UNWIND $rows AS r MATCH (a:GeneFamily {aro: r.a}), (b:GeneFamily {aro: r.b}) MERGE (a)-[:IS_A]->(b)", fam_isa)

    rels = {"confers_resistance_to_drug_class": ("DrugClass", "CONFERS_RESISTANCE_TO"),
            "confers_resistance_to_antibiotic": ("Antibiotic", "CONFERS_RESISTANCE_TO")}
    for obo_rel, (label, rel) in rels.items():
        rows = [{"f": a, "t": tgt} for a in fam_ids for t, tgt in terms[a]["rels"] if t == obo_rel]
        load(db, f"UNWIND $rows AS r MATCH (f:GeneFamily {{aro: r.f}}), (t:{label} {{aro: r.t}}) MERGE (f)-[:{rel}]->(t)", rows)
    inhib = [{"d": i, "f": tgt} for i in drug_ids for t, tgt in terms[i]["rels"]
             if t == "is_small_molecule_inhibitor_of" and tgt in fam_ids]
    load(db, "UNWIND $rows AS r MATCH (d:Antibiotic {aro: r.d}), (f:GeneFamily {aro: r.f}) MERGE (d)-[:INHIBITS]->(f)", inhib)

    # NCBI subclass fallback (covers genes CARD lacks): token -> CARD class or antibiotic by name.
    by_name = {norm(t["name"]): (("DrugClass" if i in class_ids else "Antibiotic"), i)
               for i, t in terms.items() if i in class_ids or i in drug_ids}
    targets, missing = {"DrugClass": [], "Antibiotic": []}, set()
    for g in genes:
        for tok in [t for t0 in g["ncbi_subclass"].split("/") for t in [t0] + NCBI_IMPLIES.get(t0, [])]:
            tok = NCBI_ALIASES.get(tok, tok)
            hit = by_name.get(norm(tok)) or by_name.get(norm(tok + " antibiotic")) or by_name.get(norm(tok + " beta-lactam"))
            if hit:
                targets[hit[0]].append({"g": g["symbol"], "t": hit[1]})
            elif tok:
                missing.add(tok)
    for label, rows in targets.items():
        load(db, f"UNWIND $rows AS r MATCH (g:Gene {{symbol: r.g}}), (t:{label} {{aro: r.t}}) MERGE (g)-[:NCBI_TARGETS]->(t)", rows)
    print("unmapped NCBI subclass tokens:", sorted(missing), file=sys.stderr)

    matched = sum(1 for g in genes if g["aro"])
    print(f"genes {len(genes)} (CARD-matched {matched}), classes {len(classes)}, drugs {len(drugs)}, "
          f"families {len(fam_ids)}, inhibitor edges {len(inhib)}", file=sys.stderr)
    by = {norm(n): i for i in drug_ids for n in [terms[i]["name"]] + terms[i]["syn"]}
    for ast_name, card_name in AST_ALIASES.items():
        by[norm(ast_name)] = by[norm(card_name)]
    return by


def build_isolates(db, drug_by_name, path):
    """Isolate -[:CARRIES]-> Gene and Isolate -[:TESTED {result}]-> Antibiotic from a reduced AST TSV."""
    csv.field_size_limit(sys.maxsize)
    known = {r["s"] for r in db.execute("MATCH (g:Gene) RETURN g.symbol AS s")}
    # Mutation-specific calls (ompK35_E42RfsTer47) not in the catalog fall back to the base gene (ompK35).
    resolve = lambda s: s if s in known or s.split("_")[0] not in known else s.split("_")[0]
    iso, carries, tested, unknown_drugs = [], [], [], set()
    with open(path, encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            acc = row["biosample_acc"]
            iso.append({"acc": acc, "organism": " ".join(row["scientific_name"].split()[:2]), "split": row["split"],
                        "country": row["geo_loc_name"].split(":")[0].strip(),
                        "year": row["collection_date"][:4], "bioproject": row["bioproject_acc"]})
            for tok in row["AMR_genotypes"].split(","):
                sym, _, variant = tok.partition("=")
                carries.append({"i": acc, "g": resolve(sym), "v": variant or "COMPLETE", "call": sym})
            for tok in row["AST_phenotypes"].split(","):
                drug, _, res = tok.rpartition("=")
                aro = drug_by_name.get(norm(drug))
                if not aro:
                    unknown_drugs.add(drug)
                elif res in ("R", "S", "I"):
                    tested.append({"i": acc, "d": aro, "r": res})
    load(db, """UNWIND $rows AS r MERGE (i:Isolate {acc: r.acc})
                SET i.organism = r.organism, i.split = r.split, i.country = r.country,
                    i.year = r.year, i.bioproject = r.bioproject""", iso)
    load(db, """UNWIND $rows AS r MATCH (i:Isolate {acc: r.i}) MERGE (g:Gene {symbol: r.g})
                MERGE (i)-[c:CARRIES]->(g) SET c.variant = r.v, c.call = r.call""", carries)
    load(db, """UNWIND $rows AS r MATCH (i:Isolate {acc: r.i}), (d:Antibiotic {aro: r.d})
                MERGE (i)-[t:TESTED]->(d) SET t.result = r.r""", tested)
    print(f"isolates {len(iso)}, carries {len(carries)}, AST results {len(tested)}, "
          f"unmatched drug names {sorted(unknown_drugs)}", file=sys.stderr)


def main():
    OUT.unlink(missing_ok=True)
    db = relate.connect(str(OUT))
    for label, key in [("Gene", "symbol"), ("GeneFamily", "aro"), ("DrugClass", "aro"), ("Antibiotic", "aro"), ("Mechanism", "name")]:
        db.execute(f"CREATE INDEX IF NOT EXISTS FOR (n:{label}) ON (n.{key})")
    db.execute("CREATE INDEX IF NOT EXISTS FOR (n:Isolate) ON (n.acc)")
    drug_by_name = build_reference(db)
    for tsv in sorted((OUT.parent).glob("isolates_*.tsv")):
        build_isolates(db, drug_by_name, tsv)
    from lastline.predict import build_resistome, derive_solo_evidence
    print("evidence: gene %d, cleared %d, family %d, gene-set %d" % derive_solo_evidence(db), file=sys.stderr)
    print("resistome vectors: %d dims, %d training isolates" % build_resistome(db), file=sys.stderr)
    db.close()
    # Bulk writes leave dead pages; `relate clone` rewrites the store compactly (about 95 MB -> 8 MB).
    if shutil.which("relate"):
        tmp = OUT.with_name("compact.rl")
        tmp.unlink(missing_ok=True)
        subprocess.run(["relate", "clone", str(OUT), str(tmp)], check=True)
        tmp.replace(OUT)


if __name__ == "__main__":
    main()
