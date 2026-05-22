# Encoding SCT rules in the admin UI

## Program structure (BP162P23)

- Mark **core** courses under Admin → Program structure.
- Combination paths:
  - **Major** — student selects one major; all major courses are scheduled.
  - **Minor pair** — student selects two minors; all courses from both minors are scheduled.

## Prerequisites

Use Admin → Prerequisites:

- **AND** — all listed courses must be completed in an earlier semester.
- **OR** — at least one listed course must be completed earlier (e.g. Python OR Java studio).
- **COURSE** — single prerequisite.

Example: Security Testing → AND(Introduction to Cyber Security, Python Programming Studio).

## Offerings

Each course should have rows for every `(year, semester)` it runs. If no offerings exist, the solver allows any semester (useful while setting up data).

## Credit transfer

Students tick completed courses in the wizard. Those courses are excluded from scheduling but satisfy prerequisite checks.

## PDF template

Export matches AcroForm field names when the template is present. Run Admin → Import/Export to see detected field count. Map custom names in the `pdf_field_mappings` table if needed (future admin UI).
