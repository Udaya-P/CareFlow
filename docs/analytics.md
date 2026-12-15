# Analytics

Admins see totals for every clinic. Doctors see totals for their own visits. PostgreSQL calculates every number from existing records when the page is opened. No AI model is involved, and nothing is estimated or cached.

Code: [apps/analytics](../backend/apps/analytics).

## Endpoints

| Endpoint | Access | Filters |
|---|---|---|
| `GET /api/analytics/admin/` | Admin | `date_from`, `date_to`, `clinic`, `department`, `doctor` |
| `GET /api/analytics/doctor/` | Doctor, own visits only | `date_from`, `date_to` |

- Dates are in Asia/Kolkata and both are included. The default is 30 days, ending today, and the maximum is 366 days.
- The doctor is always taken from the logged-in user. Any other filter a doctor sends is ignored.
- Responses contain no patients, reasons or clinical data.

| Part of the response | Contents |
|---|---|
| `summary` | The numbers defined below |
| `documentation` | Use of the documentation agent |
| `daily` | One row for every date, including dates without visits |
| `statuses` | Visits with each status |
| `clinics`, `departments`, `doctors` | Admin only. Visits in each, leaving out those without any. |

## Definitions

A visit belongs to the **date of its slot**, not the date it was booked.

| Metric | Definition |
|---|---|
| `total` | All appointments, with any status |
| `completed`, `cancelled`, `no_show` | Appointments with that status |
| `rescheduled` | Cancelled because the visit was moved. Part of `cancelled`. |
| `upcoming` | Booked or confirmed, with a start time in the future |
| `unresolved` | Booked or confirmed, but the end time has passed |
| `cancellation_rate` | Cancelled ÷ all appointments |
| `no_show_rate` | No-shows ÷ (no-shows + checked in + in progress + completed) |
| `average_waiting_minutes` | From check-in to the start of the consultation |
| `average_consultation_minutes` | From the start to the end of the consultation |
| `occupied_slots` | Slots that have started and have an appointment that is not cancelled or a no-show |
| `offered_slots` | Slots that have started and are active or occupied |
| `slot_utilization` | Occupied ÷ offered slots |

- Rates are percentages with one decimal. Without any data they are `null`, shown as "Not available", because 0% would be wrong.
- Averages use only visits with both times, in the right order. `waiting_visits` and `consultation_visits` say how many that is.
- A slot counts once, however often it was booked, cancelled and booked again.
- `documentation` counts requests by the date they were made. `generated` includes drafts reviewed later. Summaries from `seed_demo` are left out, because the agent did not write them.

## Queries

The doctor endpoint uses a fixed number of queries and the admin endpoint three more, whatever the period. Counts, averages and grouping are done in PostgreSQL. Only dates without visits are filled in by Python. There is no new index or cache, because the current data does not need one.

## Limitations

- **Rescheduled visits** can be recognized only by the cancellation reason that the system writes. A cancellation whose typed reason starts with "Rescheduled: " would be counted too.
- **Past capacity:** the database does not record when a slot was switched off. An unused slot that was switched off later is missing from `offered_slots`, so utilization can look slightly high.
- **No-shows who checked in** count as no-shows, and their wait is not included in the average.
- **Department names** repeat between clinics. The chart adds equal names together unless a clinic is chosen.
- The numbers are from when the page was opened. Reload it for newer ones.
