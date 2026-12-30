# CarePoint | Full snapshot input agreement

Run `python -m src.etl.source_map` for a synthetic check. Run `python -m src.etl.source_map --snapshot data/clean/batch_001` only for a complete cleaned snapshot. The check reads CSV files without loading MySQL. It stops at the first problem. It expects at least one row per input and all referenced parents in this snapshot. Do not use it for incremental files.

The brief lists ten feeds. The current warehouse design also needs **doctor_master.csv** and **patient_cross_reference.csv** as prepared inputs. Confirm these names with the team. A canonical ID comes from identity resolution. Never infer one from a name. The cross-reference accepts MATCHED records only. In appointments, admissions, visits and the cross-reference, patient_id is accepted as an alias for source_patient_id.

| Input | Target | Business key | Required fields |
|---|---|---|---|
| department_master.csv | department | department_id | active_flag, department_id, department_name, department_type |
| patient_master.csv | patient | canonical_patient_id | canonical_patient_id, registration_date, updated_at |
| doctor_master.csv | doctor | doctor_id | department_id, doctor_id |
| patient_cross_reference.csv | patient_cross_reference | source_system + source_patient_id | canonical_patient_id, match_method, resolution_status, source_patient_id |
| appointments.csv | appointment | source_system + appointment_id | appointment_datetime, appointment_id, department_id, doctor_id, source_patient_id, status |
| visits.csv | visit | source_system + visit_id | checkin_time, department_id, source_patient_id, visit_id, visit_status |
| lab_orders.csv | lab_order | source_system + lab_order_id | lab_order_id, lab_status, ordered_at, test_code, visit_id |
| prescriptions.csv | prescription | source_system + prescription_id | medicine_code, prescribed_at, prescribed_quantity, prescription_id, prescription_status, visit_id |
| pharmacy_dispensing.csv | pharmacy_dispensing | source_system + dispense_id | dispense_id, dispense_status, dispensed_at, dispensed_quantity, medicine_code, prescription_id |
| admissions_discharge.csv | admission | source_system + admission_id | admission_id, admitted_at, discharge_status, source_patient_id, ward_id |
| bills.csv | bill | source_system + bill_id | bill_date, bill_id, bill_status, consultation_charge, discount, lab_charge, net_amount, pharmacy_charge, visit_id |
| payments.csv | payment | source_system + payment_id | amount, bill_id, payment_datetime, payment_id, payment_mode, payment_status, transaction_reference |

A missing source_system column defaults to CAREPOINT. Related events must use the same source namespace. Optional links are appointment_id on a visit and visit_id on an admission. The checker assumes consistent identifier casing. The loader resolves source IDs into warehouse keys. For example, payments link by bill_id within a source and dispensing must match both the prescription and medicine.

This is a structural check. It does not certify every SQL constraint, financial total, publication threshold or persistent load. The fixture has only 14 records. Run the team snapshot separately and reconcile against the warehouse after loading.

