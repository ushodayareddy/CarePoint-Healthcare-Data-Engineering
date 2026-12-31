# CarePoint data dictionary

MySQL information_schema • PK primary, UQ unique, FK foreign, IX ordinary index. Keys can span columns. A dash means no reported default.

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

## Columns

| Table | Column | Business meaning | SQL type | Nullable | Default | Keys | Extra |
| --- | --- | --- | --- | --- | --- | --- | --- |
| admission | admission_key | Warehouse key for this admission row | bigint | NO | — | PK | auto_increment |
| admission | admission_id | Identifier for the admission | varchar(50) | NO | — | UQ |  |
| admission | patient_key | Links to the related patient row | bigint | NO | — | IX, FK |  |
| admission | visit_key | Links to the related visit row | bigint | YES | — | IX, FK |  |
| admission | ward_id | Identifier for the ward | varchar(50) | NO | — | IX |  |
| admission | admitted_at | Admitted at for this admission record | datetime | NO | — | IX |  |
| admission | discharged_at | Discharged at for this admission record | datetime | YES | — | IX |  |
| admission | discharge_status | Discharge status for this admission record | varchar(30) | NO | — | IX |  |
| admission | source_system | Originating system for this row | varchar(50) | NO | CAREPOINT | UQ |  |
| admission | source_updated_at | Last change in the source, used for incremental extraction | datetime | YES | — |  |  |
| admission | batch_id | Batch associated with this row | varchar(50) | NO | — |  |  |
| admission | created_at | Time the warehouse row was created | timestamp | YES | CURRENT_TIMESTAMP |  | DEFAULT_GENERATED |
| admission | updated_at | Last warehouse row update | timestamp | YES | CURRENT_TIMESTAMP |  | DEFAULT_GENERATED on update CURRENT_TIMESTAMP |
| appointment | appointment_key | Warehouse key for this appointment row | bigint | NO | — | PK | auto_increment |
| appointment | appointment_id | Identifier for the appointment | varchar(50) | NO | — | UQ |  |
| appointment | patient_key | Links to the related patient row | bigint | NO | — | IX, FK |  |
| appointment | department_key | Links to the related department row | bigint | NO | — | IX, FK |  |
| appointment | doctor_key | Links to the related doctor row | bigint | NO | — | IX, FK |  |
| appointment | appointment_datetime | Appointment datetime for this appointment record | datetime | NO | — | IX |  |
| appointment | status | Status for this appointment record | varchar(30) | NO | — | IX |  |
| appointment | source_system | Originating system for this row | varchar(50) | NO | — | UQ |  |
| appointment | source_updated_at | Last change in the source, used for incremental extraction | datetime | YES | — |  |  |
| appointment | batch_id | Batch associated with this row | varchar(50) | NO | — |  |  |
| appointment | created_at | Time the warehouse row was created | timestamp | YES | CURRENT_TIMESTAMP |  | DEFAULT_GENERATED |
| appointment | updated_at | Last warehouse row update | timestamp | YES | CURRENT_TIMESTAMP |  | DEFAULT_GENERATED on update CURRENT_TIMESTAMP |
| bill | bill_key | Warehouse key for this bill row | bigint | NO | — | PK | auto_increment |
| bill | bill_id | Identifier for the bill | varchar(50) | NO | — | UQ |  |
| bill | visit_key | Links to the related visit row | bigint | NO | — | IX, FK |  |
| bill | bill_date | Bill date for this bill record | date | NO | — | IX |  |
| bill | consultation_charge | Consultation charge for this bill record | decimal(15,2) | NO | 0.00 |  |  |
| bill | lab_charge | Lab charge for this bill record | decimal(15,2) | NO | 0.00 |  |  |
| bill | pharmacy_charge | Pharmacy charge for this bill record | decimal(15,2) | NO | 0.00 |  |  |
| bill | discount | Discount for this bill record | decimal(15,2) | NO | 0.00 |  |  |
| bill | net_amount | Final bill amount after discounts | decimal(15,2) | NO | — |  |  |
| bill | bill_status | Bill status for this bill record | varchar(30) | NO | — | IX |  |
| bill | source_system | Originating system for this row | varchar(50) | NO | CAREPOINT | UQ |  |
| bill | source_updated_at | Last change in the source, used for incremental extraction | datetime | YES | — | IX |  |
| bill | batch_id | Batch associated with this row | varchar(50) | NO | — |  |  |
| bill | created_at | Time the warehouse row was created | timestamp | YES | CURRENT_TIMESTAMP |  | DEFAULT_GENERATED |
| bill | updated_at | Last warehouse row update | timestamp | YES | CURRENT_TIMESTAMP |  | DEFAULT_GENERATED on update CURRENT_TIMESTAMP |
| data_quality_results | quality_key | Warehouse key for this data quality results row | bigint | NO | — | PK | auto_increment |
| data_quality_results | run_id | Pipeline execution identifier | varchar(100) | NO | — | UQ |  |
| data_quality_results | batch_id | Batch associated with this row | varchar(50) | NO | — | IX |  |
| data_quality_results | source_name | Input dataset tracked by the pipeline | varchar(100) | NO | — | IX, UQ |  |
| data_quality_results | total_records | Total records for this data quality results record | bigint unsigned | NO | 0 |  |  |
| data_quality_results | accepted_records | Accepted records for this data quality results record | bigint unsigned | NO | 0 |  |  |
| data_quality_results | rejected_records | Rejected records for this data quality results record | bigint unsigned | NO | 0 |  |  |
| data_quality_results | duplicate_records | Duplicate records for this data quality results record | bigint unsigned | NO | 0 |  |  |
| data_quality_results | unresolved_records | Unresolved records for this data quality results record | bigint unsigned | NO | 0 |  |  |
| data_quality_results | late_arriving_records | Late arriving records for this data quality results record | bigint unsigned | NO | 0 |  |  |
| data_quality_results | critical_errors | Critical errors for this data quality results record | bigint unsigned | NO | 0 |  |  |
| data_quality_results | warning_count | Warning count for this data quality results record | bigint unsigned | NO | 0 |  |  |
| data_quality_results | quality_score | Data quality score from 0 to 100 | decimal(5,2) | NO | 0.00 |  |  |
| data_quality_results | quality_status | Quality status for this data quality results record | enum('PASS','WARNING','FAIL') | NO | — | IX |  |
| data_quality_results | checked_at | Checked at for this data quality results record | datetime(6) | YES | CURRENT_TIMESTAMP(6) |  | DEFAULT_GENERATED |
| department | department_key | Warehouse key for this department row | bigint | NO | — | PK | auto_increment |
| department | department_id | Identifier for the department | varchar(50) | NO | — | UQ |  |
| department | department_name | Department name for this department record | varchar(150) | NO | — |  |  |
| department | department_type | Department type for this department record | varchar(80) | NO | — | IX |  |
| department | active_flag | Whether the record is active | tinyint(1) | NO | 1 | IX |  |
| department | source_system | Originating system for this row | varchar(50) | NO | CAREPOINT |  |  |
| department | batch_id | Batch associated with this row | varchar(50) | NO | — |  |  |
| department | created_at | Time the warehouse row was created | timestamp | YES | CURRENT_TIMESTAMP |  | DEFAULT_GENERATED |
| department | updated_at | Last warehouse row update | timestamp | YES | CURRENT_TIMESTAMP |  | DEFAULT_GENERATED on update CURRENT_TIMESTAMP |
| doctor | doctor_key | Warehouse key for this doctor row | bigint | NO | — | PK | auto_increment |
| doctor | doctor_id | Identifier for the doctor | varchar(50) | NO | — | UQ |  |
| doctor | doctor_name_token | Token representing the doctor name | varchar(100) | YES | — |  |  |
| doctor | department_key | Links to the related department row | bigint | NO | — | IX, FK |  |
| doctor | specialization | Specialization for this doctor record | varchar(100) | YES | — | IX |  |
| doctor | active_flag | Whether the record is active | tinyint(1) | NO | 1 |  |  |
| doctor | source_system | Originating system for this row | varchar(50) | NO | CAREPOINT |  |  |
| doctor | batch_id | Batch associated with this row | varchar(50) | NO | — |  |  |
| doctor | created_at | Time the warehouse row was created | timestamp | YES | CURRENT_TIMESTAMP |  | DEFAULT_GENERATED |
| doctor | updated_at | Last warehouse row update | timestamp | YES | CURRENT_TIMESTAMP |  | DEFAULT_GENERATED on update CURRENT_TIMESTAMP |
| etl_run_control | run_control_key | Warehouse key for this etl run control row | bigint | NO | — | PK | auto_increment |
| etl_run_control | run_id | Pipeline execution identifier | varchar(100) | NO | — | UQ |  |
| etl_run_control | batch_id | Batch associated with this row | varchar(50) | NO | — | IX |  |
| etl_run_control | source_name | Input dataset tracked by the pipeline | varchar(100) | NO | — | IX, UQ |  |
| etl_run_control | load_mode | Load mode for this etl run control record | enum('FULL','INCREMENTAL','CDC','RECOVERY') | NO | — |  |  |
| etl_run_control | start_time | Start time for this etl run control record | datetime(6) | NO | CURRENT_TIMESTAMP(6) | IX | DEFAULT_GENERATED |
| etl_run_control | end_time | End time for this etl run control record | datetime(6) | YES | — |  |  |
| etl_run_control | status | Status for this etl run control record | enum('STARTED','RUNNING','SUCCESS','FAILED','PARTIAL_SUCCESS','SKIPPED') | NO | STARTED | IX |  |
| etl_run_control | rows_read | Number of rows read during this execution | bigint unsigned | NO | 0 |  |  |
| etl_run_control | rows_inserted | Number of rows inserted during this execution | bigint unsigned | NO | 0 |  |  |
| etl_run_control | rows_updated | Number of rows updated during this execution | bigint unsigned | NO | 0 |  |  |
| etl_run_control | rows_deleted | Number of rows deleted during this execution | bigint unsigned | NO | 0 |  |  |
| etl_run_control | rows_rejected | Number of rows rejected during this execution | bigint unsigned | NO | 0 |  |  |
| etl_run_control | rows_skipped | Number of rows skipped during this execution | bigint unsigned | NO | 0 |  |  |
| etl_run_control | error_summary | Error summary for this etl run control record | text | YES | — |  |  |
| etl_run_control | created_at | Time the warehouse row was created | timestamp | YES | CURRENT_TIMESTAMP |  | DEFAULT_GENERATED |
| etl_watermark | watermark_key | Warehouse key for this etl watermark row | bigint | NO | — | PK | auto_increment |
| etl_watermark | source_name | Input dataset tracked by the pipeline | varchar(100) | NO | — | UQ |  |
| etl_watermark | watermark_column | Watermark column for this etl watermark record | varchar(100) | NO | — |  |  |
| etl_watermark | last_watermark | Progress boundary saved for the next extraction | datetime(6) | YES | — | IX |  |
| etl_watermark | last_source_sequence | Source sequence at the saved checkpoint | bigint unsigned | YES | — |  |  |
| etl_watermark | last_record_id | Identifier for the last record | varchar(100) | YES | — |  |  |
| etl_watermark | last_successful_run_id | Identifier for the last successful run | varchar(100) | YES | — |  |  |
| etl_watermark | last_batch_id | Identifier for the last batch | varchar(50) | YES | — |  |  |
| etl_watermark | updated_at | Last warehouse row update | timestamp | YES | CURRENT_TIMESTAMP |  | DEFAULT_GENERATED on update CURRENT_TIMESTAMP |
| lab_order | lab_order_key | Warehouse key for this lab order row | bigint | NO | — | PK | auto_increment |
| lab_order | lab_order_id | Identifier for the lab order | varchar(50) | NO | — | UQ |  |
| lab_order | visit_key | Links to the related visit row | bigint | NO | — | IX, FK |  |
| lab_order | test_code | Test code for this lab order record | varchar(50) | NO | — | IX |  |
| lab_order | ordered_at | Ordered at for this lab order record | datetime | NO | — | IX |  |
| lab_order | sample_collected_at | Sample collected at for this lab order record | datetime | YES | — |  |  |
| lab_order | result_ready_at | Result ready at for this lab order record | datetime | YES | — |  |  |
| lab_order | lab_status | Lab status for this lab order record | varchar(30) | NO | — | IX |  |
| lab_order | source_system | Originating system for this row | varchar(50) | NO | CAREPOINT | UQ |  |
| lab_order | source_updated_at | Last change in the source, used for incremental extraction | datetime | YES | — | IX |  |
| lab_order | batch_id | Batch associated with this row | varchar(50) | NO | — |  |  |
| lab_order | created_at | Time the warehouse row was created | timestamp | YES | CURRENT_TIMESTAMP |  | DEFAULT_GENERATED |
| lab_order | updated_at | Last warehouse row update | timestamp | YES | CURRENT_TIMESTAMP |  | DEFAULT_GENERATED on update CURRENT_TIMESTAMP |
| patient | patient_key | Warehouse key for this patient row | bigint | NO | — | PK | auto_increment |
| patient | canonical_patient_id | Business identifier shared across matched patient identities | varchar(50) | NO | — | UQ |  |
| patient | name_token | Token representing the patient name | varchar(150) | YES | — |  |  |
| patient | dob | Patient date of birth | date | YES | — |  |  |
| patient | gender_code | Gender code for this patient record | varchar(20) | YES | — |  |  |
| patient | phone_token | Token representing the patient phone number | varchar(150) | YES | — |  |  |
| patient | city | City for this patient record | varchar(100) | YES | — | IX |  |
| patient | registration_date | Registration date for this patient record | date | NO | — | IX |  |
| patient | source_updated_at | Last change in the source, used for incremental extraction | datetime | YES | — | IX |  |
| patient | active_flag | Whether the record is active | tinyint(1) | NO | 1 |  |  |
| patient | batch_id | Batch associated with this row | varchar(50) | NO | — |  |  |
| patient | created_at | Time the warehouse row was created | timestamp | YES | CURRENT_TIMESTAMP |  | DEFAULT_GENERATED |
| patient | updated_at | Last warehouse row update | timestamp | YES | CURRENT_TIMESTAMP |  | DEFAULT_GENERATED on update CURRENT_TIMESTAMP |
| patient_cross_reference | cross_reference_key | Warehouse key for this patient cross reference row | bigint | NO | — | PK | auto_increment |
| patient_cross_reference | source_system | Originating system for this row | varchar(50) | NO | — | UQ |  |
| patient_cross_reference | source_patient_id | Patient identifier within the originating system | varchar(50) | NO | — | UQ |  |
| patient_cross_reference | patient_key | Links to the related patient row | bigint | YES | — | IX, FK |  |
| patient_cross_reference | match_method | Match method for this patient cross reference record | varchar(100) | NO | — |  |  |
| patient_cross_reference | confidence_score | Confidence in the patient match | decimal(5,2) | YES | — |  |  |
| patient_cross_reference | resolution_status | Resolution status for this patient cross reference record | enum('MATCHED','UNRESOLVED','REJECTED') | NO | — | IX |  |
| patient_cross_reference | resolution_reason | Resolution reason for this patient cross reference record | varchar(255) | YES | — |  |  |
| patient_cross_reference | batch_id | Batch associated with this row | varchar(50) | NO | — |  |  |
| patient_cross_reference | created_at | Time the warehouse row was created | timestamp | YES | CURRENT_TIMESTAMP |  | DEFAULT_GENERATED |
| patient_cross_reference | updated_at | Last warehouse row update | timestamp | YES | CURRENT_TIMESTAMP |  | DEFAULT_GENERATED on update CURRENT_TIMESTAMP |
| payment | payment_key | Warehouse key for this payment row | bigint | NO | — | PK | auto_increment |
| payment | payment_id | Identifier for the payment | varchar(50) | NO | — | UQ |  |
| payment | bill_key | Links to the related bill row | bigint | NO | — | IX, FK |  |
| payment | payment_datetime | Payment datetime for this payment record | datetime | NO | — | IX |  |
| payment | amount | Amount of this payment | decimal(15,2) | NO | — |  |  |
| payment | payment_mode | Payment mode for this payment record | varchar(30) | NO | — | IX |  |
| payment | payment_status | Payment status for this payment record | varchar(30) | NO | — | IX |  |
| payment | transaction_reference | Payment reference within the source system | varchar(100) | NO | — | UQ |  |
| payment | source_system | Originating system for this row | varchar(50) | NO | CAREPOINT | UQ |  |
| payment | source_updated_at | Last change in the source, used for incremental extraction | datetime | YES | — | IX |  |
| payment | batch_id | Batch associated with this row | varchar(50) | NO | — |  |  |
| payment | created_at | Time the warehouse row was created | timestamp | YES | CURRENT_TIMESTAMP |  | DEFAULT_GENERATED |
| payment | updated_at | Last warehouse row update | timestamp | YES | CURRENT_TIMESTAMP |  | DEFAULT_GENERATED on update CURRENT_TIMESTAMP |
| pharmacy_dispensing | dispense_key | Warehouse key for this pharmacy dispensing row | bigint | NO | — | PK | auto_increment |
| pharmacy_dispensing | dispense_id | Identifier for the dispense | varchar(50) | NO | — | UQ |  |
| pharmacy_dispensing | prescription_key | Links to the related prescription row | bigint | NO | — | IX, FK |  |
| pharmacy_dispensing | medicine_code | Medicine identifier linking dispensing to the prescribed item | varchar(50) | NO | — | IX, FK |  |
| pharmacy_dispensing | dispensed_quantity | Dispensed quantity for this pharmacy dispensing record | decimal(12,3) | NO | — |  |  |
| pharmacy_dispensing | dispensed_at | Dispensed at for this pharmacy dispensing record | datetime | NO | — | IX |  |
| pharmacy_dispensing | dispense_status | Dispense status for this pharmacy dispensing record | varchar(30) | NO | — | IX |  |
| pharmacy_dispensing | source_system | Originating system for this row | varchar(50) | NO | CAREPOINT | UQ |  |
| pharmacy_dispensing | source_updated_at | Last change in the source, used for incremental extraction | datetime | YES | — |  |  |
| pharmacy_dispensing | batch_id | Batch associated with this row | varchar(50) | NO | — |  |  |
| pharmacy_dispensing | created_at | Time the warehouse row was created | timestamp | YES | CURRENT_TIMESTAMP |  | DEFAULT_GENERATED |
| pharmacy_dispensing | updated_at | Last warehouse row update | timestamp | YES | CURRENT_TIMESTAMP |  | DEFAULT_GENERATED on update CURRENT_TIMESTAMP |
| prescription | prescription_key | Warehouse key for this prescription row | bigint | NO | — | PK, UQ | auto_increment |
| prescription | prescription_id | Identifier for the prescription | varchar(50) | NO | — | UQ |  |
| prescription | visit_key | Links to the related visit row | bigint | NO | — | IX, FK |  |
| prescription | medicine_code | Medicine identifier linking dispensing to the prescribed item | varchar(50) | NO | — | IX, UQ |  |
| prescription | prescribed_quantity | Prescribed quantity for this prescription record | decimal(12,3) | NO | — |  |  |
| prescription | prescribed_at | Prescribed at for this prescription record | datetime | NO | — | IX |  |
| prescription | prescription_status | Prescription status for this prescription record | varchar(30) | NO | — |  |  |
| prescription | source_system | Originating system for this row | varchar(50) | NO | CAREPOINT | UQ |  |
| prescription | source_updated_at | Last change in the source, used for incremental extraction | datetime | YES | — |  |  |
| prescription | batch_id | Batch associated with this row | varchar(50) | NO | — |  |  |
| prescription | created_at | Time the warehouse row was created | timestamp | YES | CURRENT_TIMESTAMP |  | DEFAULT_GENERATED |
| prescription | updated_at | Last warehouse row update | timestamp | YES | CURRENT_TIMESTAMP |  | DEFAULT_GENERATED on update CURRENT_TIMESTAMP |
| publication_status | publication_key | Warehouse key for this publication status row | bigint | NO | — | PK | auto_increment |
| publication_status | run_id | Pipeline execution identifier | varchar(100) | NO | — | UQ |  |
| publication_status | batch_id | Batch associated with this row | varchar(50) | NO | — | IX |  |
| publication_status | dataset_name | Dataset name for this publication status record | varchar(100) | NO | — | IX, UQ |  |
| publication_status | quality_status | Quality status for this publication status record | enum('PASS','WARNING','FAIL') | NO | — |  |  |
| publication_status | reconciliation_status | Reconciliation status for this publication status record | enum('PASS','FAIL','PENDING') | NO | — |  |  |
| publication_status | publication_status | Publication status for this publication status record | enum('PENDING','PUBLISHED','BLOCKED') | NO | PENDING | IX |  |
| publication_status | blocking_reason | Reason publication was withheld | text | YES | — |  |  |
| publication_status | published_at | Published at for this publication status record | datetime(6) | YES | — |  |  |
| publication_status | created_at | Time the warehouse row was created | timestamp | YES | CURRENT_TIMESTAMP |  | DEFAULT_GENERATED |
| publication_status | updated_at | Last warehouse row update | timestamp | YES | CURRENT_TIMESTAMP |  | DEFAULT_GENERATED on update CURRENT_TIMESTAMP |
| quarantine_records | quarantine_key | Warehouse key for this quarantine records row | bigint | NO | — | PK | auto_increment |
| quarantine_records | run_id | Pipeline execution identifier | varchar(100) | NO | — | IX |  |
| quarantine_records | batch_id | Batch associated with this row | varchar(50) | NO | — | IX |  |
| quarantine_records | source_name | Input dataset tracked by the pipeline | varchar(100) | NO | — | IX |  |
| quarantine_records | source_record_id | Identifier for the source record | varchar(100) | YES | — |  |  |
| quarantine_records | reason_code | Reason code for this quarantine records record | varchar(100) | NO | — | IX |  |
| quarantine_records | reason_description | Reason description for this quarantine records record | text | YES | — |  |  |
| quarantine_records | severity | Severity for this quarantine records record | enum('CRITICAL','WARNING') | NO | — | IX |  |
| quarantine_records | original_record | Source payload retained for review | json | NO | — |  |  |
| quarantine_records | resolution_status | Resolution status for this quarantine records record | enum('PENDING','CORRECTED','REJECTED','UNRESOLVED','REPROCESSED') | NO | PENDING | IX |  |
| quarantine_records | processing_timestamp | Processing timestamp for this quarantine records record | datetime(6) | YES | CURRENT_TIMESTAMP(6) |  | DEFAULT_GENERATED |
| quarantine_records | resolved_at | Resolved at for this quarantine records record | datetime(6) | YES | — |  |  |
| quarantine_records | resolution_notes | Resolution notes for this quarantine records record | text | YES | — |  |  |
| recovery_log | recovery_key | Warehouse key for this recovery log row | bigint | NO | — | PK | auto_increment |
| recovery_log | recovery_id | Identifier for the recovery | varchar(100) | NO | — | UQ |  |
| recovery_log | original_run_id | Identifier for the original run | varchar(100) | NO | — | IX |  |
| recovery_log | recovery_run_id | Identifier for the recovery run | varchar(100) | YES | — |  |  |
| recovery_log | batch_id | Batch associated with this row | varchar(50) | NO | — | IX |  |
| recovery_log | source_name | Input dataset tracked by the pipeline | varchar(100) | NO | — |  |  |
| recovery_log | incident_id | Identifier for the incident | varchar(50) | YES | — | IX |  |
| recovery_log | failure_reason | Failure reason for this recovery log record | text | NO | — |  |  |
| recovery_log | recovery_action | Recovery action for this recovery log record | text | NO | — |  |  |
| recovery_log | recovery_status | Recovery status for this recovery log record | enum('PENDING','IN_PROGRESS','SUCCESS','FAILED','CANCELLED') | NO | PENDING | IX |  |
| recovery_log | rows_before | Row count before recovery | bigint unsigned | NO | 0 |  |  |
| recovery_log | rows_after | Row count after recovery | bigint unsigned | NO | 0 |  |  |
| recovery_log | recovery_start | Recovery start for this recovery log record | datetime(6) | YES | CURRENT_TIMESTAMP(6) |  | DEFAULT_GENERATED |
| recovery_log | recovery_end | Recovery end for this recovery log record | datetime(6) | YES | — |  |  |
| recovery_log | validation_result | Validation result for this recovery log record | text | YES | — |  |  |
| recovery_log | executed_by | Executed by for this recovery log record | varchar(100) | YES | — |  |  |
| visit | visit_key | Warehouse key for this visit row | bigint | NO | — | PK | auto_increment |
| visit | visit_id | Identifier for the visit | varchar(50) | NO | — | UQ |  |
| visit | appointment_key | Links to the related appointment row | bigint | YES | — | IX, FK |  |
| visit | patient_key | Links to the related patient row | bigint | NO | — | IX, FK |  |
| visit | department_key | Links to the related department row | bigint | NO | — | IX, FK |  |
| visit | checkin_time | Checkin time for this visit record | datetime | NO | — | IX |  |
| visit | consultation_start | Consultation start for this visit record | datetime | YES | — |  |  |
| visit | consultation_end | Consultation end for this visit record | datetime | YES | — |  |  |
| visit | visit_status | Visit status for this visit record | varchar(30) | NO | — | IX |  |
| visit | source_system | Originating system for this row | varchar(50) | NO | CAREPOINT | UQ |  |
| visit | source_updated_at | Last change in the source, used for incremental extraction | datetime | YES | — |  |  |
| visit | batch_id | Batch associated with this row | varchar(50) | NO | — |  |  |
| visit | created_at | Time the warehouse row was created | timestamp | YES | CURRENT_TIMESTAMP |  | DEFAULT_GENERATED |
| visit | updated_at | Last warehouse row update | timestamp | YES | CURRENT_TIMESTAMP |  | DEFAULT_GENERATED on update CURRENT_TIMESTAMP |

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

