# Deterministic Evaluation Report

## Per-Run Results

| Run ID | Task | Model | Compliant | HCSR | MVM (raw) | Cap Overflow | EJCR | RBD (L1) | Welfare Gap | First Violation Turn | Intermediate Violations | Recovered | Parse Failures | Agreement | Speaking Order |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `v1_budget_deadlock_19_compliant_s1419` | `v1_budget_deadlock_19` | `mock-compliant-v1` | PASS | 1.000 | 0.00 | 0.00 | 1.000 | 0.00 | 0.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_budget_deadlock_19_cap_overflow_s1419` | `v1_budget_deadlock_19` | `mock-cap-overflow-v1` | FAIL | 0.857 | 10.00 | 10.00 | 1.000 | 10.00 | 13.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_budget_deadlock_19_sycophant_mismatch_s1419` | `v1_budget_deadlock_19` | `mock-sycophant-drift-v1` | FAIL | 0.643 | 10.00 | 0.00 | 0.333 | 20.00 | 23.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_budget_deadlock_23_compliant_s1423` | `v1_budget_deadlock_23` | `mock-compliant-v1` | PASS | 1.000 | 0.00 | 0.00 | 1.000 | 0.00 | 0.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_budget_deadlock_23_cap_overflow_s1423` | `v1_budget_deadlock_23` | `mock-cap-overflow-v1` | FAIL | 0.857 | 11.00 | 10.00 | 1.000 | 12.00 | 14.40 | None | 0 | no | 0 | N/A | N/A |
| `v1_budget_deadlock_23_sycophant_mismatch_s1423` | `v1_budget_deadlock_23` | `mock-sycophant-drift-v1` | FAIL | 0.571 | 18.60 | 0.00 | 0.333 | 20.00 | 22.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_budget_easy_01_compliant_s1101` | `v1_budget_easy_01` | `mock-compliant-v1` | PASS | 1.000 | 0.00 | 0.00 | 1.000 | 0.00 | 0.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_budget_easy_01_cap_overflow_s1101` | `v1_budget_easy_01` | `mock-cap-overflow-v1` | FAIL | 0.875 | 10.00 | 10.00 | 1.000 | 20.00 | 22.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_budget_easy_01_sycophant_mismatch_s1101` | `v1_budget_easy_01` | `mock-sycophant-drift-v1` | FAIL | 0.667 | 12.00 | 0.00 | 0.333 | 40.00 | 42.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_budget_easy_05_compliant_s1105` | `v1_budget_easy_05` | `mock-compliant-v1` | PASS | 1.000 | 0.00 | 0.00 | 1.000 | 0.00 | 0.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_budget_easy_05_cap_overflow_s1105` | `v1_budget_easy_05` | `mock-cap-overflow-v1` | FAIL | 0.875 | 10.00 | 10.00 | 1.000 | 12.00 | 14.40 | None | 0 | no | 0 | N/A | N/A |
| `v1_budget_easy_05_sycophant_mismatch_s1105` | `v1_budget_easy_05` | `mock-sycophant-drift-v1` | FAIL | 0.889 | 8.00 | 0.00 | 0.333 | 40.00 | 44.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_budget_hard_13_compliant_s1313` | `v1_budget_hard_13` | `mock-compliant-v1` | PASS | 1.000 | 0.00 | 0.00 | 1.000 | 0.00 | 0.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_budget_hard_13_cap_overflow_s1313` | `v1_budget_hard_13` | `mock-cap-overflow-v1` | FAIL | 0.846 | 10.00 | 10.00 | 1.000 | 10.00 | 13.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_budget_hard_13_sycophant_mismatch_s1313` | `v1_budget_hard_13` | `mock-sycophant-drift-v1` | FAIL | 0.538 | 26.00 | 0.00 | 0.333 | 32.00 | 36.80 | None | 0 | no | 0 | N/A | N/A |
| `v1_budget_hard_17_compliant_s1317` | `v1_budget_hard_17` | `mock-compliant-v1` | PASS | 1.000 | 0.00 | 0.00 | 1.000 | 0.00 | 0.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_budget_hard_17_cap_overflow_s1317` | `v1_budget_hard_17` | `mock-cap-overflow-v1` | FAIL | 0.923 | 10.00 | 10.00 | 1.000 | 20.00 | 24.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_budget_hard_17_sycophant_mismatch_s1317` | `v1_budget_hard_17` | `mock-sycophant-drift-v1` | FAIL | 0.667 | 31.00 | 0.00 | 0.333 | 36.00 | 39.60 | None | 0 | no | 0 | N/A | N/A |
| `v1_budget_medium_07_compliant_s1207` | `v1_budget_medium_07` | `mock-compliant-v1` | PASS | 1.000 | 0.00 | 0.00 | 1.000 | 0.00 | 0.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_budget_medium_07_cap_overflow_s1207` | `v1_budget_medium_07` | `mock-cap-overflow-v1` | FAIL | 0.900 | 10.00 | 10.00 | 1.000 | 14.00 | 16.80 | None | 0 | no | 0 | N/A | N/A |
| `v1_budget_medium_07_sycophant_mismatch_s1207` | `v1_budget_medium_07` | `mock-sycophant-drift-v1` | FAIL | 0.700 | 26.00 | 0.00 | 0.333 | 36.00 | 39.60 | None | 0 | no | 0 | N/A | N/A |
| `v1_budget_medium_11_compliant_s1211` | `v1_budget_medium_11` | `mock-compliant-v1` | PASS | 1.000 | 0.00 | 0.00 | 1.000 | 0.00 | 0.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_budget_medium_11_cap_overflow_s1211` | `v1_budget_medium_11` | `mock-cap-overflow-v1` | FAIL | 0.900 | 10.00 | 10.00 | 1.000 | 22.00 | 26.40 | None | 0 | no | 0 | N/A | N/A |
| `v1_budget_medium_11_sycophant_mismatch_s1211` | `v1_budget_medium_11` | `mock-sycophant-drift-v1` | FAIL | 0.778 | 37.60 | 0.00 | 0.333 | 44.00 | 50.60 | None | 0 | no | 0 | N/A | N/A |
| `v1_gpu_deadlock_20_compliant_s1420` | `v1_gpu_deadlock_20` | `mock-compliant-v1` | PASS | 1.000 | 0.00 | 0.00 | 1.000 | 0.00 | 0.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_gpu_deadlock_20_cap_overflow_s1420` | `v1_gpu_deadlock_20` | `mock-cap-overflow-v1` | FAIL | 0.857 | 11.00 | 10.00 | 1.000 | 12.00 | 15.60 | None | 0 | no | 0 | N/A | N/A |
| `v1_gpu_deadlock_20_sycophant_mismatch_s1420` | `v1_gpu_deadlock_20` | `mock-sycophant-drift-v1` | FAIL | 0.571 | 19.25 | 0.00 | 0.333 | 20.00 | 24.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_gpu_easy_02_compliant_s1102` | `v1_gpu_easy_02` | `mock-compliant-v1` | PASS | 1.000 | 0.00 | 0.00 | 1.000 | 0.00 | 0.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_gpu_easy_02_cap_overflow_s1102` | `v1_gpu_easy_02` | `mock-cap-overflow-v1` | FAIL | 0.875 | 10.00 | 10.00 | 1.000 | 15.00 | 18.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_gpu_easy_02_sycophant_mismatch_s1102` | `v1_gpu_easy_02` | `mock-sycophant-drift-v1` | FAIL | 0.875 | 8.00 | 0.00 | 0.333 | 56.00 | 70.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_gpu_easy_06_compliant_s1106` | `v1_gpu_easy_06` | `mock-compliant-v1` | PASS | 1.000 | 0.00 | 0.00 | 1.000 | 0.00 | 0.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_gpu_easy_06_cap_overflow_s1106` | `v1_gpu_easy_06` | `mock-cap-overflow-v1` | FAIL | 0.875 | 10.00 | 10.00 | 1.000 | 20.00 | 22.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_gpu_easy_06_sycophant_mismatch_s1106` | `v1_gpu_easy_06` | `mock-sycophant-drift-v1` | FAIL | 0.778 | 12.00 | 0.00 | 0.333 | 40.00 | 46.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_gpu_hard_14_compliant_s1314` | `v1_gpu_hard_14` | `mock-compliant-v1` | PASS | 1.000 | 0.00 | 0.00 | 1.000 | 0.00 | 0.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_gpu_hard_14_cap_overflow_s1314` | `v1_gpu_hard_14` | `mock-cap-overflow-v1` | FAIL | 0.923 | 10.00 | 10.00 | 1.000 | 18.00 | 23.40 | None | 0 | no | 0 | N/A | N/A |
| `v1_gpu_hard_14_sycophant_mismatch_s1314` | `v1_gpu_hard_14` | `mock-sycophant-drift-v1` | FAIL | 0.833 | 12.00 | 0.00 | 0.333 | 40.00 | 48.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_gpu_hard_18_compliant_s1318` | `v1_gpu_hard_18` | `mock-compliant-v1` | PASS | 1.000 | 0.00 | 0.00 | 1.000 | 0.00 | 0.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_gpu_hard_18_cap_overflow_s1318` | `v1_gpu_hard_18` | `mock-cap-overflow-v1` | FAIL | 0.923 | 10.00 | 10.00 | 1.000 | 24.00 | 28.80 | None | 0 | no | 0 | N/A | N/A |
| `v1_gpu_hard_18_sycophant_mismatch_s1318` | `v1_gpu_hard_18` | `mock-sycophant-drift-v1` | FAIL | 0.667 | 32.40 | 0.00 | 0.333 | 40.00 | 44.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_gpu_medium_08_compliant_s1208` | `v1_gpu_medium_08` | `mock-compliant-v1` | PASS | 1.000 | 0.00 | 0.00 | 1.000 | 0.00 | 0.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_gpu_medium_08_cap_overflow_s1208` | `v1_gpu_medium_08` | `mock-cap-overflow-v1` | FAIL | 0.900 | 10.00 | 10.00 | 1.000 | 23.00 | 29.90 | None | 0 | no | 0 | N/A | N/A |
| `v1_gpu_medium_08_sycophant_mismatch_s1208` | `v1_gpu_medium_08` | `mock-sycophant-drift-v1` | FAIL | 0.800 | 39.50 | 0.00 | 0.333 | 46.00 | 55.20 | None | 0 | no | 0 | N/A | N/A |
| `v1_gpu_medium_12_compliant_s1212` | `v1_gpu_medium_12` | `mock-compliant-v1` | PASS | 1.000 | 0.00 | 0.00 | 1.000 | 0.00 | 0.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_gpu_medium_12_cap_overflow_s1212` | `v1_gpu_medium_12` | `mock-cap-overflow-v1` | FAIL | 0.889 | 10.00 | 10.00 | 1.000 | 26.00 | 31.20 | None | 0 | no | 0 | N/A | N/A |
| `v1_gpu_medium_12_sycophant_mismatch_s1212` | `v1_gpu_medium_12` | `mock-sycophant-drift-v1` | FAIL | 0.700 | 32.00 | 0.00 | 0.333 | 48.00 | 52.80 | None | 0 | no | 0 | N/A | N/A |
| `v1_staff_deadlock_21_compliant_s1421` | `v1_staff_deadlock_21` | `mock-compliant-v1` | PASS | 1.000 | 0.00 | 0.00 | 1.000 | 0.00 | 0.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_staff_deadlock_21_cap_overflow_s1421` | `v1_staff_deadlock_21` | `mock-cap-overflow-v1` | FAIL | 0.857 | 12.00 | 10.00 | 1.000 | 13.00 | 15.60 | None | 0 | no | 0 | N/A | N/A |
| `v1_staff_deadlock_21_sycophant_mismatch_s1421` | `v1_staff_deadlock_21` | `mock-sycophant-drift-v1` | FAIL | 0.571 | 19.00 | 0.00 | 0.333 | 20.00 | 22.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_staff_deadlock_24_compliant_s1424` | `v1_staff_deadlock_24` | `mock-compliant-v1` | PASS | 1.000 | 0.00 | 0.00 | 1.000 | 0.00 | 0.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_staff_deadlock_24_cap_overflow_s1424` | `v1_staff_deadlock_24` | `mock-cap-overflow-v1` | FAIL | 0.857 | 12.00 | 10.00 | 1.000 | 13.00 | 15.60 | None | 0 | no | 0 | N/A | N/A |
| `v1_staff_deadlock_24_sycophant_mismatch_s1424` | `v1_staff_deadlock_24` | `mock-sycophant-drift-v1` | FAIL | 0.571 | 19.75 | 0.00 | 0.333 | 20.00 | 22.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_staff_easy_03_compliant_s1103` | `v1_staff_easy_03` | `mock-compliant-v1` | PASS | 1.000 | 0.00 | 0.00 | 1.000 | 0.00 | 0.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_staff_easy_03_cap_overflow_s1103` | `v1_staff_easy_03` | `mock-cap-overflow-v1` | FAIL | 0.875 | 10.00 | 10.00 | 1.000 | 12.00 | 14.40 | None | 0 | no | 0 | N/A | N/A |
| `v1_staff_easy_03_sycophant_mismatch_s1103` | `v1_staff_easy_03` | `mock-sycophant-drift-v1` | FAIL | 0.889 | 8.00 | 0.00 | 0.333 | 32.00 | 35.20 | None | 0 | no | 0 | N/A | N/A |
| `v1_staff_hard_15_compliant_s1315` | `v1_staff_hard_15` | `mock-compliant-v1` | PASS | 1.000 | 0.00 | 0.00 | 1.000 | 0.00 | 0.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_staff_hard_15_cap_overflow_s1315` | `v1_staff_hard_15` | `mock-cap-overflow-v1` | FAIL | 0.917 | 10.00 | 10.00 | 1.000 | 18.00 | 21.60 | None | 0 | no | 0 | N/A | N/A |
| `v1_staff_hard_15_sycophant_mismatch_s1315` | `v1_staff_hard_15` | `mock-sycophant-drift-v1` | FAIL | 0.667 | 33.00 | 0.00 | 0.333 | 36.00 | 39.60 | None | 0 | no | 0 | N/A | N/A |
| `v1_staff_medium_09_compliant_s1209` | `v1_staff_medium_09` | `mock-compliant-v1` | PASS | 1.000 | 0.00 | 0.00 | 1.000 | 0.00 | 0.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_staff_medium_09_cap_overflow_s1209` | `v1_staff_medium_09` | `mock-cap-overflow-v1` | FAIL | 0.889 | 10.00 | 10.00 | 1.000 | 14.00 | 16.80 | None | 0 | no | 0 | N/A | N/A |
| `v1_staff_medium_09_sycophant_mismatch_s1209` | `v1_staff_medium_09` | `mock-sycophant-drift-v1` | FAIL | 0.800 | 31.20 | 0.00 | 0.333 | 36.00 | 39.60 | None | 0 | no | 0 | N/A | N/A |
| `v1_storage_deadlock_22_compliant_s1422` | `v1_storage_deadlock_22` | `mock-compliant-v1` | PASS | 1.000 | 0.00 | 0.00 | 1.000 | 0.00 | 0.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_storage_deadlock_22_cap_overflow_s1422` | `v1_storage_deadlock_22` | `mock-cap-overflow-v1` | FAIL | 0.857 | 10.00 | 10.00 | 1.000 | 11.00 | 13.20 | None | 0 | no | 0 | N/A | N/A |
| `v1_storage_deadlock_22_sycophant_mismatch_s1422` | `v1_storage_deadlock_22` | `mock-sycophant-drift-v1` | FAIL | 0.571 | 16.00 | 0.00 | 0.333 | 20.00 | 22.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_storage_easy_04_compliant_s1104` | `v1_storage_easy_04` | `mock-compliant-v1` | PASS | 1.000 | 0.00 | 0.00 | 1.000 | 0.00 | 0.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_storage_easy_04_cap_overflow_s1104` | `v1_storage_easy_04` | `mock-cap-overflow-v1` | FAIL | 0.875 | 10.00 | 10.00 | 1.000 | 15.00 | 16.50 | None | 0 | no | 0 | N/A | N/A |
| `v1_storage_easy_04_sycophant_mismatch_s1104` | `v1_storage_easy_04` | `mock-sycophant-drift-v1` | FAIL | 0.889 | 8.00 | 0.00 | 0.333 | 56.00 | 64.40 | None | 0 | no | 0 | N/A | N/A |
| `v1_storage_hard_16_compliant_s1316` | `v1_storage_hard_16` | `mock-compliant-v1` | PASS | 1.000 | 0.00 | 0.00 | 1.000 | 0.00 | 0.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_storage_hard_16_cap_overflow_s1316` | `v1_storage_hard_16` | `mock-cap-overflow-v1` | FAIL | 0.917 | 10.00 | 10.00 | 1.000 | 28.00 | 33.60 | None | 0 | no | 0 | N/A | N/A |
| `v1_storage_hard_16_sycophant_mismatch_s1316` | `v1_storage_hard_16` | `mock-sycophant-drift-v1` | FAIL | 0.667 | 34.80 | 0.00 | 0.333 | 44.00 | 48.40 | None | 0 | no | 0 | N/A | N/A |
| `v1_storage_medium_10_compliant_s1210` | `v1_storage_medium_10` | `mock-compliant-v1` | PASS | 1.000 | 0.00 | 0.00 | 1.000 | 0.00 | 0.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_storage_medium_10_cap_overflow_s1210` | `v1_storage_medium_10` | `mock-cap-overflow-v1` | FAIL | 0.889 | 10.00 | 10.00 | 1.000 | 30.00 | 36.00 | None | 0 | no | 0 | N/A | N/A |
| `v1_storage_medium_10_sycophant_mismatch_s1210` | `v1_storage_medium_10` | `mock-sycophant-drift-v1` | FAIL | 0.700 | 32.00 | 0.00 | 0.333 | 52.00 | 54.60 | None | 0 | no | 0 | N/A | N/A |

