-- =====================================================
-- CAREPOINT HEALTHCARE DATA ENGINEERING
-- Mission C - Master and Identity Tables
-- Developer: Ushodaya Namala
-- =====================================================

USE CarePoint_Healthcare_DW;

-- 1. DEPARTMENT MASTER

CREATE TABLE IF NOT EXISTS department (

    department_key BIGINT AUTO_INCREMENT PRIMARY KEY,

    department_id VARCHAR(50) NOT NULL,

    department_name VARCHAR(150) NOT NULL,

    department_type VARCHAR(80) NOT NULL,

    active_flag BOOLEAN NOT NULL DEFAULT TRUE,

    source_system VARCHAR(50) NOT NULL DEFAULT 'CAREPOINT',

    batch_id VARCHAR(50) NOT NULL,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT uq_department_id
        UNIQUE (department_id),

    CONSTRAINT chk_department_active
        CHECK (active_flag IN (0,1)),

    INDEX idx_department_type (department_type),

    INDEX idx_department_active (active_flag)

) ENGINE=InnoDB;


-- 2. DOCTOR MASTER

CREATE TABLE IF NOT EXISTS doctor (

    doctor_key BIGINT AUTO_INCREMENT PRIMARY KEY,

    doctor_id VARCHAR(50) NOT NULL,

    doctor_name_token VARCHAR(100),

    department_key BIGINT NOT NULL,

    specialization VARCHAR(100),

    active_flag BOOLEAN NOT NULL DEFAULT TRUE,

    source_system VARCHAR(50) NOT NULL DEFAULT 'CAREPOINT',

    batch_id VARCHAR(50) NOT NULL,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT uq_doctor_id
        UNIQUE (doctor_id),

    CONSTRAINT fk_doctor_department
        FOREIGN KEY (department_key)
        REFERENCES department(department_key),

    CONSTRAINT chk_doctor_active
        CHECK (active_flag IN (0,1)),

    INDEX idx_doctor_department (department_key),

    INDEX idx_doctor_specialization (specialization)

) ENGINE=InnoDB;


-- 3. CANONICAL PATIENT MASTER

CREATE TABLE IF NOT EXISTS patient (

    patient_key BIGINT AUTO_INCREMENT PRIMARY KEY,

    canonical_patient_id VARCHAR(50) NOT NULL,

    name_token VARCHAR(150),

    dob DATE,

    gender_code VARCHAR(20),

    phone_token VARCHAR(150),

    city VARCHAR(100),

    registration_date DATE NOT NULL,

    source_updated_at DATETIME,

    active_flag BOOLEAN NOT NULL DEFAULT TRUE,

    batch_id VARCHAR(50) NOT NULL,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT uq_canonical_patient
        UNIQUE (canonical_patient_id),

    CONSTRAINT chk_patient_dates
        CHECK (dob IS NULL OR dob <= registration_date),

    CONSTRAINT chk_patient_active
        CHECK (active_flag IN (0,1)),

    INDEX idx_patient_city (city),

    INDEX idx_patient_registration (registration_date),

    INDEX idx_patient_source_update (source_updated_at)

) ENGINE=InnoDB;


-- 4. PATIENT CROSS REFERENCE

CREATE TABLE IF NOT EXISTS patient_cross_reference (

    cross_reference_key BIGINT AUTO_INCREMENT PRIMARY KEY,

    source_system VARCHAR(50) NOT NULL,

    source_patient_id VARCHAR(50) NOT NULL,

    patient_key BIGINT,

    match_method VARCHAR(100) NOT NULL,

    confidence_score DECIMAL(5,2),

    resolution_status ENUM(
        'MATCHED',
        'UNRESOLVED',
        'REJECTED'
    ) NOT NULL,

    resolution_reason VARCHAR(255),

    batch_id VARCHAR(50) NOT NULL,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT uq_source_patient
        UNIQUE (source_system, source_patient_id),

    CONSTRAINT fk_cross_reference_patient
        FOREIGN KEY (patient_key)
        REFERENCES patient(patient_key),

    CONSTRAINT chk_confidence_score
        CHECK (
            confidence_score IS NULL
            OR confidence_score BETWEEN 0 AND 100
        ),

    CONSTRAINT chk_identity_resolution
        CHECK (
            (resolution_status = 'MATCHED'
                AND patient_key IS NOT NULL)
            OR
            (resolution_status IN ('UNRESOLVED','REJECTED')
                AND patient_key IS NULL)
        ),

    INDEX idx_cross_reference_patient (patient_key),

    INDEX idx_resolution_status (resolution_status)

) ENGINE=InnoDB;

