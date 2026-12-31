-- Q01 in a narrow reporting window. Both variants use the same data.
-- The second allows the existing department/date composite index.
SET @key=(SELECT MIN(department_key) FROM department);
SET @day=(SELECT MIN(DATE(appointment_datetime)) FROM appointment WHERE department_key=@key);
EXPLAIN ANALYZE SELECT DATE(appointment_datetime),status,COUNT(*)
FROM appointment IGNORE INDEX (idx_appointment_dept_date)
WHERE department_key=@key AND appointment_datetime>=@day
AND appointment_datetime<@day+INTERVAL 1 DAY GROUP BY DATE(appointment_datetime),status;
EXPLAIN ANALYZE SELECT DATE(appointment_datetime),status,COUNT(*)
FROM appointment
WHERE department_key=@key AND appointment_datetime>=@day
AND appointment_datetime<@day+INTERVAL 1 DAY GROUP BY DATE(appointment_datetime),status;
