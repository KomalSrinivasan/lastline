# Held-out evaluation

Test isolates: 1973 (split by BioProject). Truth = lab AST; I counted as non-susceptible. Very major error = truly resistant called susceptible.

| Method | Calls | Accuracy | Sensitivity | Specificity | Very major error | Major error |
|---|---|---|---|---|---|---|
| gene statistics, no graph | 32657 | 66.7% | 93.8% | 37.8% | 6.2% | 62.2% |
| vector similarity, 15 nearest training isolates | 32657 | 75.6% | 64.4% | 87.5% | 35.6% | 12.5% |
| flat lookup (NCBI class string match) | 32657 | 58.0% | 25.2% | 93.0% | 74.8% | 7.0% |
| graph knowledge paths | 32657 | 65.8% | 96.1% | 33.4% | 3.9% | 66.6% |
| graph paths + solo evidence | 32657 | 86.5% | 88.9% | 83.8% | 11.1% | 16.2% |

## Per species

| Species | Isolates | Method | Accuracy | Sensitivity | Specificity | Very major error |
|---|---|---|---|---|---|---|
| *Escherichia coli* | 1263 | gene statistics, no graph | 65.8% | 95.6% | 44.5% | 4.4% |
| *Escherichia coli* | 1263 | vector similarity, 15 nearest training isolates | 79.6% | 63.7% | 91.0% | 36.3% |
| *Escherichia coli* | 1263 | flat lookup (NCBI class string match) | 65.3% | 24.4% | 94.8% | 75.6% |
| *Escherichia coli* | 1263 | graph knowledge paths | 61.1% | 97.0% | 35.2% | 3.0% |
| *Escherichia coli* | 1263 | graph paths + solo evidence | 87.9% | 86.9% | 88.6% | 13.1% |
| *Klebsiella aerogenes* | 38 | gene statistics, no graph | 60.3% | 95.7% | 15.5% | 4.3% |
| *Klebsiella aerogenes* | 38 | vector similarity, 15 nearest training isolates | 71.3% | 58.0% | 88.2% | 42.0% |
| *Klebsiella aerogenes* | 38 | flat lookup (NCBI class string match) | 51.9% | 16.3% | 97.0% | 83.7% |
| *Klebsiella aerogenes* | 38 | graph knowledge paths | 74.0% | 79.1% | 67.6% | 20.9% |
| *Klebsiella aerogenes* | 38 | graph paths + solo evidence | 79.4% | 74.3% | 85.8% | 25.7% |
| *Klebsiella pneumoniae* | 643 | gene statistics, no graph | 69.5% | 91.9% | 16.6% | 8.1% |
| *Klebsiella pneumoniae* | 643 | vector similarity, 15 nearest training isolates | 68.5% | 66.0% | 74.3% | 34.0% |
| *Klebsiella pneumoniae* | 643 | flat lookup (NCBI class string match) | 44.3% | 26.6% | 86.0% | 73.4% |
| *Klebsiella pneumoniae* | 643 | graph knowledge paths | 74.7% | 96.1% | 24.4% | 3.9% |
| *Klebsiella pneumoniae* | 643 | graph paths + solo evidence | 85.4% | 91.8% | 70.2% | 8.2% |
| *Klebsiella quasipneumoniae* | 20 | gene statistics, no graph | 41.8% | 78.9% | 28.2% | 21.1% |
| *Klebsiella quasipneumoniae* | 20 | vector similarity, 15 nearest training isolates | 78.7% | 34.2% | 95.1% | 65.8% |
| *Klebsiella quasipneumoniae* | 20 | flat lookup (NCBI class string match) | 79.4% | 26.3% | 99.0% | 73.7% |
| *Klebsiella quasipneumoniae* | 20 | graph knowledge paths | 41.8% | 86.8% | 25.2% | 13.2% |
| *Klebsiella quasipneumoniae* | 20 | graph paths + solo evidence | 49.6% | 84.2% | 36.9% | 15.8% |
| *Klebsiella variicola* | 9 | gene statistics, no graph | 42.1% | 93.6% | 23.7% | 6.4% |
| *Klebsiella variicola* | 9 | vector similarity, 15 nearest training isolates | 74.7% | 23.4% | 93.1% | 76.6% |
| *Klebsiella variicola* | 9 | flat lookup (NCBI class string match) | 74.2% | 17.0% | 94.7% | 83.0% |
| *Klebsiella variicola* | 9 | graph knowledge paths | 43.8% | 93.6% | 26.0% | 6.4% |
| *Klebsiella variicola* | 9 | graph paths + solo evidence | 46.1% | 93.6% | 29.0% | 6.4% |

## Per antibiotic (accuracy, very major error), drugs with >= 30 test calls

