# Likely lecturer questions and answers (rehearse aloud)

**Design**
1. *Why not average the yields of each planting?* A 0.3 ha plot would count as much as a 4 ha plot. Weighted yield = total tonnes / total actual hectares. Test T8.9-12: four harvests average 2.0074 but the correct figure is 1.7010 t/ha.
2. *Why is "not harvested" different from zero?* Zero is a recorded failed crop (yield 0, counted). Not harvested has no record, no yield and is excluded from yield, shown blank in exports. Mixing them would hide pending work or invent a crop failure.
3. *Why validate in the database and the app?* The database is the last line of defence: any future client or script hits the same rules. The app only translates failures into plain sentences.
4. *Why a stored procedure for harvests?* One atomic step that checks the rules, inserts the record and reports notices; the app cannot half-save a harvest.
5. *Why never delete?* History and reports must stay correct. All foreign keys restrict deletes; records are deactivated. The app login has no DELETE right (Stage 8.4; T-CROP-09 shows the refusal).
6. *What happens to production from an inactive farm?* It stays in reports and totals (Option A) because the harvest happened.
7. *Why PostgreSQL, psycopg2 and no ORM?* The rules live in SQL (views, triggers, procedure); direct parameterised SQL keeps them visible and testable.

**Security and errors**
8. *SQL injection?* Every user value is a `%s` parameter; report filter SQL comes from a fixed whitelist. T8.9-07/T8.10-05 try injection text; the tables are untouched.
9. *What if the password leaks?* It is only in `.env` (not committed, hidden from repr); T8.10-14 proves it is absent from all logs.
10. *Do users see raw database errors?* No. SQLSTATE codes map to short sentences (T8.10-01, 21 kinds of failure); the detail goes to a rotating log.
11. *CSV formula injection?* Text starting with = + - @ tab or CR gets a leading apostrophe (T8.9-16).

**Testing**
12. *How do you know the reports are right?* Each report is compared with an independent query on the base tables, and grouped totals must add up to the database totals (T8.9-01, 12, 13, 24).
13. *Did testing change your code?* Yes: every foreign-key error said "cannot be removed"; a tab-only name was saved; an unmapped CHECK leaked raw text; layouts clipped at high display scaling. Each was fixed and re-run.
14. *Did you test on real data without damaging it?* A rollback harness uses savepoints and discards the whole transaction; no test row is kept.
15. *What did you not test?* Several users at once, the admin-only restricted-delete check (skipped, wrong admin password), and some screens only by hand.

**Limits and future**
16. *No login screen?* Correct: single-user desktop prototype using one database login. Next: user accounts, roles, audit trail.
17. *Backups?* Not built in; recommend scheduled `pg_dump`. The repository holds `01_schema.sql` and rebuilds the schema (tested 2026-12-06).
18. *Scale?* Views and indexes are fine for thousands of rows; larger use needs paging in the preview (preview already caps at 1,000 rows, the export has all rows).
19. *What would you do differently?* Write the verification scripts earlier and keep the schema scripts in the repository from day one.
20. *Which part are you proudest of?* Pick one with evidence: the weighted-yield test or the rollback harness.
