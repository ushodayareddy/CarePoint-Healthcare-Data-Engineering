# CarePoint table grain and relationships

MySQL information_schema

Each unique set is listed separately. Each foreign key points from a child to a parent. Multiple child rows can reference the same parent unless uniqueness restricts them.

A dispensing event must match both the prescription key and medicine code on the same prescription. Control tables use operational identifiers such as run_id and batch_id without declared foreign keys.

## Tables

| Table | One row represents | Columns | Unique sets | Parent tables |
| --- | --- | --- | --- | --- |
| admission | One inpatient admission per source | 13 | source_system, admission_id | patient, visit |
| appointment | One scheduled appointment per source | 12 | source_system, appointment_id | department, doctor, patient |
| bill | One bill per source | 15 | source_system, bill_id | visit |
| data_quality_results | One quality summary per run and source | 15 | run_id, source_name | None declared |
| department | One department | 9 | department_id | None declared |
| doctor | One doctor | 10 | doctor_id | department |
| etl_run_control | One source execution within a run | 16 | run_id, source_name | None declared |
| etl_watermark | One current checkpoint per source | 9 | source_name | None declared |
| lab_order | One laboratory order per source | 13 | source_system, lab_order_id | visit |
| patient | One canonical patient | 13 | canonical_patient_id | None declared |
| patient_cross_reference | One source patient mapped to a canonical identity | 11 | source_system, source_patient_id | patient |
| payment | One payment event per source | 13 | source_system, payment_id / source_system, transaction_reference | bill |
| pharmacy_dispensing | One dispensing event per source | 12 | source_system, dispense_id | prescription |
| prescription | One prescription per source, with one medicine code | 12 | source_system, prescription_id / prescription_key, medicine_code | visit |
| publication_status | One publication decision per run and dataset | 11 | run_id, dataset_name | None declared |
| quarantine_records | One quarantined record occurrence | 13 | PK only | None declared |
| recovery_log | One recovery attempt | 16 | recovery_id | None declared |
| visit | One visit per source | 14 | source_system, visit_id | appointment, department, patient |

## Relationships

| Child | Constraint | Child columns | Parent | Parent columns |
| --- | --- | --- | --- | --- |
| admission | fk_admission_patient | patient_key | patient | patient_key |
| admission | fk_admission_visit | visit_key | visit | visit_key |
| appointment | fk_appointment_department | department_key | department | department_key |
| appointment | fk_appointment_doctor | doctor_key | doctor | doctor_key |
| appointment | fk_appointment_patient | patient_key | patient | patient_key |
| bill | fk_bill_visit | visit_key | visit | visit_key |
| doctor | fk_doctor_department | department_key | department | department_key |
| lab_order | fk_lab_visit | visit_key | visit | visit_key |
| patient_cross_reference | fk_cross_reference_patient | patient_key | patient | patient_key |
| payment | fk_payment_bill | bill_key | bill | bill_key |
| pharmacy_dispensing | fk_dispense_prescription_medicine | prescription_key, medicine_code | prescription | prescription_key, medicine_code |
| prescription | fk_prescription_visit | visit_key | visit | visit_key |
| visit | fk_visit_appointment | appointment_key | appointment | appointment_key |
| visit | fk_visit_department | department_key | department | department_key |
| visit | fk_visit_patient | patient_key | patient | patient_key |
