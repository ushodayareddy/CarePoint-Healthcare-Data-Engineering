-- =====================================================
-- CAREPOINT HEALTHCARE DATA ENGINEERING
-- Mission C - Operational and Financial Tables
-- Developer: Ushodaya Namala
-- =====================================================

USE CarePoint_Healthcare_DW;

-- 5. APPOINTMENT TABLE

CREATE TABLE IF NOT EXISTS appointment (

    appointment_key BIGINT AUTO_INCREMENT PRIMARY KEY,
    appointment_id VARCHAR(50) NOT NULL,
    patient_key BIGINT NOT NULL,
    department_key BIGINT NOT NULL,
    doctor_key BIGINT NOT NULL,
    appointment_datetime DATETIME NOT NULL,
    status VARCHAR(30) NOT NULL,
    source_system VARCHAR(50) NOT NULL,
    source_updated_at DATETIME,
    batch_id VARCHAR(50) NOT NULL,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT uq_appointment
        UNIQUE (source_system, appointment_id),

    CONSTRAINT fk_appointment_patient
        FOREIGN KEY (patient_key)
        REFERENCES patient(patient_key),

    CONSTRAINT fk_appointment_department
        FOREIGN KEY (department_key)
        REFERENCES department(department_key),

    CONSTRAINT fk_appointment_doctor
        FOREIGN KEY (doctor_key)
        REFERENCES doctor(doctor_key),

    CONSTRAINT chk_appointment_status
        CHECK (status IN (
            'SCHEDULED','CONFIRMED','COMPLETED',
            'CANCELLED','NO_SHOW','RESCHEDULED'
        )),

    INDEX idx_appointment_datetime (appointment_datetime),
    INDEX idx_appointment_status (status),
    INDEX idx_appointment_dept_date
        (department_key, appointment_datetime)

) ENGINE=InnoDB;


-- 6. VISIT TABLE

CREATE TABLE IF NOT EXISTS visit (

    visit_key BIGINT AUTO_INCREMENT PRIMARY KEY,
    visit_id VARCHAR(50) NOT NULL,
    appointment_key BIGINT,
    patient_key BIGINT NOT NULL,
    department_key BIGINT NOT NULL,
    checkin_time DATETIME NOT NULL,
    consultation_start DATETIME,
    consultation_end DATETIME,
    visit_status VARCHAR(30) NOT NULL,
    source_system VARCHAR(50) NOT NULL DEFAULT 'CAREPOINT',
    source_updated_at DATETIME,
    batch_id VARCHAR(50) NOT NULL,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT uq_visit
        UNIQUE (source_system, visit_id),

    CONSTRAINT fk_visit_appointment
        FOREIGN KEY (appointment_key)
        REFERENCES appointment(appointment_key),

    CONSTRAINT fk_visit_patient
        FOREIGN KEY (patient_key)
        REFERENCES patient(patient_key),

    CONSTRAINT fk_visit_department
        FOREIGN KEY (department_key)
        REFERENCES department(department_key),

    CONSTRAINT chk_visit_start
        CHECK (
            consultation_start IS NULL
            OR consultation_start >= checkin_time
        ),

    CONSTRAINT chk_visit_end
        CHECK (
            consultation_end IS NULL
            OR (
                consultation_start IS NOT NULL
                AND consultation_end >= consultation_start
            )
        ),

    INDEX idx_visit_checkin (checkin_time),
    INDEX idx_visit_status (visit_status),
    INDEX idx_visit_patient_date (patient_key, checkin_time)

) ENGINE=InnoDB;


-- 7. LABORATORY ORDER TABLE

