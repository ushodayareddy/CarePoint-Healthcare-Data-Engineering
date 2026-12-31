-- MySQL session filters are optional. Dates inclusive, department is a surrogate key.
-- SET @from_day='2026-01-01', @to_day='2026-01-31', @dept=NULL, @hours=24;
-- 01 Daily appointments
SELECT DATE(a.appointment_datetime) day_key,d.department_name,a.status,COUNT(*) appointments
FROM appointment a JOIN department d USING(department_key)
WHERE a.appointment_datetime>=COALESCE(@from_day,'1000-01-01')
 AND a.appointment_datetime<DATE_ADD(COALESCE(@to_day,'9999-12-30'),INTERVAL 1 DAY)
 AND (@dept IS NULL OR a.department_key=@dept)
GROUP BY day_key,d.department_key,d.department_name,a.status ORDER BY 1,2,3;

-- 02 Appointment conversion
WITH bookings AS (
 SELECT a.department_key,EXISTS(SELECT 1 FROM visit v WHERE v.appointment_key=a.appointment_key
 AND v.patient_key=a.patient_key) converted
 FROM appointment a WHERE a.appointment_datetime>=COALESCE(@from_day,'1000-01-01')
 AND a.appointment_datetime<DATE_ADD(COALESCE(@to_day,'9999-12-30'),INTERVAL 1 DAY)
 AND (@dept IS NULL OR a.department_key=@dept)
)
SELECT d.department_name,COUNT(*) booked,SUM(converted) converted,ROUND(100*AVG(converted),2) conversion_pct
FROM bookings JOIN department d USING(department_key) GROUP BY d.department_key,d.department_name ORDER BY 1;

-- 03 Waiting by check-in day
SELECT DATE(checkin_time) day_key,d.department_name,COUNT(wait_min) timed_visits,
       ROUND(AVG(wait_min),2) avg_wait_min
FROM cp_visit JOIN department d USING(department_key)
WHERE checkin_time>=COALESCE(@from_day,'1000-01-01')
 AND checkin_time<DATE_ADD(COALESCE(@to_day,'9999-12-30'),INTERVAL 1 DAY)
 AND (@dept IS NULL OR department_key=@dept)
GROUP BY day_key,d.department_key,d.department_name ORDER BY 1,2;

-- 04 Consultation duration
SELECT d.department_name,COUNT(consult_min) timed_visits,ROUND(AVG(consult_min),2) avg_consult_min
FROM cp_visit JOIN department d USING(department_key)
WHERE checkin_time>=COALESCE(@from_day,'1000-01-01')
 AND checkin_time<DATE_ADD(COALESCE(@to_day,'9999-12-30'),INTERVAL 1 DAY)
 AND (@dept IS NULL OR department_key=@dept)
GROUP BY d.department_key,d.department_name ORDER BY 1;

-- 05 Lab turnaround
SELECT test_code,d.department_name,COUNT(turnaround_min) resulted,ROUND(AVG(turnaround_min),2) avg_turnaround_min
FROM cp_lab JOIN department d USING(department_key)
WHERE ordered_at>=COALESCE(@from_day,'1000-01-01')
 AND ordered_at<DATE_ADD(COALESCE(@to_day,'9999-12-30'),INTERVAL 1 DAY)
 AND (@dept IS NULL OR department_key=@dept)
GROUP BY test_code,d.department_key,d.department_name ORDER BY 1,2;

-- 06 Overdue lab orders
SELECT l.source_system,l.lab_order_id,d.department_name,l.test_code,l.ordered_at,
       ROUND(TIMESTAMPDIFF(SECOND,l.ordered_at,NOW())/3600,1) age_hours
FROM cp_lab l JOIN department d USING(department_key)
WHERE pending AND ordered_at<DATE_SUB(NOW(),INTERVAL COALESCE(@hours,24) HOUR)
 AND ordered_at>=COALESCE(@from_day,'1000-01-01')
 AND ordered_at<DATE_ADD(COALESCE(@to_day,'9999-12-30'),INTERVAL 1 DAY)
 AND (@dept IS NULL OR department_key=@dept) ORDER BY ordered_at;

-- 07 Prescription fulfilment
SELECT cp_pharmacy.source_system,prescription_id,d.department_name,prescribed_at,medicine_code,
       prescribed_quantity,dispensed_quantity,dispensed_quantity-prescribed_quantity variance_qty,fill_status
FROM cp_pharmacy JOIN department d USING(department_key)
WHERE prescribed_at>=COALESCE(@from_day,'1000-01-01')
 AND prescribed_at<DATE_ADD(COALESCE(@to_day,'9999-12-30'),INTERVAL 1 DAY)
 AND (@dept IS NULL OR department_key=@dept) ORDER BY prescribed_at,prescription_id;

-- 08 Daily revenue
SELECT bill_date,d.department_name,SUM(gross) gross,SUM(discount) discount,
       SUM(net_amount) net_revenue,SUM(collected) collected
