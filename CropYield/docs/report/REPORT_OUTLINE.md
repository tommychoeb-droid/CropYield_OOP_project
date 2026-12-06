# Academic report outline (fill each section from the evidence named)

1. **Introduction**: problem (paper records, no yield visibility for smallholders), aim, objectives, scope. *Source: project brief.*
2. **Requirements**: functional (modules 1-9), non-functional (data integrity, security, usability, auditability), business rules in `README.md`.
3. **Design**: architecture (`docs/ARCHITECTURE.md`), ERD and tables, views, function, stored procedure, trigger rules, security model (least privilege).
4. **Implementation**: stack (Python, PyQt6, PostgreSQL 18, psycopg2, uv); key decisions: weighted yield, NOT HARVESTED vs ZERO, Option A,
   deactivate not delete, parameterised SQL, error translation, atomic exports.
5. **Testing**: method (rollback harness, independent queries, real-database runs), results table (below), defects found and fixed, limitations.
6. **Results**: dashboard figures on the demonstration data: 14 farmers, 13 farms, 17 plots, 36 cycles, 56 plantings, 32 harvests, 81.81 t over 22.61 ha = **3.62 t/ha**;
   screenshots of each screen; sample CSV/JSON export.
7. **Evaluation and limitations**: not tested with several simultaneous users; UI checks partly manual; admin-only restricted-delete check skipped;
   reactivating a farm under an inactive farmer allowed by design; demo data labelled.
8. **Conclusion and future work**: authentication/roles, backups, installers, charts export, mobile data capture.
9. **References and appendices**: SQL scripts, `QA_TEST_REGISTER.csv`, evidence logs, user guide.

## Testing results (real database)
| Script | Passed | Failed | Skipped |
|---|---|---|---|
| verify_8_5 (registry) | 38 | 0 | 1 (admin login) |
| verify_8_6 (cycles, plantings) | 27 | 0 | 1 (UI) |
| verify_8_7 (harvests) | 20 | 0 | 1 (UI) |
| verify_8_8 (dashboard) | 13 | 0 | 1 (UI) |
| verify_8_9 (reports, exports) | 29 | 0 | 0 |
| verify_8_10 (errors, logging, transactions) | 16 | 0 | 0 |
| verify_crops (crops, varieties) | 12 | 0 | 0 |
| **Total** | **155** | **0** | **4** |

**Defects found by testing and fixed:** every foreign-key error read "cannot be removed"; an unmapped CHECK constraint leaked raw database text; a trigger's own
foreign-key sentence was replaced by a generic one; tab/newline-only names were saved; Reports screen layout clipped at high display scaling; new crop not selected after adding.