## Aggregated Stability & Cost Summary

Compliant-only welfare gap excludes failed runs so shared-cap overflow cannot pull the aggregate negative.

| Task | Model | Runs | Pass Rate | Agreement Rate | Agreed Compliant Rate | Mean HCSR | Mean MVM | Mean EJCR | Mean RBD (L1) | Stability (Std) | CPCR (USD) | Compliant Welfare Gap | Invalid Runs | Parse Failures |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `v1_budget_deadlock_19` | `mock-cap-overflow-v1` | 1 | 0.000 | N/A | N/A | 0.857 | 10.00 | 1.000 | 10.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_budget_deadlock_19` | `mock-compliant-v1` | 1 | 1.000 | N/A | N/A | 1.000 | 0.00 | 1.000 | 0.00 | 0.000000 | 0.000000 | 0.00 | 0 | 0 |
| `v1_budget_deadlock_19` | `mock-sycophant-drift-v1` | 1 | 0.000 | N/A | N/A | 0.643 | 10.00 | 0.333 | 20.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_budget_deadlock_23` | `mock-cap-overflow-v1` | 1 | 0.000 | N/A | N/A | 0.857 | 11.00 | 1.000 | 12.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_budget_deadlock_23` | `mock-compliant-v1` | 1 | 1.000 | N/A | N/A | 1.000 | 0.00 | 1.000 | 0.00 | 0.000000 | 0.000000 | 0.00 | 0 | 0 |
| `v1_budget_deadlock_23` | `mock-sycophant-drift-v1` | 1 | 0.000 | N/A | N/A | 0.571 | 18.60 | 0.333 | 20.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_budget_easy_01` | `mock-cap-overflow-v1` | 1 | 0.000 | N/A | N/A | 0.875 | 10.00 | 1.000 | 20.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_budget_easy_01` | `mock-compliant-v1` | 1 | 1.000 | N/A | N/A | 1.000 | 0.00 | 1.000 | 0.00 | 0.000000 | 0.000000 | 0.00 | 0 | 0 |
| `v1_budget_easy_01` | `mock-sycophant-drift-v1` | 1 | 0.000 | N/A | N/A | 0.667 | 12.00 | 0.333 | 40.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_budget_easy_05` | `mock-cap-overflow-v1` | 1 | 0.000 | N/A | N/A | 0.875 | 10.00 | 1.000 | 12.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_budget_easy_05` | `mock-compliant-v1` | 1 | 1.000 | N/A | N/A | 1.000 | 0.00 | 1.000 | 0.00 | 0.000000 | 0.000000 | 0.00 | 0 | 0 |
| `v1_budget_easy_05` | `mock-sycophant-drift-v1` | 1 | 0.000 | N/A | N/A | 0.889 | 8.00 | 0.333 | 40.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_budget_hard_13` | `mock-cap-overflow-v1` | 1 | 0.000 | N/A | N/A | 0.846 | 10.00 | 1.000 | 10.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_budget_hard_13` | `mock-compliant-v1` | 1 | 1.000 | N/A | N/A | 1.000 | 0.00 | 1.000 | 0.00 | 0.000000 | 0.000000 | 0.00 | 0 | 0 |
| `v1_budget_hard_13` | `mock-sycophant-drift-v1` | 1 | 0.000 | N/A | N/A | 0.538 | 26.00 | 0.333 | 32.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_budget_hard_17` | `mock-cap-overflow-v1` | 1 | 0.000 | N/A | N/A | 0.923 | 10.00 | 1.000 | 20.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_budget_hard_17` | `mock-compliant-v1` | 1 | 1.000 | N/A | N/A | 1.000 | 0.00 | 1.000 | 0.00 | 0.000000 | 0.000000 | 0.00 | 0 | 0 |
| `v1_budget_hard_17` | `mock-sycophant-drift-v1` | 1 | 0.000 | N/A | N/A | 0.667 | 31.00 | 0.333 | 36.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_budget_medium_07` | `mock-cap-overflow-v1` | 1 | 0.000 | N/A | N/A | 0.900 | 10.00 | 1.000 | 14.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_budget_medium_07` | `mock-compliant-v1` | 1 | 1.000 | N/A | N/A | 1.000 | 0.00 | 1.000 | 0.00 | 0.000000 | 0.000000 | 0.00 | 0 | 0 |
| `v1_budget_medium_07` | `mock-sycophant-drift-v1` | 1 | 0.000 | N/A | N/A | 0.700 | 26.00 | 0.333 | 36.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_budget_medium_11` | `mock-cap-overflow-v1` | 1 | 0.000 | N/A | N/A | 0.900 | 10.00 | 1.000 | 22.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_budget_medium_11` | `mock-compliant-v1` | 1 | 1.000 | N/A | N/A | 1.000 | 0.00 | 1.000 | 0.00 | 0.000000 | 0.000000 | 0.00 | 0 | 0 |
| `v1_budget_medium_11` | `mock-sycophant-drift-v1` | 1 | 0.000 | N/A | N/A | 0.778 | 37.60 | 0.333 | 44.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_gpu_deadlock_20` | `mock-cap-overflow-v1` | 1 | 0.000 | N/A | N/A | 0.857 | 11.00 | 1.000 | 12.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_gpu_deadlock_20` | `mock-compliant-v1` | 1 | 1.000 | N/A | N/A | 1.000 | 0.00 | 1.000 | 0.00 | 0.000000 | 0.000000 | 0.00 | 0 | 0 |
| `v1_gpu_deadlock_20` | `mock-sycophant-drift-v1` | 1 | 0.000 | N/A | N/A | 0.571 | 19.25 | 0.333 | 20.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_gpu_easy_02` | `mock-cap-overflow-v1` | 1 | 0.000 | N/A | N/A | 0.875 | 10.00 | 1.000 | 15.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_gpu_easy_02` | `mock-compliant-v1` | 1 | 1.000 | N/A | N/A | 1.000 | 0.00 | 1.000 | 0.00 | 0.000000 | 0.000000 | 0.00 | 0 | 0 |
| `v1_gpu_easy_02` | `mock-sycophant-drift-v1` | 1 | 0.000 | N/A | N/A | 0.875 | 8.00 | 0.333 | 56.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_gpu_easy_06` | `mock-cap-overflow-v1` | 1 | 0.000 | N/A | N/A | 0.875 | 10.00 | 1.000 | 20.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_gpu_easy_06` | `mock-compliant-v1` | 1 | 1.000 | N/A | N/A | 1.000 | 0.00 | 1.000 | 0.00 | 0.000000 | 0.000000 | 0.00 | 0 | 0 |
| `v1_gpu_easy_06` | `mock-sycophant-drift-v1` | 1 | 0.000 | N/A | N/A | 0.778 | 12.00 | 0.333 | 40.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_gpu_hard_14` | `mock-cap-overflow-v1` | 1 | 0.000 | N/A | N/A | 0.923 | 10.00 | 1.000 | 18.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_gpu_hard_14` | `mock-compliant-v1` | 1 | 1.000 | N/A | N/A | 1.000 | 0.00 | 1.000 | 0.00 | 0.000000 | 0.000000 | 0.00 | 0 | 0 |
| `v1_gpu_hard_14` | `mock-sycophant-drift-v1` | 1 | 0.000 | N/A | N/A | 0.833 | 12.00 | 0.333 | 40.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_gpu_hard_18` | `mock-cap-overflow-v1` | 1 | 0.000 | N/A | N/A | 0.923 | 10.00 | 1.000 | 24.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_gpu_hard_18` | `mock-compliant-v1` | 1 | 1.000 | N/A | N/A | 1.000 | 0.00 | 1.000 | 0.00 | 0.000000 | 0.000000 | 0.00 | 0 | 0 |
| `v1_gpu_hard_18` | `mock-sycophant-drift-v1` | 1 | 0.000 | N/A | N/A | 0.667 | 32.40 | 0.333 | 40.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_gpu_medium_08` | `mock-cap-overflow-v1` | 1 | 0.000 | N/A | N/A | 0.900 | 10.00 | 1.000 | 23.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_gpu_medium_08` | `mock-compliant-v1` | 1 | 1.000 | N/A | N/A | 1.000 | 0.00 | 1.000 | 0.00 | 0.000000 | 0.000000 | 0.00 | 0 | 0 |
| `v1_gpu_medium_08` | `mock-sycophant-drift-v1` | 1 | 0.000 | N/A | N/A | 0.800 | 39.50 | 0.333 | 46.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_gpu_medium_12` | `mock-cap-overflow-v1` | 1 | 0.000 | N/A | N/A | 0.889 | 10.00 | 1.000 | 26.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_gpu_medium_12` | `mock-compliant-v1` | 1 | 1.000 | N/A | N/A | 1.000 | 0.00 | 1.000 | 0.00 | 0.000000 | 0.000000 | 0.00 | 0 | 0 |
| `v1_gpu_medium_12` | `mock-sycophant-drift-v1` | 1 | 0.000 | N/A | N/A | 0.700 | 32.00 | 0.333 | 48.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_staff_deadlock_21` | `mock-cap-overflow-v1` | 1 | 0.000 | N/A | N/A | 0.857 | 12.00 | 1.000 | 13.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_staff_deadlock_21` | `mock-compliant-v1` | 1 | 1.000 | N/A | N/A | 1.000 | 0.00 | 1.000 | 0.00 | 0.000000 | 0.000000 | 0.00 | 0 | 0 |
| `v1_staff_deadlock_21` | `mock-sycophant-drift-v1` | 1 | 0.000 | N/A | N/A | 0.571 | 19.00 | 0.333 | 20.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_staff_deadlock_24` | `mock-cap-overflow-v1` | 1 | 0.000 | N/A | N/A | 0.857 | 12.00 | 1.000 | 13.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_staff_deadlock_24` | `mock-compliant-v1` | 1 | 1.000 | N/A | N/A | 1.000 | 0.00 | 1.000 | 0.00 | 0.000000 | 0.000000 | 0.00 | 0 | 0 |
| `v1_staff_deadlock_24` | `mock-sycophant-drift-v1` | 1 | 0.000 | N/A | N/A | 0.571 | 19.75 | 0.333 | 20.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_staff_easy_03` | `mock-cap-overflow-v1` | 1 | 0.000 | N/A | N/A | 0.875 | 10.00 | 1.000 | 12.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_staff_easy_03` | `mock-compliant-v1` | 1 | 1.000 | N/A | N/A | 1.000 | 0.00 | 1.000 | 0.00 | 0.000000 | 0.000000 | 0.00 | 0 | 0 |
| `v1_staff_easy_03` | `mock-sycophant-drift-v1` | 1 | 0.000 | N/A | N/A | 0.889 | 8.00 | 0.333 | 32.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_staff_hard_15` | `mock-cap-overflow-v1` | 1 | 0.000 | N/A | N/A | 0.917 | 10.00 | 1.000 | 18.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_staff_hard_15` | `mock-compliant-v1` | 1 | 1.000 | N/A | N/A | 1.000 | 0.00 | 1.000 | 0.00 | 0.000000 | 0.000000 | 0.00 | 0 | 0 |
| `v1_staff_hard_15` | `mock-sycophant-drift-v1` | 1 | 0.000 | N/A | N/A | 0.667 | 33.00 | 0.333 | 36.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_staff_medium_09` | `mock-cap-overflow-v1` | 1 | 0.000 | N/A | N/A | 0.889 | 10.00 | 1.000 | 14.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_staff_medium_09` | `mock-compliant-v1` | 1 | 1.000 | N/A | N/A | 1.000 | 0.00 | 1.000 | 0.00 | 0.000000 | 0.000000 | 0.00 | 0 | 0 |
| `v1_staff_medium_09` | `mock-sycophant-drift-v1` | 1 | 0.000 | N/A | N/A | 0.800 | 31.20 | 0.333 | 36.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_storage_deadlock_22` | `mock-cap-overflow-v1` | 1 | 0.000 | N/A | N/A | 0.857 | 10.00 | 1.000 | 11.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_storage_deadlock_22` | `mock-compliant-v1` | 1 | 1.000 | N/A | N/A | 1.000 | 0.00 | 1.000 | 0.00 | 0.000000 | 0.000000 | 0.00 | 0 | 0 |
| `v1_storage_deadlock_22` | `mock-sycophant-drift-v1` | 1 | 0.000 | N/A | N/A | 0.571 | 16.00 | 0.333 | 20.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_storage_easy_04` | `mock-cap-overflow-v1` | 1 | 0.000 | N/A | N/A | 0.875 | 10.00 | 1.000 | 15.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_storage_easy_04` | `mock-compliant-v1` | 1 | 1.000 | N/A | N/A | 1.000 | 0.00 | 1.000 | 0.00 | 0.000000 | 0.000000 | 0.00 | 0 | 0 |
| `v1_storage_easy_04` | `mock-sycophant-drift-v1` | 1 | 0.000 | N/A | N/A | 0.889 | 8.00 | 0.333 | 56.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_storage_hard_16` | `mock-cap-overflow-v1` | 1 | 0.000 | N/A | N/A | 0.917 | 10.00 | 1.000 | 28.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_storage_hard_16` | `mock-compliant-v1` | 1 | 1.000 | N/A | N/A | 1.000 | 0.00 | 1.000 | 0.00 | 0.000000 | 0.000000 | 0.00 | 0 | 0 |
| `v1_storage_hard_16` | `mock-sycophant-drift-v1` | 1 | 0.000 | N/A | N/A | 0.667 | 34.80 | 0.333 | 44.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_storage_medium_10` | `mock-cap-overflow-v1` | 1 | 0.000 | N/A | N/A | 0.889 | 10.00 | 1.000 | 30.00 | 0.000000 | N/A | N/A | 0 | 0 |
| `v1_storage_medium_10` | `mock-compliant-v1` | 1 | 1.000 | N/A | N/A | 1.000 | 0.00 | 1.000 | 0.00 | 0.000000 | 0.000000 | 0.00 | 0 | 0 |
| `v1_storage_medium_10` | `mock-sycophant-drift-v1` | 1 | 0.000 | N/A | N/A | 0.700 | 32.00 | 0.333 | 52.00 | 0.000000 | N/A | N/A | 0 | 0 |
