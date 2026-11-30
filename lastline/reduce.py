"""Reduce an NCBI Pathogen Detection *.amr.metadata.tsv to isolates with lab AST results (committed to data/)."""
import csv
import hashlib
import sys
from pathlib import Path

KEEP = ["biosample_acc", "bioproject_acc", "scientific_name", "geo_loc_name", "collection_date",
        "AST_phenotypes", "AMR_genotypes", "refgene_db_version"]


def split_of(bioproject):
    # Held-out split by BioProject so the same study never sits on both sides.
    return "test" if int(hashlib.sha1(bioproject.encode()).hexdigest(), 16) % 5 == 0 else "train"


def main(src, dst, species=""):
    csv.field_size_limit(sys.maxsize)
    n = 0
    with open(src, encoding="utf-8", newline="") as f, open(dst, "w", encoding="utf-8", newline="") as out:
        r = csv.DictReader(f, delimiter="\t")
        w = csv.DictWriter(out, KEEP + ["split"], delimiter="\t", lineterminator="\n")
        w.writeheader()
        for row in r:
            if row["AST_phenotypes"] in ("", "NULL") or row["AMR_genotypes"] in ("", "NULL") \
                    or not row["scientific_name"].startswith(species):
                continue
            rec = {k: row[k] for k in KEEP}
            rec["split"] = split_of(row["bioproject_acc"] or row["biosample_acc"])
            w.writerow(rec)
            n += 1
    print(f"{n} isolates with AST -> {dst}", file=sys.stderr)


if __name__ == "__main__":
    main(*sys.argv[1:4])  # optional 3rd arg keeps one species, e.g. "Escherichia coli"
