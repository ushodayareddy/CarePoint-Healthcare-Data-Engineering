# CarePoint | Integrated team report

**Day 10 healthcare data engineering capstone · Evidence revision 0f96e7e**

The team linked two synthetic hospital data batches in a shared MySQL warehouse. The dashboard shows 8,900 appointments and 6,800 completed visits. Collections totalled ₹56,05,420 against ₹60,16,705 billed. The collection rate was 93.2%. Review is still open because 140 bills received more than their net amount.

## From source records to the warehouse

| Contributor | Responsibility | Evidence |
|---|---|---|
| Jyothsna | Missions A, B and F · profiling, cleaning, identity resolution, quarantine and history | [Data contract](../docs/Jyothsna_Data_Contract.md) |
| Ushodaya Namala | Missions C and D · warehouse, ETL, recovery and team integration | [Verified snapshot](../Evidence/Ushodaya/25_Warehouse_Verification.txt) |
| Shreya Thapa Magar | Missions E, G and H · reconciliation, analytics and dashboard | [Dashboard guide](../docs/Shreya.md) |

The first batch contained 56,571 business records. The second supplied 2,579 rows, including 2,534 new keys and 45 existing keys. Those 45 comprised 40 patients, one department, three lab orders and one bill. Reconstructing the current state yielded **56,571 + 2,534 = 59,105 rows**. The loader verified the combined snapshot before commit and compared it with the stored values afterwards.

| Domain | Warehouse rows |
|---|---|
| Identity and reference | 5,400 patients, 5,501 cross-references, 41 doctors and 9 departments |
| Care delivery | 8,900 appointments, 6,800 visits, 5,100 lab orders and 851 admissions |
| Medication | 6,800 prescriptions and 6,580 dispensing records |
| Finance | 6,635 bills and 6,488 payment records |

The 12 business tables sit alongside six control tables. The 5,440 Type 2 patient versions belong to the source history output. They are separate from the current patient count. The [handoff log](../Evidence/Ushodaya/24_Team_Handoff_Validation.txt) records the per-table comparison.

## Patient journey and service performance

The journey view has 59,263 events. A patient can have several events per encounter, including separate lab order and result events. The [patient timeline](../Screenshots/Ushodaya/28D_Patient_Journey.png) links registration, appointments, a visit, lab activity, medication and payment. Date-only bills and registrations do not establish the order of events within a day.

The 699 cancellations and 700 no-shows account for the 15.7% missed rate on the [overview](../Screenshots/Ushodaya/28A_Dashboard_Overview.png). Average wait to consultation was 20.0 minutes. All 5,100 lab orders had a result. A result that arrives late can still produce a warning after completion.

## Reconciliation

| Billing measure | Amount |
|---|---:|
| Net billed | ₹60,16,705 |
| Successful collections | ₹56,05,420 |
| Outstanding on bills with positive balances | ₹4,14,785 |
| Excess on overpaid bills | ₹3,500 |
| Net gap | ₹4,11,285 |

The [bill report](../outputs/shreya/09.csv) covers 5,868 exactly paid, 337 partially paid, 290 unpaid and 140 overpaid bills. Keep the excess separate when assigning follow-up work. The net gap understates the amount due on outstanding bills by ₹3,500. The loader preserved the original PAID codes for overpayments and calculated the exception separately.

The [pharmacy report](../outputs/shreya/07.csv) covers 6,042 exact matches, 387 short fills, 220 undispensed prescriptions and 151 excess fills. These 758 exceptions require review by prescription and medicine code. They are distinct from source validation warnings.

## Release decision

The [quality panel](../Screenshots/Ushodaya/28F_Data_Quality.png) shows the latest result for each source. Across both batches, 22 source checks recorded zero critical errors and 542 warnings. The latest batch accounts for 27 warnings. The corrected warehouse quarantine register is empty.

**Keep the dashboard in review mode.** Review the 140 excess payments, confirm the department and pharmacy exception dispositions, and document reconciliation sign-off before any change to publication status. The [test report](CarePoint_Testing_Report.md) records what was verified and which tests were skipped.