| Antibiotic | n | gene statistics, no graph | vector similarity, 15 nearest training isolates | flat lookup (NCBI class string match) | graph knowledge paths | graph paths + solo evidence |
|---|---|---|---|---|---|---|
| trimethoprim-sulfamethoxazole | 1846 | 69% / 0% | 85% / 15% | 89% / 5% | 88% / 2% | 89% / 15% |
| ciprofloxacin | 1841 | 75% / 0% | 87% / 13% | 42% / 93% | 79% / 1% | 92% / 5% |
| cefepime | 1735 | 47% / 0% | 72% / 20% | 61% / 100% | 39% / 0% | 67% / 3% |
| ampicillin | 1707 | 91% / 0% | 90% / 7% | 23% / 87% | 85% / 0% | 91% / 9% |
| ertapenem | 1583 | 56% / 1% | 89% / 21% | 94% / 5% | 24% / 1% | 93% / 6% |
| meropenem | 1513 | 59% / 1% | 92% / 18% | 93% / 4% | 23% / 1% | 96% / 6% |
| ceftriaxone | 1424 | 92% / 1% | 77% / 24% | 14% / 100% | 86% / 0% | 95% / 3% |
| gentamicin | 1409 | 51% / 1% | 77% / 36% | 95% / 8% | 83% / 6% | 93% / 8% |
| amoxicillin-clavulanic acid | 1372 | 66% / 1% | 80% / 26% | 48% / 99% | 53% / 6% | 80% / 29% |
| piperacillin-tazobactam | 1334 | 50% / 2% | 83% / 28% | 62% / 99% | 38% / 8% | 83% / 36% |
| cefoxitin | 1322 | 52% / 0% | 78% / 35% | 58% / 100% | 42% / 0% | 78% / 14% |
| ceftazidime | 1312 | 70% / 0% | 75% / 17% | 32% / 100% | 68% / 0% | 79% / 3% |
| tobramycin | 1302 | 51% / 0% | 89% / 16% | 88% / 29% | 96% / 4% | 96% / 4% |
| amikacin | 1248 | 81% / 15% | 91% / 43% | 68% / 32% | 62% / 7% | 94% / 22% |
| levofloxacin | 1204 | 75% / 0% | 79% / 26% | 39% / 93% | 76% / 0% | 81% / 20% |
| imipenem | 1130 | 59% / 1% | 92% / 13% | 94% / 1% | 23% / 0% | 93% / 3% |
| tetracycline | 942 | 64% / 0% | 77% / 21% | 89% / 9% | 89% / 9% | 92% / 9% |
| cefazolin | 650 | 88% / 0% | 70% / 30% | 13% / 100% | 87% / 0% | 94% / 2% |
| cefalotin | 571 | 86% / 0% | 49% / 58% | 14% / 100% | 86% / 0% | 87% / 1% |
| ampicillin-sulbactam | 529 | 55% / 0% | 65% / 58% | 45% / 100% | 56% / 1% | 85% / 9% |
| nitrofurantoin | 460 | 41% / 2% | 80% / 52% | 87% / 29% | 87% / 29% | 87% / 29% |
| cefalexin | 420 | 87% / 9% | 16% / 91% | 10% / 100% | 90% / 0% | 94% / 2% |
| ceftiofur | 417 | 92% / 3% | 12% / 99% | 11% / 100% | 89% / 0% | 95% / 3% |
| marbofloxacin | 416 | 80% / 0% | 33% / 85% | 29% / 93% | 79% / 1% | 79% / 1% |
| enrofloxacin | 415 | 91% / 1% | 23% / 86% | 17% / 94% | 90% / 1% | 90% / 1% |
| ticarcillin-clavulanic acid | 411 | 87% / 0% | 36% / 74% | 13% / 100% | 85% / 3% | 85% / 3% |
| polymyxin B | 406 | 50% / 11% | 56% / 80% | 50% / 100% | 62% / 74% | 62% / 74% |
| neomycin | 403 | 78% / 100% | 78% / 100% | 83% / 63% | 47% / 10% | 47% / 10% |
| florfenicol | 403 | 8% / 100% | 9% / 99% | 66% / 33% | 78% / 18% | 78% / 18% |
| cefoperazone | 403 | 12% / 100% | 12% / 100% | 12% / 100% | 88% / 0% | 88% / 0% |
| ceftolozane-tazobactam | 275 | 65% / 0% | 80% / 26% | 37% / 100% | 62% / 3% | 83% / 8% |
| aztreonam | 258 | 86% / 0% | 82% / 13% | 25% / 89% | 84% / 1% | 52% / 54% |
| chloramphenicol | 229 | 87% / 12% | 86% / 55% | 93% / 18% | 23% / 0% | 94% / 18% |
| streptomycin | 223 | 62% / 0% | 86% / 29% | 73% / 4% | 73% / 4% | 91% / 5% |
| cefotaxime | 216 | 68% / 0% | 93% / 5% | 32% / 100% | 68% / 0% | 98% / 1% |
| sulfisoxazole | 205 | 84% / 3% | 70% / 43% | 90% / 14% | 90% / 14% | 90% / 14% |
| nalidixic acid | 205 | 91% / 0% | 98% / 0% | 99% / 100% | 97% / 0% | 100% / 0% |
| azithromycin | 205 | 100% / 0% | 99% / 100% | 96% / 0% | 96% / 0% | 100% / 0% |
| cefpodoxime | 171 | 65% / 0% | 35% / 100% | 35% / 100% | 65% / 0% | 65% / 0% |
| tigecycline | 63 | 92% / 83% | 90% / 83% | 60% / 17% | 60% / 17% | 89% / 100% |
| doxycycline | 51 | 82% / 0% | 29% / 83% | 71% / 33% | 18% / 100% | 18% / 100% |
| colistin | 49 | 65% / 23% | 47% / 65% | 92% / 13% | 92% / 13% | 92% / 13% |
| doripenem | 45 | 47% / 0% | 71% / 25% | 89% / 0% | 49% / 0% | 87% / 0% |
| linezolid | 38 | 100% / nan% | 100% / nan% | 100% / nan% | 100% / nan% | 100% / nan% |
| vancomycin | 35 | 86% / 100% | 86% / 100% | 86% / 100% | 77% / 100% | 77% / 100% |
| erythromycin | 32 | 97% / 0% | 6% / 97% | 28% / 74% | 28% / 74% | 28% / 74% |
| daptomycin | 31 | 84% / 100% | 84% / 100% | 84% / 100% | 84% / 100% | 84% / 100% |
