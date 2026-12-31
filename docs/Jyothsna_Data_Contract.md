# CarePoint source-to-target agreement – Jyothsna
Aligned to Usha's reference commit 34e551dd624e79dc6f49936c57b7fdb00a69ced4 (`docs/Source_to_Target.md`, `src/etl/source_map.py`, `src/etl/warehouse19.py`, SQL 02–04). Raw input has 11 feeds. The resolved cross-reference is derived, not trusted source identity input.

| CSV | Business grain | Clean target |
|---|---|---|
| department_master | one department_id | department |
| doctor_master | one doctor_id with department reference | doctor |
| patient_master | raw: source_system + patient_id; clean: one canonical_patient_id | patient |
| patient_cross_reference | one resolved source_system + source_patient_id mapped to canonical_patient_id | patient_cross_reference |
| appointments | one source_system + appointment_id | appointment |
| visits | one source_system + visit_id | visit |
| lab_orders | one source_system + lab_order_id (latest version) | lab_order |
| prescriptions | one source_system + prescription_id | prescription |
| pharmacy_dispensing | one source_system + dispense_id | pharmacy_dispensing |
| admissions_discharge | one source_system + admission_id | admission |
| bills | one source_system + bill_id (latest version) | bill |
| payments | one source_system + payment_id; unique source_system + transaction_reference | payment |

Header definitions, required/optional fields and allowed codes are in `src/quality/jyothsna_contract.py`. The clean appointments, visits, admissions and cross-reference explicitly use `source_patient_id`; cleaned patient master uses `canonical_patient_id` with normalized dates and `updated_at`; only matched identity mappings go to clean cross-reference. Related FKs (appointment, visit, prescription, bill) use the same source namespace. Department and doctor identifiers are global. Optional walk-in appointment and admission visit links may be blank; loader must translate blanks to NULL. The other referenced business IDs must exist. Every actual clean row is checked against the state accumulated across batches.

## Normalisation and identity policy
- Source columns follow the agreed snake_case contract. Trim blanks, uppercase codes and identifiers, parse explicit ISO and DD/MM/YYYY formats into ISO date/time, normalise valid status aliases and exact decimal scale. Source datetimes are naive synthetic UTC at second precision. No real phone numbers, names, diagnoses or clinical content; only artificial tokens.
- Exact name_token + DOB + phone_token (all three mandatory for new identity) maps to a deterministic SHA-256-derived canonical ID. Source-system namespace plus source patient ID is preserved. Matching score 100 is a deterministic equivalence-rule score, not a probability. Name alone never merges. A matching DOB + phone with differing name or DOB + name with differing phone is sent for review.
- Same literal patient ID in CAREPOINT and SATELLITE can represent different people; those remain separate. Same namespace + ID with conflicting evidence is unresolved; neither conflicting row in that batch is published. Dependents of a conflicted key fail even if an earlier batch had a valid mapping. Appointment, visit and admission links must agree on the canonical patient, including parent visits.
- Missing optional city/gender is a warning. Historical canonical attributes are tracked in a separate SCD Type 2 CSV with effective_from inclusive, effective_to exclusive (blank = open), current_flag and stable canonical ID. City changes create new versions; late events are inserted in chronological order, without replacing newer current attributes. Exact replay cannot create additional versions. The warehouse patient table remains unchanged; team may integrate the optional history later.

## Critical rule examples
| Domain | Critical | Warning / retained operational outcome |
|---|---|---|
| All feeds | missing required key, conflicting business key, invalid type/date, missing mandatory parent | normalisable case/format; exact nonfinancial replay |
| Patient | insufficient identity evidence, conflicting namespace identity | missing optional city/gender |
| Department/doctor | invalid active flag, missing department, wrong/inactive relation | inactive master retained but not usable for new appointment |
| Appointment/visit | invalid appointment status, invalid doctor/department/patient, impossible time order, completed visit without times | legitimate walk-in |
| Lab | missing visit, invalid collection/result sequence; inconsistent status and collection/result timestamps | result more than 24 hours after ordered_at (demonstration threshold) |
| Prescription/dispensing | missing reference, invalid quantity, mismatched medicine, dispense before prescription | under/over dispensing retained for reconciliation |
| Admission | invalid stay chronology, status/discharge timestamp inconsistency | admitted status with no discharge yet |
| Bills/payments | negative amount, invalid arithmetic, duplicate transaction reference, orphan payment, payment before bill | partial, unpaid, overpaid, failed and pending payments are legitimate reconciliation outcomes |

Statuses emitted by generator: appointments COMPLETED/CONFIRMED/CANCELLED/NO_SHOW; visits COMPLETED; lab COLLECTED/RESULT_READY; prescription ISSUED; dispensing DISPENSED/PARTIAL; admission ADMITTED/DISCHARGED; bills PAID/PARTIAL/UNPAID; payments SUCCESS/FAILED. Only SUCCESS contributes to collected payment sum; other states are retained, not counted as collected. Team BI should use the same conventions.

## Quality and publication
- For each raw row exactly one primary disposition (accepted, rejected, duplicate, unresolved); accepted rows additionally carry corrected/late flags. Score = accepted / total × 100. Critical findings block trusted publication; exact duplicate payment keys are critical; warnings may be accepted. Invalid rows have reason codes, synthetic record locators, file line, source namespace and SHA-256 only; raw JSON/payloads are never copied to quarantine. Formula-leading free text is rejected, and exported text is protected against spreadsheet formula execution. The original input must match the fixed synthetic scenario, including in raw-only mode.
- Initial original exports are immutable. Deterministic clean synthetic reissue explicitly restores generator truth or voids deliberately fabricated corrupt extras; reissue audit records before/after row hashes. This simulates source-owner remediation rather than silently dropping records. The corrected inputs pass source quality with operational warnings. Management publication remains pending until warehouse QA and team reconciliation pass; no live database publication is performed.
- Raw batch 002 is an incremental delivery. Clean batch 002 contains new patients, city updates, department addition/rename, new operational rows, three earlier lab result updates, and one earlier bill correction. SHA-256 manifests and the combined clean snapshot enable independent preflight. Source profile scans all 11 raw exports. Data grain means a canonical patient can have multiple source identities; total raw rows differ from clean warehouse rows.

## Required warehouse handoff and safe delivery
With the unchanged reference related-table loader, the team leader must use a fresh empty warehouse and full-load the final combined snapshot only. Do not pass batch 002 to the reference related-table loader: changed lab and bill keys are rejected. Batch 002 is retained for keyed file replay and future independently tested update-aware loading. A complete delivery has a READY manifest with all 36 CSV hashes; publication still awaits team reconciliation. Stage before promotion, lock overlapping runs, atomically replace files, and recover the prior complete clean tree if interrupted. Other reports are individually atomic. Do not start warehouse ingestion while the source pipeline is running.
