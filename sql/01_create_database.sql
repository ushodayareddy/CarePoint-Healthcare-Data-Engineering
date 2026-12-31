-- =====================================================
-- CarePoint Healthcare Data Engineering
-- Mission C: MySQL Healthcare Data Warehouse
-- Developer: Ushodaya Namala
-- =====================================================

CREATE DATABASE IF NOT EXISTS CarePoint_Healthcare_DW
CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;

USE CarePoint_Healthcare_DW;

SELECT
    DATABASE() AS Database_Name,
    VERSION() AS MySQL_Version,
    NOW() AS Connection_Time;
