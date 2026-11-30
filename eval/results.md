# Held-out evaluation

Test isolates: 710 (split by BioProject). Truth = lab AST; I counted as non-susceptible. Very major error = truly resistant called susceptible.

| Method | Calls | Accuracy | Sensitivity | Specificity | Very major error | Major error |
|---|---|---|---|---|---|---|
| gene statistics, no graph | 12130 | 60.1% | 80.8% | 15.6% | 19.2% | 84.4% |
| vector similarity, 15 nearest training isolates | 12130 | 69.1% | 66.7% | 74.2% | 33.3% | 25.8% |
| flat lookup (NCBI class string match) | 12130 | 45.6% | 26.1% | 87.5% | 73.9% | 12.5% |
| graph knowledge paths | 12130 | 73.8% | 95.3% | 27.8% | 4.7% | 72.2% |
| graph paths + solo evidence | 12130 | 84.6% | 92.8% | 67.1% | 7.2% | 32.9% |

## Per species

| Species | Isolates | Method | Accuracy | Sensitivity | Specificity | Very major error |
|---|---|---|---|---|---|---|
| *Klebsiella aerogenes* | 38 | gene statistics, no graph | 56.0% | 88.2% | 15.2% | 11.8% |
| *Klebsiella aerogenes* | 38 | vector similarity, 15 nearest training isolates | 71.9% | 59.1% | 88.2% | 40.9% |
| *Klebsiella aerogenes* | 38 | flat lookup (NCBI class string match) | 51.9% | 16.3% | 97.0% | 83.7% |
| *Klebsiella aerogenes* | 38 | graph knowledge paths | 74.0% | 79.1% | 67.6% | 20.9% |
| *Klebsiella aerogenes* | 38 | graph paths + solo evidence | 80.0% | 75.9% | 85.1% | 24.1% |
| *Klebsiella pneumoniae* | 643 | gene statistics, no graph | 60.9% | 80.4% | 15.0% | 19.6% |
| *Klebsiella pneumoniae* | 643 | vector similarity, 15 nearest training isolates | 68.7% | 67.4% | 71.7% | 32.6% |
| *Klebsiella pneumoniae* | 643 | flat lookup (NCBI class string match) | 44.3% | 26.6% | 86.0% | 73.4% |
| *Klebsiella pneumoniae* | 643 | graph knowledge paths | 74.7% | 96.1% | 24.4% | 3.9% |
| *Klebsiella pneumoniae* | 643 | graph paths + solo evidence | 86.0% | 93.7% | 68.1% | 6.3% |
| *Klebsiella quasipneumoniae* | 20 | gene statistics, no graph | 41.8% | 78.9% | 28.2% | 21.1% |
| *Klebsiella quasipneumoniae* | 20 | vector similarity, 15 nearest training isolates | 77.3% | 34.2% | 93.2% | 65.8% |
| *Klebsiella quasipneumoniae* | 20 | flat lookup (NCBI class string match) | 79.4% | 26.3% | 99.0% | 73.7% |
| *Klebsiella quasipneumoniae* | 20 | graph knowledge paths | 41.8% | 86.8% | 25.2% | 13.2% |
| *Klebsiella quasipneumoniae* | 20 | graph paths + solo evidence | 46.8% | 84.2% | 33.0% | 15.8% |
| *Klebsiella variicola* | 9 | gene statistics, no graph | 41.6% | 93.6% | 22.9% | 6.4% |
| *Klebsiella variicola* | 9 | vector similarity, 15 nearest training isolates | 74.2% | 29.8% | 90.1% | 70.2% |
| *Klebsiella variicola* | 9 | flat lookup (NCBI class string match) | 74.2% | 17.0% | 94.7% | 83.0% |
| *Klebsiella variicola* | 9 | graph knowledge paths | 43.8% | 93.6% | 26.0% | 6.4% |
| *Klebsiella variicola* | 9 | graph paths + solo evidence | 46.1% | 93.6% | 29.0% | 6.4% |

## Per antibiotic (accuracy, very major error), drugs with >= 30 test calls

