# Core layout CSV (BP162 — 3 year plan)

Edit `data/seed/bp162_core_layout.csv` and restart the app.

## Format

```csv
study_year,semester,course1,course2,course3,course4
1,1,COSC3103,COSC3106,COSC3106,COSC1111
1,2,COSC3046,COSC3046,COSC3109,INTE2625
...
```

| Column | Meaning |
|--------|---------|
| `study_year` | `1`, `2`, or `3` (not calendar year) |
| `semester` | `1` or `2` |
| `course1` … `course4` | Core course codes for that semester (blank if unused) |

## Double credit (24 CP)

The **same course code in two separate columns** on one row means double credit:

```csv
1,1,COSC3103,COSC3106,COSC3106,COSC1111
```

→ Course 2 and Course 3 both show **COSC3106** (two cells, 12 CP each).

## Student app behaviour

- Grid columns: **study periods** (Year 1 Sem 1 … Year 3 Sem 2)
- Grid rows: **Course 1 | Course 2 | Course 3 | Course 4**
- Every cell is a **dropdown**, pre-filled from the CSV.
- Dropdown pool = courses from the template + selected major/minor list.
- A course can only be selected up to the number of times it appears in the template (for double credit) or once if it comes from the major/minor list only.
