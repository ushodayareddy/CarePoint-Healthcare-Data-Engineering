# Shreya Thapa Magar | CarePoint Day 10

Speaking script for the silent 80-second [walkthrough](walkthrough.mp4). Start each paragraph at the time shown. The video uses the team’s cleaned synthetic batches in the isolated analytics warehouse.

## 00:00  Operations overview

Hi, I’m Shreya. I built CarePoint’s patient journey, reconciliation reports and Streamlit dashboard. This overview combines both cleaned batches across nine departments.

## 00:10  SQL reports

I wrote twelve MySQL reports. Here I’m showing how the first query groups appointments by day, department and status. Each report can be exported.

## 00:20  Patient journey

I used a canonical patient ID to bring events together. In this Pediatrics visit, we can follow the lab order, prescription, dispensing and payment.

## 00:30  Pharmacy

I grouped fills by prescription and medicine. For our example, all three prescribed units were dispensed. Across the dataset, 758 prescriptions need review.

## 00:40  Billing

I summed successful payments per bill before comparing them with the net amount. Our example bill was fully paid at 910 rupees.

## 00:50  Collections

I checked collections against the source files. We collected just over 5.6 million rupees. The dashboard rounds the collection rate to 93.2 percent.

## 01:00  Data freshness

Three lab results were still pending after batch one. Batch two updated those orders. The dashboard keeps the quality warning visible alongside the last successful load.

## 01:10  Validation

I compared both batches with the final snapshot and tested all five dashboard sections. The team data check and thirteen separate demo tests passed. Thank you.
