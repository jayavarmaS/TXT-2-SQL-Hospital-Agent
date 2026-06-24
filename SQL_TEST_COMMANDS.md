# SQL Test Commands and Validation Guide

This file provides example user inputs, the SQL queries that the hospital agent should generate, and the PostgreSQL commands to verify the outputs.

## PostgreSQL Connection

Use the local Postgres instance configured for this project:

```bash
psql -h localhost -p 5433 -U hospital_user -d hospital_db
```

If you prefer a single command:

```bash
PGPASSWORD=hospital_pass psql -h localhost -p 5433 -U hospital_user -d hospital_db
```

## Check Reference Tables

Use these commands to verify the metadata and RBAC tables before testing queries:

```sql
-- List hospitals and regions
SELECT hospital_id, hospital_name, city, state, zone FROM hospitals LIMIT 20;

-- List available user roles and access scope
SELECT user_id, username, role, zone, state, hospital FROM users ORDER BY username;

-- Confirm available KPI columns in the metrics table
SELECT column_name
FROM information_schema.columns
WHERE table_name = 'hospital_metrics'
ORDER BY ordinal_position;
```

## Typical SQL Pattern

The hospital agent generates SQL in this pattern:

```sql
SELECT
    SUM(hm.<kpi_column>) AS total_<kpi_column>
FROM hospital_metrics hm
JOIN hospitals h
    ON hm.hospital = h.hospital_name
WHERE <rbac_condition>;
```

- `<kpi_column>` is one of: `admissions`, `discharges`, `revenue`, `occupancy_rate`
- `<rbac_condition>` depends on the current user role and selected filters

## Sample Input and Validation Queries

### 1. User query: "Total revenue in South"

Expected SQL:

```sql
SELECT
    SUM(hm.revenue) AS total_revenue
FROM hospital_metrics hm
JOIN hospitals h
    ON hm.hospital = h.hospital_name
WHERE h.zone = 'South';
```

Validation command:

```sql
SELECT SUM(hm.revenue) AS total_revenue
FROM hospital_metrics hm
JOIN hospitals h
    ON hm.hospital = h.hospital_name
WHERE h.zone = 'South';
```

### 2. User query: "How many admissions does Apollo Chennai have?"

Expected SQL:

```sql
SELECT
    SUM(hm.admissions) AS total_admissions
FROM hospital_metrics hm
JOIN hospitals h
    ON hm.hospital = h.hospital_name
WHERE h.hospital_name = 'Apollo Chennai';
```

Validation command:

```sql
SELECT SUM(hm.admissions) AS total_admissions
FROM hospital_metrics hm
JOIN hospitals h
    ON hm.hospital = h.hospital_name
WHERE h.hospital_name = 'Apollo Chennai';
```

### 3. User query: "Show discharges for North zone"

Expected SQL:

```sql
SELECT
    SUM(hm.discharges) AS total_discharges
FROM hospital_metrics hm
JOIN hospitals h
    ON hm.hospital = h.hospital_name
WHERE h.zone = 'North';
```

Validation command:

```sql
SELECT SUM(hm.discharges) AS total_discharges
FROM hospital_metrics hm
JOIN hospitals h
    ON hm.hospital = h.hospital_name
WHERE h.zone = 'North';
```

### 4. User query: "What is the occupancy rate for my hospital?"

This query is RBAC-sensitive and depends on the current user.

Example validation for user `jai` (Hospital_Manager at Apollo Chennai):

```sql
SELECT
    SUM(hm.occupancy_rate) AS total_occupancy_rate
FROM hospital_metrics hm
JOIN hospitals h
    ON hm.hospital = h.hospital_name
WHERE h.hospital_name = 'Apollo Chennai';
```

If the current user is a Regional Manager, the query should instead be limited to their zone.

### 5. User query: "Revenue for hospital Apollo Mumbai"

Expected SQL:

```sql
SELECT
    SUM(hm.revenue) AS total_revenue
FROM hospital_metrics hm
JOIN hospitals h
    ON hm.hospital = h.hospital_name
WHERE h.hospital_name = 'Apollo Mumbai';
```

Validation command:

```sql
SELECT SUM(hm.revenue) AS total_revenue
FROM hospital_metrics hm
JOIN hospitals h
    ON hm.hospital = h.hospital_name
WHERE h.hospital_name = 'Apollo Mumbai';
```

## Testing Commands for the Agent

Run the interactive agent and submit a test query:

```bash
python app/agents/hospital_agent.py
```

Then enter a valid username from the `users` table, for example:

```text
Enter Username: jai
```

Then enter a query such as:

```text
Total revenue in South
```

Compare the agent's final response with the manual SQL results from Postgres.

## Additional Useful SQL Commands

### Verify row counts in metrics and hospitals

```sql
SELECT COUNT(*) FROM hospital_metrics;
SELECT COUNT(*) FROM hospitals;
```

### Verify joined results for a specific hospital

```sql
SELECT hm.hospital, h.zone, SUM(hm.revenue) AS total_revenue,
       SUM(hm.admissions) AS total_admissions,
       SUM(hm.discharges) AS total_discharges,
       AVG(hm.occupancy_rate) AS avg_occupancy_rate
FROM hospital_metrics hm
JOIN hospitals h
    ON hm.hospital = h.hospital_name
WHERE h.hospital_name = 'Apollo Chennai'
GROUP BY hm.hospital, h.zone;
```

### Verify role restrictions for a user

```sql
SELECT username, role, zone, hospital FROM users WHERE username = 'jai';
```

Use the returned `role`, `zone`, and `hospital` values to confirm that the generated SQL matches expected RBAC behavior.

## Notes

- The agent generates only aggregated sum queries for the resolved KPI.
- If the query is ambiguous, the agent may prompt for additional clarification.
- This guide is intended for manual verification of agent outputs during testing.