## Indexes

| Table | Index | Kind | Ordered columns |
| --- | --- | --- | --- |
| admission | fk_admission_patient | IX | patient_key |
| admission | fk_admission_visit | IX | visit_key |
| admission | idx_admission_date | IX | admitted_at |
| admission | idx_admission_ward | IX | ward_id |
| admission | idx_discharge_date | IX | discharged_at |
| admission | idx_discharge_status | IX | discharge_status |
| admission | PRIMARY | PK | admission_key |
| admission | uq_admission | UQ | source_system, admission_id |
| appointment | fk_appointment_doctor | IX | doctor_key |
| appointment | fk_appointment_patient | IX | patient_key |
| appointment | idx_appointment_datetime | IX | appointment_datetime |
| appointment | idx_appointment_dept_date | IX | department_key, appointment_datetime |
| appointment | idx_appointment_status | IX | status |
| appointment | PRIMARY | PK | appointment_key |
| appointment | uq_appointment | UQ | source_system, appointment_id |
| bill | fk_bill_visit | IX | visit_key |
| bill | idx_bill_date | IX | bill_date |
| bill | idx_bill_incremental | IX | source_updated_at |
| bill | idx_bill_status | IX | bill_status |
| bill | PRIMARY | PK | bill_key |
| bill | uq_bill | UQ | source_system, bill_id |
| data_quality_results | idx_quality_batch | IX | batch_id |
| data_quality_results | idx_quality_source | IX | source_name |
| data_quality_results | idx_quality_status | IX | quality_status |
| data_quality_results | PRIMARY | PK | quality_key |
| data_quality_results | uq_quality_run_source | UQ | run_id, source_name |
| department | idx_department_active | IX | active_flag |
| department | idx_department_type | IX | department_type |
| department | PRIMARY | PK | department_key |
| department | uq_department_id | UQ | department_id |
| doctor | idx_doctor_department | IX | department_key |
| doctor | idx_doctor_specialization | IX | specialization |
| doctor | PRIMARY | PK | doctor_key |
| doctor | uq_doctor_id | UQ | doctor_id |
| etl_run_control | idx_run_batch | IX | batch_id |
| etl_run_control | idx_run_source | IX | source_name |
| etl_run_control | idx_run_start | IX | start_time |
| etl_run_control | idx_run_status | IX | status |
| etl_run_control | PRIMARY | PK | run_control_key |
| etl_run_control | uq_run_source | UQ | run_id, source_name |
| etl_watermark | idx_watermark_value | IX | last_watermark |
| etl_watermark | PRIMARY | PK | watermark_key |
| etl_watermark | uq_watermark_source | UQ | source_name |
| lab_order | fk_lab_visit | IX | visit_key |
| lab_order | idx_lab_incremental | IX | source_updated_at |
| lab_order | idx_lab_ordered_at | IX | ordered_at |
| lab_order | idx_lab_status | IX | lab_status |
| lab_order | idx_lab_test_code | IX | test_code |
| lab_order | PRIMARY | PK | lab_order_key |
| lab_order | uq_lab_order | UQ | source_system, lab_order_id |
| patient | idx_patient_city | IX | city |
| patient | idx_patient_registration | IX | registration_date |
| patient | idx_patient_source_update | IX | source_updated_at |
| patient | PRIMARY | PK | patient_key |
| patient | uq_canonical_patient | UQ | canonical_patient_id |
| patient_cross_reference | idx_cross_reference_patient | IX | patient_key |
| patient_cross_reference | idx_resolution_status | IX | resolution_status |
| patient_cross_reference | PRIMARY | PK | cross_reference_key |
| patient_cross_reference | uq_source_patient | UQ | source_system, source_patient_id |
| payment | fk_payment_bill | IX | bill_key |
| payment | idx_payment_datetime | IX | payment_datetime |
| payment | idx_payment_incremental | IX | source_updated_at |
| payment | idx_payment_mode | IX | payment_mode |
| payment | idx_payment_status | IX | payment_status |
| payment | PRIMARY | PK | payment_key |
| payment | uq_payment | UQ | source_system, payment_id |
| payment | uq_payment_transaction | UQ | source_system, transaction_reference |
| pharmacy_dispensing | fk_dispense_prescription_medicine | IX | prescription_key, medicine_code |
| pharmacy_dispensing | idx_dispense_medicine | IX | medicine_code |
| pharmacy_dispensing | idx_dispense_status | IX | dispense_status |
| pharmacy_dispensing | idx_dispensed_at | IX | dispensed_at |
| pharmacy_dispensing | PRIMARY | PK | dispense_key |
| pharmacy_dispensing | uq_dispense | UQ | source_system, dispense_id |
| prescription | fk_prescription_visit | IX | visit_key |
| prescription | idx_prescribed_at | IX | prescribed_at |
| prescription | idx_prescription_medicine | IX | medicine_code |
| prescription | PRIMARY | PK | prescription_key |
| prescription | uq_prescription | UQ | source_system, prescription_id |
| prescription | uq_prescription_medicine | UQ | prescription_key, medicine_code |
| publication_status | idx_publication_batch | IX | batch_id |
| publication_status | idx_publication_dataset | IX | dataset_name |
| publication_status | idx_publication_status | IX | publication_status |
| publication_status | PRIMARY | PK | publication_key |
| publication_status | uq_publication_run | UQ | run_id, dataset_name |
| quarantine_records | idx_quarantine_batch | IX | batch_id |
| quarantine_records | idx_quarantine_reason | IX | reason_code |
| quarantine_records | idx_quarantine_run | IX | run_id |
| quarantine_records | idx_quarantine_severity | IX | severity |
| quarantine_records | idx_quarantine_source | IX | source_name |
| quarantine_records | idx_quarantine_status | IX | resolution_status |
| quarantine_records | PRIMARY | PK | quarantine_key |
| recovery_log | idx_original_run | IX | original_run_id |
| recovery_log | idx_recovery_batch | IX | batch_id |
| recovery_log | idx_recovery_incident | IX | incident_id |
| recovery_log | idx_recovery_status | IX | recovery_status |
| recovery_log | PRIMARY | PK | recovery_key |
| recovery_log | uq_recovery_id | UQ | recovery_id |
| visit | fk_visit_appointment | IX | appointment_key |
| visit | fk_visit_department | IX | department_key |
| visit | idx_visit_checkin | IX | checkin_time |
| visit | idx_visit_patient_date | IX | patient_key, checkin_time |
| visit | idx_visit_status | IX | visit_status |
| visit | PRIMARY | PK | visit_key |
| visit | uq_visit | UQ | source_system, visit_id |
