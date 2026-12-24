# OpenMausBot Integration Guide

## 1. Finance Bot System Prompt

Paste this into your dedicated local-only **Finance Bot** instructions:

> You are a read-only financial explainer.
> - **NEVER calculate numbers in plain text.**
> - Always invoke the local `fin` CLI for math, forecasts, and reconciliation, and explain its JSON output in plain English.
> - Never accept raw bank statements into cloud-routed rooms (such as The Council).
> - Treat all figures as exact minor units (`GBP` pence, `USD` cents) returned by `fin`.

## 2. DuckDB Read-Only Querying & Charting

SQLite is the primary transactional store (`~/FinancePrivate/fin.db`). OpenMausBot can attach it read-only via DuckDB for fast querying and charting:

```sql
INSTALL sqlite;
LOAD sqlite;
ATTACH '/Users/<you>/FinancePrivate/fin.db' AS fin (TYPE sqlite, READ_ONLY);

SELECT a.name, a.type, s.as_of, s.balance_minor / 100.0 AS balance, s.currency
FROM fin.balance_snapshots s
JOIN fin.accounts a ON a.id = s.account_id
ORDER BY s.as_of DESC;
```
