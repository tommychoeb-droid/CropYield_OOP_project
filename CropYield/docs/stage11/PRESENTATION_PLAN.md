# Stage 11 - presentation plan (individual, ~10 minutes + Q&A)

**Check your marking rubric and map these sections to its criteria; the timings below are a default.**

| Min | Section | What to show | Evidence to point at |
|---|---|---|---|
| 0:00-1:00 | Problem and aim | One sentence: smallholder records are on paper, nobody can see yield; CropYield records farm-to-harvest and reports yield | README |
| 1:00-2:30 | Design | Layer diagram (ui -> repositories -> database -> PostgreSQL); the database enforces the rules, the app explains them | ARCHITECTURE.md |
| 2:30-3:30 | Three decisions you own | Weighted yield (not an average); NOT HARVESTED is not zero; deactivate, never delete (least privilege) | README rules; verify_8_4 |
| 3:30-8:00 | Live demo | Follow DEMO_SCRIPT.md | the app |
| 8:00-9:15 | Testing | 155 automated checks on the real database, 0 failed; defects the tests found and how they were fixed | QA_TEST_REGISTER.csv |
| 9:15-10:00 | Limits and next steps | No user login/roles, single-user tested, UI partly checked by hand | REPORT_OUTLINE.md section 7 |

**Slides (7 maximum):** 1 title + one-line aim; 2 architecture; 3 the three rules; 4 database objects (tables, views, procedure, triggers); 5 test results table; 6 one defect story (tab-only names or FK message); 7 limits and future work. Screenshots, not text walls.

**Rehearse** twice with a timer. Cut the demo, not the testing slide, if you run over.