CREATE TABLE IF NOT EXISTS lab_order (

    lab_order_key BIGINT AUTO_INCREMENT PRIMARY KEY,
    lab_order_id VARCHAR(50) NOT NULL,
    visit_key BIGINT NOT NULL,
    test_code VARCHAR(50) NOT NULL,
    ordered_at DATETIME NOT NULL,
    sample_collected_at DATETIME,
    result_ready_at DATETIME,
    lab_status VARCHAR(30) NOT NULL,
    source_system VARCHAR(50) NOT NULL DEFAULT 'CAREPOINT',
    source_updated_at DATETIME,
    batch_id VARCHAR(50) NOT NULL,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT uq_lab_order
        UNIQUE (source_system, lab_order_id),

    CONSTRAINT fk_lab_visit
        FOREIGN KEY (visit_key)
        REFERENCES visit(visit_key),

    CONSTRAINT chk_lab_collection
        CHECK (
            sample_collected_at IS NULL
            OR sample_collected_at >= ordered_at
        ),

    CONSTRAINT chk_lab_result
        CHECK (
            result_ready_at IS NULL
            OR (
                sample_collected_at IS NOT NULL
                AND result_ready_at >= sample_collected_at
            )
        ),

    INDEX idx_lab_test_code (test_code),
    INDEX idx_lab_status (lab_status),
    INDEX idx_lab_ordered_at (ordered_at),
    INDEX idx_lab_incremental (source_updated_at)

) ENGINE=InnoDB;


-- 8. PRESCRIPTION TABLE

CREATE TABLE IF NOT EXISTS prescription (

    prescription_key BIGINT AUTO_INCREMENT PRIMARY KEY,
    prescription_id VARCHAR(50) NOT NULL,
    visit_key BIGINT NOT NULL,
    medicine_code VARCHAR(50) NOT NULL,
    prescribed_quantity DECIMAL(12,3) NOT NULL,
    prescribed_at DATETIME NOT NULL,
    prescription_status VARCHAR(30) NOT NULL,
    source_system VARCHAR(50) NOT NULL DEFAULT 'CAREPOINT',
    source_updated_at DATETIME,
    batch_id VARCHAR(50) NOT NULL,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT uq_prescription
        UNIQUE (source_system, prescription_id),

    CONSTRAINT uq_prescription_medicine
        UNIQUE (prescription_key, medicine_code),

    CONSTRAINT fk_prescription_visit
        FOREIGN KEY (visit_key)
        REFERENCES visit(visit_key),

    CONSTRAINT chk_prescription_quantity
        CHECK (prescribed_quantity > 0),

    INDEX idx_prescription_medicine (medicine_code),
    INDEX idx_prescribed_at (prescribed_at)

) ENGINE=InnoDB;


-- 9. PHARMACY DISPENSING TABLE

CREATE TABLE IF NOT EXISTS pharmacy_dispensing (

    dispense_key BIGINT AUTO_INCREMENT PRIMARY KEY,
    dispense_id VARCHAR(50) NOT NULL,
    prescription_key BIGINT NOT NULL,
    medicine_code VARCHAR(50) NOT NULL,
    dispensed_quantity DECIMAL(12,3) NOT NULL,
    dispensed_at DATETIME NOT NULL,
    dispense_status VARCHAR(30) NOT NULL,
    source_system VARCHAR(50) NOT NULL DEFAULT 'CAREPOINT',
    source_updated_at DATETIME,
    batch_id VARCHAR(50) NOT NULL,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT uq_dispense
        UNIQUE (source_system, dispense_id),

    CONSTRAINT fk_dispense_prescription_medicine
        FOREIGN KEY (prescription_key, medicine_code)
        REFERENCES prescription(prescription_key, medicine_code),

    CONSTRAINT chk_dispense_quantity
        CHECK (dispensed_quantity >= 0),

    INDEX idx_dispensed_at (dispensed_at),
    INDEX idx_dispense_medicine (medicine_code),
    INDEX idx_dispense_status (dispense_status)

) ENGINE=InnoDB;


-- 10. ADMISSION AND DISCHARGE TABLE

