-- =====================================================
-- CAREPOINT HEALTHCARE DATA ENGINEERING
-- Mission C & D - Technical and Audit Tables
-- Developer: Ushodaya Namala
-- =====================================================

USE CarePoint_Healthcare_DW;

-- 13. ETL RUN CONTROL

CREATE TABLE IF NOT EXISTS etl_run_control (

    run_control_key BIGINT AUTO_INCREMENT PRIMARY KEY,

    run_id VARCHAR(100) NOT NULL,
    batch_id VARCHAR(50) NOT NULL,
    source_name VARCHAR(100) NOT NULL,

    load_mode ENUM(
        'FULL',
        'INCREMENTAL',
        'CDC',
        'RECOVERY'
    ) NOT NULL,

    start_time DATETIME(6) NOT NULL
        DEFAULT CURRENT_TIMESTAMP(6),

    end_time DATETIME(6),

    status ENUM(
        'STARTED',
        'RUNNING',
        'SUCCESS',
        'FAILED',
        'PARTIAL_SUCCESS',
        'SKIPPED'
    ) NOT NULL DEFAULT 'STARTED',

    rows_read BIGINT UNSIGNED NOT NULL DEFAULT 0,
    rows_inserted BIGINT UNSIGNED NOT NULL DEFAULT 0,
    rows_updated BIGINT UNSIGNED NOT NULL DEFAULT 0,
    rows_deleted BIGINT UNSIGNED NOT NULL DEFAULT 0,
    rows_rejected BIGINT UNSIGNED NOT NULL DEFAULT 0,
    rows_skipped BIGINT UNSIGNED NOT NULL DEFAULT 0,

    error_summary TEXT,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_run_source
        UNIQUE (run_id, source_name),

    CONSTRAINT chk_run_time
        CHECK (
            end_time IS NULL
            OR end_time >= start_time
        ),

    INDEX idx_run_batch (batch_id),
    INDEX idx_run_status (status),
    INDEX idx_run_source (source_name),
    INDEX idx_run_start (start_time)

) ENGINE=InnoDB;


-- 14. ETL WATERMARK

CREATE TABLE IF NOT EXISTS etl_watermark (

    watermark_key BIGINT AUTO_INCREMENT PRIMARY KEY,

    source_name VARCHAR(100) NOT NULL,

    watermark_column VARCHAR(100) NOT NULL,

    last_watermark DATETIME(6),

    last_source_sequence BIGINT UNSIGNED,

    last_record_id VARCHAR(100),

    last_successful_run_id VARCHAR(100),

    last_batch_id VARCHAR(50),

    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT uq_watermark_source
        UNIQUE (source_name),

    INDEX idx_watermark_value (last_watermark)

) ENGINE=InnoDB;


-- 15. QUARANTINE RECORDS

CREATE TABLE IF NOT EXISTS quarantine_records (

    quarantine_key BIGINT AUTO_INCREMENT PRIMARY KEY,

    run_id VARCHAR(100) NOT NULL,

    batch_id VARCHAR(50) NOT NULL,

    source_name VARCHAR(100) NOT NULL,

    source_record_id VARCHAR(100),

    reason_code VARCHAR(100) NOT NULL,

    reason_description TEXT,

    severity ENUM(
        'CRITICAL',
        'WARNING'
    ) NOT NULL,

    original_record JSON NOT NULL,

    resolution_status ENUM(
        'PENDING',
        'CORRECTED',
        'REJECTED',
        'UNRESOLVED',
        'REPROCESSED'
    ) NOT NULL DEFAULT 'PENDING',

    processing_timestamp DATETIME(6)
        DEFAULT CURRENT_TIMESTAMP(6),

    resolved_at DATETIME(6),

    resolution_notes TEXT,

    INDEX idx_quarantine_run (run_id),
    INDEX idx_quarantine_batch (batch_id),
    INDEX idx_quarantine_source (source_name),
    INDEX idx_quarantine_reason (reason_code),
    INDEX idx_quarantine_severity (severity),
    INDEX idx_quarantine_status (resolution_status)

) ENGINE=InnoDB;


-- 16. DATA QUALITY RESULTS

