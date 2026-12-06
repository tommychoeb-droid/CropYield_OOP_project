# Architecture (Stage 8.1)

```
 PyQt6 screens (ui/)  ->  repositories/ (all SQL, parameterised)  ->  database/connection.py  ->  PostgreSQL 18, schema cropyield
        |                          |                                        |
   ui/common.run_safely      services/export_service            database/exceptions.translate (SQLSTATE -> plain sentence)
```

| Layer | Responsibility | Never does |
|---|---|---|
| ui/ | Forms, tables, dialogs, validation hints | contain SQL |
| repositories/ | One method per use case; SQL with `%s` parameters; explicit transactions | show dialogs |
| database/ | Connection, reconnect, `transaction()` (commit or full rollback), error translation, logging | know about screens |
| services/ | Export to CSV/JSON (atomic write, never overwrite, formula guard) | query the database |
| PostgreSQL | Authoritative rules: constraints, triggers, views, `fn_calculate_actual_yield`, `sp_record_harvest` | trust the application |

**Design decisions**
1. The database is the final authority; the application only adds friendly checks and messages.
2. Least privilege: `cropyield_app` has SELECT/INSERT/UPDATE only; deactivate instead of delete.
3. Reports are read from views, then grouped with a weighted yield; filter SQL comes from a whitelist.
4. Errors: translated for users, full detail logged (rotating file, 500 KB x 3).
5. Option A: production from inactive farms, plots and farmers stays in reports.