| Antibiotic | n | gene statistics, no graph | vector similarity, 15 nearest training isolates | flat lookup (NCBI class string match) | graph knowledge paths | graph paths + solo evidence |
|---|---|---|---|---|---|---|
| trimethoprim-sulfamethoxazole | 622 | 63% / 0% | 84% / 6% | 91% / 5% | 86% / 3% | 89% / 6% |
| ciprofloxacin | 615 | 72% / 0% | 84% / 12% | 30% / 95% | 73% / 0% | 92% / 3% |
| cefepime | 615 | 57% / 0% | 74% / 8% | 43% / 100% | 57% / 0% | 76% / 4% |
| ertapenem | 598 | 45% / 0% | 79% / 13% | 92% / 2% | 49% / 1% | 84% / 2% |
| amikacin | 558 | 57% / 3% | 81% / 46% | 57% / 34% | 59% / 7% | 91% / 20% |
| meropenem | 548 | 46% / 0% | 78% / 18% | 89% / 3% | 50% / 1% | 84% / 3% |
| ceftriaxone | 530 | 95% / 0% | 90% / 8% | 5% / 100% | 95% / 0% | 95% / 2% |
| ceftazidime | 514 | 87% / 0% | 87% / 7% | 13% / 100% | 87% / 0% | 89% / 2% |
| gentamicin | 513 | 45% / 0% | 68% / 22% | 93% / 7% | 71% / 3% | 88% / 7% |
| piperacillin-tazobactam | 505 | 75% / 0% | 80% / 16% | 25% / 100% | 69% / 11% | 75% / 15% |
| cefoxitin | 496 | 64% / 0% | 74% / 25% | 36% / 100% | 64% / 0% | 73% / 8% |
| amoxicillin-clavulanic acid | 496 | 82% / 0% | 80% / 16% | 18% / 100% | 77% / 10% | 79% / 17% |
| ampicillin | 485 | 97% / 0% | 94% / 4% | 8% / 94% | 97% / 1% | 97% / 1% |
| tobramycin | 433 | 53% / 0% | 86% / 5% | 86% / 24% | 95% / 4% | 95% / 4% |
| imipenem | 409 | 51% / 0% | 80% / 14% | 90% / 0% | 52% / 0% | 86% / 1% |
| levofloxacin | 343 | 59% / 0% | 75% / 33% | 43% / 93% | 60% / 0% | 81% / 8% |
| ticarcillin-clavulanic acid | 272 | 94% / 0% | 36% / 67% | 6% / 100% | 92% / 4% | 92% / 4% |
| cefalotin | 272 | 93% / 0% | 72% / 29% | 7% / 100% | 93% / 0% | 96% / 2% |
| cefalexin | 270 | 6% / 100% | 15% / 90% | 6% / 100% | 94% / 0% | 94% / 0% |
| polymyxin B | 269 | 58% / 14% | 43% / 78% | 36% / 100% | 47% / 82% | 47% / 82% |
| neomycin | 266 | 71% / 100% | 71% / 100% | 80% / 58% | 42% / 6% | 42% / 6% |
| marbofloxacin | 266 | 21% / 100% | 27% / 90% | 23% / 97% | 80% / 0% | 80% / 0% |
| florfenicol | 266 | 5% / 100% | 5% / 100% | 88% / 7% | 94% / 1% | 94% / 1% |
| enrofloxacin | 266 | 9% / 100% | 18% / 90% | 11% / 98% | 91% / 0% | 91% / 0% |
| ceftiofur | 266 | 6% / 100% | 6% / 100% | 6% / 100% | 94% / 0% | 94% / 0% |
| cefoperazone | 266 | 7% / 100% | 7% / 100% | 7% / 100% | 93% / 0% | 93% / 0% |
| tetracycline | 232 | 61% / 0% | 68% / 27% | 79% / 25% | 79% / 25% | 79% / 25% |
| ceftolozane-tazobactam | 183 | 87% / 0% | 80% / 19% | 13% / 100% | 86% / 4% | 88% / 7% |
| ampicillin-sulbactam | 126 | 40% / 0% | 83% / 24% | 60% / 100% | 38% / 6% | 76% / 18% |
| aztreonam | 121 | 87% / 0% | 84% / 8% | 13% / 100% | 86% / 2% | 86% / 2% |
| cefazolin | 120 | 93% / 0% | 86% / 10% | 7% / 100% | 93% / 0% | 93% / 2% |
| nitrofurantoin | 116 | 86% / 0% | 66% / 25% | 78% / 14% | 78% / 14% | 78% / 14% |
| tigecycline | 32 | 88% / 80% | 81% / 100% | 25% / 0% | 25% / 0% | 78% / 100% |
| cefotaxime | 31 | 84% / 0% | 87% / 8% | 16% / 100% | 84% / 0% | 94% / 0% |
