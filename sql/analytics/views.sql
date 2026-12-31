-- Mission E. Install in the selected CarePoint warehouse (MySQL 8+).
-- Each measure stays at its native grain until the final rollup.
CREATE OR REPLACE VIEW cp_visit AS
SELECT v.visit_key,v.visit_id,v.source_system,v.patient_key,v.department_key,
       v.appointment_key,v.checkin_time,v.consultation_start,v.consultation_end,v.visit_status,
       CASE WHEN v.consultation_start>=v.checkin_time
         THEN TIMESTAMPDIFF(SECOND,v.checkin_time,v.consultation_start)/60 END wait_min,
       CASE WHEN v.consultation_end>=v.consultation_start AND v.consultation_start>=v.checkin_time
         THEN TIMESTAMPDIFF(SECOND,v.consultation_start,v.consultation_end)/60 END consult_min
FROM visit v;

CREATE OR REPLACE VIEW cp_lab AS
SELECT l.lab_order_key,l.lab_order_id,l.visit_key,v.department_key,l.source_system,
       l.test_code,l.ordered_at,l.result_ready_at,l.lab_status,
       CASE WHEN l.result_ready_at>=l.sample_collected_at AND l.sample_collected_at>=l.ordered_at
         THEN TIMESTAMPDIFF(SECOND,l.ordered_at,l.result_ready_at)/60 END turnaround_min,
       l.result_ready_at IS NULL AND l.ordered_at<=NOW() AS pending
FROM lab_order l LEFT JOIN visit v ON l.visit_key=v.visit_key
WHERE l.lab_status NOT IN ('CANCELLED','CANCELED','VOID');

CREATE OR REPLACE VIEW cp_stay AS
SELECT a.admission_key,a.admission_id,a.source_system,a.visit_key,a.patient_key,v.department_key,
       a.admitted_at,a.discharged_at,a.discharge_status,
       CASE WHEN a.discharged_at IS NULL THEN 'PENDING'
            WHEN a.discharged_at<a.admitted_at THEN 'INVALID' ELSE 'CLOSED' END stay_status,
       CASE WHEN a.discharged_at>=a.admitted_at
         THEN TIMESTAMPDIFF(SECOND,a.admitted_at,a.discharged_at)/86400 END stay_days
FROM admission a LEFT JOIN visit v ON v.visit_key=a.visit_key AND v.patient_key=a.patient_key;

CREATE OR REPLACE VIEW cp_pharmacy AS
SELECT p.prescription_key,p.prescription_id,p.source_system,p.visit_key,v.department_key,
       p.medicine_code,p.prescribed_at,p.prescribed_quantity,
       COALESCE(f.qty,0) dispensed_quantity,COALESCE(f.fills,0) fills,
       CASE WHEN f.qty IS NULL OR f.qty=0 THEN 'UNDISPENSED'
            WHEN f.qty<p.prescribed_quantity THEN 'PARTIAL'
            WHEN f.qty>p.prescribed_quantity THEN 'EXCESS' ELSE 'MATCHED' END fill_status
FROM prescription p JOIN visit v ON v.visit_key=p.visit_key
LEFT JOIN (
    SELECT prescription_key,medicine_code,SUM(dispensed_quantity) qty,COUNT(*) fills
    FROM pharmacy_dispensing
    WHERE dispense_status IN ('DISPENSED','SUCCESS','COMPLETED','PARTIAL','PARTIALLY_DISPENSED')
    GROUP BY prescription_key,medicine_code
) f ON f.prescription_key=p.prescription_key AND f.medicine_code=p.medicine_code
WHERE p.prescription_status NOT IN ('CANCELLED','CANCELED','VOID');

CREATE OR REPLACE VIEW cp_billing AS
SELECT b.bill_key,b.bill_id,b.source_system,b.visit_key,v.department_key,b.bill_date,
       b.consultation_charge+b.lab_charge+b.pharmacy_charge gross,b.discount,b.net_amount,
       COALESCE(t.paid,0) collected,b.net_amount-COALESCE(t.paid,0) balance,
       CASE WHEN COALESCE(t.paid,0)=b.net_amount THEN 'FULLY_PAID'
            WHEN COALESCE(t.paid,0)=0 THEN 'UNPAID'
            WHEN t.paid<b.net_amount THEN 'PARTIAL' ELSE 'OVERPAID' END payment_state
FROM bill b JOIN visit v ON v.visit_key=b.visit_key
LEFT JOIN (SELECT bill_key,SUM(amount) paid FROM payment
           WHERE payment_status='SUCCESS' GROUP BY bill_key) t ON t.bill_key=b.bill_key
WHERE b.bill_status NOT IN ('CANCELLED','CANCELED','VOID','VOIDED');

