# Incident replay evidence

## 16 · Prescription mismatch

The warehouse requires both a valid prescription key and the same medicine code. The incoming synthetic record BAD1 names RX1 but supplies M0 instead of M1. BAD2 has no parent. The pre-load check separates MEDICINE_MISMATCH from UNMATCHED_DISPENSING. Both records enter quarantine and neither contributes to fulfilment. A second screen of the same run leaves one rejection per record. The same path also caught one orphan payment and one unlinked lab order.

The initial quality run failed. The follow-up classified all four as rejected, then checked the accepted warehouse links. The warning retains visibility of the exclusions. See [screening](../Evidence/Shreya/incidents.txt), [recheck](../Evidence/Shreya/recheck.txt) and [quality history](../Evidence/Shreya/quality.csv).

## 18 · Billing correction

Two successful transactions paid 250 and 500 against B1. Its consultation charge changed from 500 to 650 while lab, pharmacy and discount stayed at 200, 100 and 50. The new net is 900. The signed balance became 150 and the state moved from FULLY_PAID to PARTIAL. The code checks the arithmetic and compares source timestamps inside a row lock. Replaying that version skipped the update and preserved the two payments. See [execution](../Evidence/Shreya/incidents.txt) and [payment lineage](../Evidence/Shreya/lineage.csv).