FROM cp_billing JOIN department d USING(department_key)
WHERE bill_date BETWEEN COALESCE(@from_day,'1000-01-01') AND COALESCE(@to_day,'9999-12-31')
 AND (@dept IS NULL OR department_key=@dept)
GROUP BY bill_date,d.department_key,d.department_name ORDER BY 1,2;

-- 09 Bill reconciliation
SELECT cp_billing.source_system,bill_id,bill_date,d.department_name,net_amount,collected,balance,payment_state
FROM cp_billing JOIN department d USING(department_key)
WHERE bill_date BETWEEN COALESCE(@from_day,'1000-01-01') AND COALESCE(@to_day,'9999-12-31')
 AND (@dept IS NULL OR department_key=@dept) ORDER BY bill_date,bill_id;

-- 10 Inpatient stays
SELECT COALESCE(d.department_name,'Unlinked') department_name,COUNT(*) admissions,
       ROUND(AVG(stay_days),2) avg_days,SUM(stay_status='PENDING') pending_discharge,
       SUM(stay_status='INVALID') invalid_stays
FROM cp_stay LEFT JOIN department d USING(department_key)
WHERE admitted_at>=COALESCE(@from_day,'1000-01-01')
 AND admitted_at<DATE_ADD(COALESCE(@to_day,'9999-12-30'),INTERVAL 1 DAY)
 AND (@dept IS NULL OR cp_stay.department_key=@dept)
GROUP BY d.department_key,d.department_name ORDER BY 1;

-- 11 Canonical revisits
WITH history AS (
 SELECT patient_key,department_key,checkin_time,
 ROW_NUMBER() OVER(PARTITION BY patient_key ORDER BY checkin_time,visit_key) seq
 FROM visit WHERE visit_status='COMPLETED'
)
SELECT p.canonical_patient_id,COUNT(*) completed,SUM(seq>1) revisits
FROM history JOIN patient p USING(patient_key)
WHERE checkin_time>=COALESCE(@from_day,'1000-01-01')
 AND checkin_time<DATE_ADD(COALESCE(@to_day,'9999-12-30'),INTERVAL 1 DAY)
 AND (@dept IS NULL OR department_key=@dept)
GROUP BY p.patient_key,p.canonical_patient_id ORDER BY revisits DESC,1;

-- 12 Department scorecard
WITH a AS (
 SELECT department_key,COUNT(*) appointments,SUM(status IN ('CANCELLED','NO_SHOW')) missed FROM appointment
 WHERE appointment_datetime>=COALESCE(@from_day,'1000-01-01')
 AND appointment_datetime<DATE_ADD(COALESCE(@to_day,'9999-12-30'),INTERVAL 1 DAY) GROUP BY department_key
), v AS (
 SELECT department_key,COUNT(*) visits,SUM(visit_status='COMPLETED') completed,
 SUM(wait_min) wait_sum,COUNT(wait_min) timed FROM cp_visit
 WHERE checkin_time>=COALESCE(@from_day,'1000-01-01')
 AND checkin_time<DATE_ADD(COALESCE(@to_day,'9999-12-30'),INTERVAL 1 DAY) GROUP BY department_key
), l AS (
 SELECT department_key,COUNT(*) labs,SUM(pending) pending FROM cp_lab
 WHERE ordered_at>=COALESCE(@from_day,'1000-01-01')
 AND ordered_at<DATE_ADD(COALESCE(@to_day,'9999-12-30'),INTERVAL 1 DAY) GROUP BY department_key
), r AS (
 SELECT department_key,COUNT(*) prescriptions,SUM(fill_status<>'MATCHED') exceptions FROM cp_pharmacy
 WHERE prescribed_at>=COALESCE(@from_day,'1000-01-01')
 AND prescribed_at<DATE_ADD(COALESCE(@to_day,'9999-12-30'),INTERVAL 1 DAY) GROUP BY department_key
), b AS (
 SELECT department_key,SUM(net_amount) revenue,SUM(collected) receipts FROM cp_billing
 WHERE bill_date BETWEEN COALESCE(@from_day,'1000-01-01') AND COALESCE(@to_day,'9999-12-31') GROUP BY department_key
)
SELECT d.department_name,COALESCE(appointments,0) appointments,COALESCE(missed,0) missed,
 COALESCE(visits,0) visits,COALESCE(completed,0) completed,COALESCE(wait_sum,0) wait_sum,
 COALESCE(timed,0) timed,COALESCE(labs,0) labs,COALESCE(pending,0) pending,
 COALESCE(prescriptions,0) prescriptions,COALESCE(exceptions,0) rx_exceptions,
 COALESCE(revenue,0) net_revenue,COALESCE(receipts,0) collected
FROM department d LEFT JOIN a USING(department_key) LEFT JOIN v USING(department_key)
LEFT JOIN l USING(department_key) LEFT JOIN r USING(department_key) LEFT JOIN b USING(department_key)
WHERE @dept IS NULL OR d.department_key=@dept ORDER BY appointments DESC,1;