-- One timeline event per source record, plus a separate discharge event.
-- A visit anchor is carried along each descendant, never joining siblings together.
CREATE OR REPLACE VIEW cp_journey AS
WITH events AS (
 SELECT patient_key,NULL department_key,NULL appointment_key,NULL visit_key,
        CAST(registration_date AS DATETIME) event_time,'Registration' stage,
        canonical_patient_id record_id,NULL parent_id,NULL source_system,'REGISTERED' state FROM patient
 UNION ALL
 SELECT patient_key,department_key,appointment_key,NULL,appointment_datetime,'Appointment',
        appointment_id,NULL,source_system,status FROM appointment
 UNION ALL
 SELECT patient_key,department_key,appointment_key,visit_key,checkin_time,'Visit',
        visit_id,NULL,source_system,visit_status FROM visit
 UNION ALL
 SELECT NULL,NULL,NULL,visit_key,ordered_at,'Lab order',lab_order_id,NULL,source_system,lab_status FROM lab_order
 UNION ALL
 SELECT NULL,NULL,NULL,visit_key,result_ready_at,'Lab result',lab_order_id,NULL,source_system,lab_status
 FROM lab_order WHERE result_ready_at IS NOT NULL
 UNION ALL
 SELECT NULL,NULL,NULL,visit_key,prescribed_at,'Prescription',prescription_id,NULL,source_system,prescription_status FROM prescription
 UNION ALL
 SELECT NULL,NULL,NULL,p.visit_key,f.dispensed_at,'Dispensing',f.dispense_id,p.prescription_id,f.source_system,f.dispense_status
 FROM pharmacy_dispensing f JOIN prescription p USING(prescription_key,medicine_code)
 UNION ALL
 SELECT NULL,NULL,NULL,visit_key,bill_date,'Bill',bill_id,NULL,source_system,bill_status FROM bill
 UNION ALL
 SELECT NULL,NULL,NULL,b.visit_key,t.payment_datetime,'Payment',t.payment_id,b.bill_id,t.source_system,t.payment_status
 FROM payment t JOIN bill b USING(bill_key)
 UNION ALL
 SELECT patient_key,NULL,NULL,visit_key,admitted_at,'Admission',admission_id,NULL,source_system,discharge_status FROM admission
 UNION ALL
 SELECT patient_key,NULL,NULL,visit_key,discharged_at,'Discharge',admission_id,NULL,source_system,discharge_status
 FROM admission WHERE discharged_at IS NOT NULL
)
SELECT p.canonical_patient_id,e.event_time,e.stage,e.record_id,e.parent_id,e.source_system,e.state,
       d.department_name,a.appointment_id,v.visit_id,e.visit_key
FROM events e
LEFT JOIN visit v ON v.visit_key=e.visit_key AND (e.patient_key IS NULL OR v.patient_key=e.patient_key)
JOIN patient p ON p.patient_key=COALESCE(e.patient_key,v.patient_key)
LEFT JOIN appointment a ON a.appointment_key=COALESCE(e.appointment_key,v.appointment_key)
 AND a.patient_key=p.patient_key
LEFT JOIN department d ON d.department_key=COALESCE(e.department_key,v.department_key);

CREATE OR REPLACE VIEW cp_exceptions AS
SELECT 'NO_VISIT' reason,a.source_system,a.appointment_id record_id,a.department_key,a.appointment_datetime event_time
FROM appointment a LEFT JOIN visit v ON a.appointment_key=v.appointment_key AND a.patient_key=v.patient_key
WHERE v.visit_key IS NULL
UNION ALL
SELECT 'NO_APPOINTMENT',v.source_system,v.visit_id,v.department_key,v.checkin_time
FROM visit v LEFT JOIN appointment a ON a.appointment_key=v.appointment_key AND a.patient_key=v.patient_key
WHERE a.appointment_key IS NULL
UNION ALL
SELECT 'LAB_WITHOUT_VISIT',l.source_system,l.lab_order_id,NULL,l.ordered_at
FROM lab_order l LEFT JOIN visit v USING(visit_key) WHERE v.visit_key IS NULL
UNION ALL
SELECT 'UNMATCHED_DISPENSING',f.source_system,f.dispense_id,NULL,f.dispensed_at
FROM pharmacy_dispensing f LEFT JOIN prescription p USING(prescription_key,medicine_code)
WHERE p.prescription_key IS NULL
UNION ALL
SELECT 'ORPHAN_PAYMENT',t.source_system,t.payment_id,NULL,t.payment_datetime
FROM payment t LEFT JOIN bill b USING(bill_key) WHERE b.bill_key IS NULL
UNION ALL
SELECT CONCAT('RX_',fill_status),source_system,prescription_id,department_key,prescribed_at
FROM cp_pharmacy WHERE fill_status<>'MATCHED'
UNION ALL
SELECT CONCAT('STAY_',stay_status),source_system,admission_id,department_key,admitted_at
FROM cp_stay WHERE stay_status<>'CLOSED';

-- Only report a run ID when the source/batch has one unambiguous successful writer.
CREATE OR REPLACE VIEW cp_collection_lineage AS
SELECT v.department_key,b.bill_date,b.bill_id,t.source_system,t.payment_id,t.amount,
       t.batch_id,'payments.csv' source_file,w.run_id
FROM payment t JOIN bill b USING(bill_key) JOIN visit v USING(visit_key)
LEFT JOIN (
 SELECT batch_id,CASE WHEN COUNT(DISTINCT run_id)=1 THEN MIN(run_id) END run_id
 FROM etl_run_control WHERE source_name IN ('payments.csv','payment','payments')
 AND status='SUCCESS' AND rows_inserted+rows_updated>0 GROUP BY batch_id
) w ON w.batch_id=t.batch_id
WHERE t.payment_status='SUCCESS' AND b.bill_status NOT IN ('CANCELLED','CANCELED','VOID','VOIDED');