CREATE TABLE IF NOT EXISTS admission (

    admission_key BIGINT AUTO_INCREMENT PRIMARY KEY,
    admission_id VARCHAR(50) NOT NULL,
    patient_key BIGINT NOT NULL,
    visit_key BIGINT,
    ward_id VARCHAR(50) NOT NULL,
    admitted_at DATETIME NOT NULL,
    discharged_at DATETIME,
    discharge_status VARCHAR(30) NOT NULL,
    source_system VARCHAR(50) NOT NULL DEFAULT 'CAREPOINT',
    source_updated_at DATETIME,
    batch_id VARCHAR(50) NOT NULL,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT uq_admission
        UNIQUE (source_system, admission_id),

    CONSTRAINT fk_admission_patient
        FOREIGN KEY (patient_key)
        REFERENCES patient(patient_key),

    CONSTRAINT fk_admission_visit
        FOREIGN KEY (visit_key)
        REFERENCES visit(visit_key),

    CONSTRAINT chk_admission_chronology
        CHECK (
            discharged_at IS NULL
            OR discharged_at >= admitted_at
        ),

    INDEX idx_admission_date (admitted_at),
    INDEX idx_discharge_date (discharged_at),
    INDEX idx_admission_ward (ward_id),
    INDEX idx_discharge_status (discharge_status)

) ENGINE=InnoDB;


-- 11. BILL TABLE

CREATE TABLE IF NOT EXISTS bill (

    bill_key BIGINT AUTO_INCREMENT PRIMARY KEY,
    bill_id VARCHAR(50) NOT NULL,
    visit_key BIGINT NOT NULL,
    bill_date DATE NOT NULL,

    consultation_charge DECIMAL(15,2) NOT NULL DEFAULT 0.00,
    lab_charge DECIMAL(15,2) NOT NULL DEFAULT 0.00,
    pharmacy_charge DECIMAL(15,2) NOT NULL DEFAULT 0.00,
    discount DECIMAL(15,2) NOT NULL DEFAULT 0.00,
    net_amount DECIMAL(15,2) NOT NULL,

    bill_status VARCHAR(30) NOT NULL,
    source_system VARCHAR(50) NOT NULL DEFAULT 'CAREPOINT',
    source_updated_at DATETIME,
    batch_id VARCHAR(50) NOT NULL,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT uq_bill
        UNIQUE (source_system, bill_id),

    CONSTRAINT fk_bill_visit
        FOREIGN KEY (visit_key)
        REFERENCES visit(visit_key),

    CONSTRAINT chk_consultation_charge
        CHECK (consultation_charge >= 0),

    CONSTRAINT chk_lab_charge
        CHECK (lab_charge >= 0),

    CONSTRAINT chk_pharmacy_charge
        CHECK (pharmacy_charge >= 0),

    CONSTRAINT chk_discount
        CHECK (discount >= 0),

    CONSTRAINT chk_net_amount
        CHECK (net_amount >= 0),

    CONSTRAINT chk_bill_calculation
        CHECK (
            net_amount =
            consultation_charge +
            lab_charge +
            pharmacy_charge -
            discount
        ),

    INDEX idx_bill_date (bill_date),
    INDEX idx_bill_status (bill_status),
    INDEX idx_bill_incremental (source_updated_at)

) ENGINE=InnoDB;


-- 12. PAYMENT TABLE

CREATE TABLE IF NOT EXISTS payment (

    payment_key BIGINT AUTO_INCREMENT PRIMARY KEY,
    payment_id VARCHAR(50) NOT NULL,
    bill_key BIGINT NOT NULL,
    payment_datetime DATETIME NOT NULL,
    amount DECIMAL(15,2) NOT NULL,
    payment_mode VARCHAR(30) NOT NULL,
    payment_status VARCHAR(30) NOT NULL,
    transaction_reference VARCHAR(100) NOT NULL,
    source_system VARCHAR(50) NOT NULL DEFAULT 'CAREPOINT',
    source_updated_at DATETIME,
    batch_id VARCHAR(50) NOT NULL,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT uq_payment
        UNIQUE (source_system, payment_id),

    CONSTRAINT uq_payment_transaction
        UNIQUE (source_system, transaction_reference),

    CONSTRAINT fk_payment_bill
        FOREIGN KEY (bill_key)
        REFERENCES bill(bill_key),

    CONSTRAINT chk_payment_amount
        CHECK (amount >= 0),

    CONSTRAINT chk_payment_status
        CHECK (payment_status IN (
            'SUCCESS','FAILED','PENDING',
            'CANCELLED','REFUNDED'
        )),

    INDEX idx_payment_datetime (payment_datetime),
    INDEX idx_payment_status (payment_status),
    INDEX idx_payment_mode (payment_mode),
    INDEX idx_payment_incremental (source_updated_at)

) ENGINE=InnoDB;