CREATE TABLE IF NOT EXISTS data_quality_results (

    quality_key BIGINT AUTO_INCREMENT PRIMARY KEY,

    run_id VARCHAR(100) NOT NULL,

    batch_id VARCHAR(50) NOT NULL,

    source_name VARCHAR(100) NOT NULL,

    total_records BIGINT UNSIGNED NOT NULL DEFAULT 0,

    accepted_records BIGINT UNSIGNED NOT NULL DEFAULT 0,

    rejected_records BIGINT UNSIGNED NOT NULL DEFAULT 0,

    duplicate_records BIGINT UNSIGNED NOT NULL DEFAULT 0,

    unresolved_records BIGINT UNSIGNED NOT NULL DEFAULT 0,

    late_arriving_records BIGINT UNSIGNED NOT NULL DEFAULT 0,

    critical_errors BIGINT UNSIGNED NOT NULL DEFAULT 0,

    warning_count BIGINT UNSIGNED NOT NULL DEFAULT 0,

    quality_score DECIMAL(5,2) NOT NULL DEFAULT 0.00,

    quality_status ENUM(
        'PASS',
        'WARNING',
        'FAIL'
    ) NOT NULL,

    checked_at DATETIME(6)
        DEFAULT CURRENT_TIMESTAMP(6),

    CONSTRAINT uq_quality_run_source
        UNIQUE (run_id, source_name),

    CONSTRAINT chk_quality_score
        CHECK (quality_score BETWEEN 0 AND 100),

    CONSTRAINT chk_accepted_count
        CHECK (accepted_records <= total_records),

    INDEX idx_quality_batch (batch_id),
    INDEX idx_quality_source (source_name),
    INDEX idx_quality_status (quality_status)

) ENGINE=InnoDB;


-- 17. RECOVERY LOG

CREATE TABLE IF NOT EXISTS recovery_log (

    recovery_key BIGINT AUTO_INCREMENT PRIMARY KEY,

    recovery_id VARCHAR(100) NOT NULL,

    original_run_id VARCHAR(100) NOT NULL,

    recovery_run_id VARCHAR(100),

    batch_id VARCHAR(50) NOT NULL,

    source_name VARCHAR(100) NOT NULL,

    incident_id VARCHAR(50),

    failure_reason TEXT NOT NULL,

    recovery_action TEXT NOT NULL,

    recovery_status ENUM(
        'PENDING',
        'IN_PROGRESS',
        'SUCCESS',
        'FAILED',
        'CANCELLED'
    ) NOT NULL DEFAULT 'PENDING',

    rows_before BIGINT UNSIGNED NOT NULL DEFAULT 0,

    rows_after BIGINT UNSIGNED NOT NULL DEFAULT 0,

    recovery_start DATETIME(6)
        DEFAULT CURRENT_TIMESTAMP(6),

    recovery_end DATETIME(6),

    validation_result TEXT,

    executed_by VARCHAR(100),

    CONSTRAINT uq_recovery_id
        UNIQUE (recovery_id),

    CONSTRAINT chk_recovery_time
        CHECK (
            recovery_end IS NULL
            OR recovery_end >= recovery_start
        ),

    INDEX idx_original_run (original_run_id),
    INDEX idx_recovery_batch (batch_id),
    INDEX idx_recovery_status (recovery_status),
    INDEX idx_recovery_incident (incident_id)

) ENGINE=InnoDB;


-- 18. PUBLICATION STATUS

CREATE TABLE IF NOT EXISTS publication_status (

    publication_key BIGINT AUTO_INCREMENT PRIMARY KEY,

    run_id VARCHAR(100) NOT NULL,

    batch_id VARCHAR(50) NOT NULL,

    dataset_name VARCHAR(100) NOT NULL,

    quality_status ENUM(
        'PASS',
        'WARNING',
        'FAIL'
    ) NOT NULL,

    reconciliation_status ENUM(
        'PASS',
        'FAIL',
        'PENDING'
    ) NOT NULL,

    publication_status ENUM(
        'PENDING',
        'PUBLISHED',
        'BLOCKED'
    ) NOT NULL DEFAULT 'PENDING',

    blocking_reason TEXT,

    published_at DATETIME(6),

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT uq_publication_run
        UNIQUE (run_id, dataset_name),

    CONSTRAINT chk_publication_gate
        CHECK (
            publication_status <> 'PUBLISHED'
            OR (
                quality_status IN ('PASS','WARNING')
                AND reconciliation_status = 'PASS'
                AND published_at IS NOT NULL
            )
        ),

    INDEX idx_publication_batch (batch_id),
    INDEX idx_publication_status (publication_status),
    INDEX idx_publication_dataset (dataset_name)

) ENGINE=InnoDB;

