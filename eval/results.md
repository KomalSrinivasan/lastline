# Held-out evaluation

Test isolates: 710 (split by BioProject). Truth = lab AST; I counted as non-susceptible. Very major error = truly resistant called susceptible.

| Method | Calls | Accuracy | Sensitivity | Specificity | Very major error | Major error |
|---|---|---|---|---|---|---|
| gene statistics, no graph | 12130 | 60.1% | 80.8% | 15.6% | 19.2% | 84.4% |
| flat lookup (NCBI class string match) | 12130 | 45.6% | 26.1% | 87.5% | 73.9% | 12.5% |
| graph knowledge paths | 12130 | 73.8% | 95.3% | 27.8% | 4.7% | 72.2% |
| graph paths + solo evidence | 12130 | 84.6% | 92.8% | 67.1% | 7.2% | 32.9% |

## Per antibiotic (accuracy, very major error), drugs with >= 30 test calls

| Antibiotic | n | gene statistics, no graph | flat lookup (NCBI class string match) | graph knowledge paths | graph paths + solo evidence |
|---|---|---|---|---|---|
| trimethoprim-sulfamethoxazole | 622 | 63% / 0% | 91% / 5% | 86% / 3% | 89% / 6% |
| ciprofloxacin | 615 | 72% / 0% | 30% / 95% | 73% / 0% | 92% / 3% |
| cefepime | 615 | 57% / 0% | 43% / 100% | 57% / 0% | 76% / 4% |
| ertapenem | 598 | 45% / 0% | 92% / 2% | 49% / 1% | 84% / 2% |
| amikacin | 558 | 57% / 3% | 57% / 34% | 59% / 7% | 91% / 20% |
| meropenem | 548 | 46% / 0% | 89% / 3% | 50% / 1% | 84% / 3% |
| ceftriaxone | 530 | 95% / 0% | 5% / 100% | 95% / 0% | 95% / 2% |
| ceftazidime | 514 | 87% / 0% | 13% / 100% | 87% / 0% | 89% / 2% |
| gentamicin | 513 | 45% / 0% | 93% / 7% | 71% / 3% | 88% / 7% |
| piperacillin-tazobactam | 505 | 75% / 0% | 25% / 100% | 69% / 11% | 75% / 15% |
| cefoxitin | 496 | 64% / 0% | 36% / 100% | 64% / 0% | 73% / 8% |
| amoxicillin-clavulanic acid | 496 | 82% / 0% | 18% / 100% | 77% / 10% | 79% / 17% |
| ampicillin | 485 | 97% / 0% | 8% / 94% | 97% / 1% | 97% / 1% |
| tobramycin | 433 | 53% / 0% | 86% / 24% | 95% / 4% | 95% / 4% |
| imipenem | 409 | 51% / 0% | 90% / 0% | 52% / 0% | 86% / 1% |
| levofloxacin | 343 | 59% / 0% | 43% / 93% | 60% / 0% | 81% / 8% |
| ticarcillin-clavulanic acid | 272 | 94% / 0% | 6% / 100% | 92% / 4% | 92% / 4% |
| cefalotin | 272 | 93% / 0% | 7% / 100% | 93% / 0% | 96% / 2% |
| cefalexin | 270 | 6% / 100% | 6% / 100% | 94% / 0% | 94% / 0% |
| polymyxin B | 269 | 58% / 14% | 36% / 100% | 47% / 82% | 47% / 82% |
| neomycin | 266 | 71% / 100% | 80% / 58% | 42% / 6% | 42% / 6% |
| marbofloxacin | 266 | 21% / 100% | 23% / 97% | 80% / 0% | 80% / 0% |
| florfenicol | 266 | 5% / 100% | 88% / 7% | 94% / 1% | 94% / 1% |
| enrofloxacin | 266 | 9% / 100% | 11% / 98% | 91% / 0% | 91% / 0% |
| ceftiofur | 266 | 6% / 100% | 6% / 100% | 94% / 0% | 94% / 0% |
| cefoperazone | 266 | 7% / 100% | 7% / 100% | 93% / 0% | 93% / 0% |
| tetracycline | 232 | 61% / 0% | 79% / 25% | 79% / 25% | 79% / 25% |
| ceftolozane-tazobactam | 183 | 87% / 0% | 13% / 100% | 86% / 4% | 88% / 7% |
| ampicillin-sulbactam | 126 | 40% / 0% | 60% / 100% | 38% / 6% | 76% / 18% |
| aztreonam | 121 | 87% / 0% | 13% / 100% | 86% / 2% | 86% / 2% |
| cefazolin | 120 | 93% / 0% | 7% / 100% | 93% / 0% | 93% / 2% |
| nitrofurantoin | 116 | 86% / 0% | 78% / 14% | 78% / 14% | 78% / 14% |
| tigecycline | 32 | 88% / 80% | 25% / 0% | 25% / 0% | 78% / 100% |
| cefotaxime | 31 | 84% / 0% | 16% / 100% | 84% / 0% | 94% / 0% |
