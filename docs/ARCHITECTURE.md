# Architecture Atlas

Generated 2026-08-02 15:24 UTC by SCHEMATIC from `/workspaces/demo`. 22 projects, 100 Java files parsed.

Levels: **L0** system context → **L1** containers → **L2** components (per service page) → **L3** classes (per service page). Interactive map: open [index.html](index.html) (Explorer). Machine-readable twin: [graph.json](graph.json). Agents: read [AGENT_GUIDE.md](AGENT_GUIDE.md) first.

## L0 · System context

```mermaid
flowchart LR
  client([User / Upstream])
  subgraph platform [Platform]
    n_account_service["account-service"]
    n_alerts_service["alerts-service"]
    n_audit_service["audit-service"]
    n_case_service["case-service"]
    n_customer_service["customer-service"]
    n_gateway_service["gateway-service"]
    n_ledger_service["ledger-service"]
    n_limits_service["limits-service"]
    n_notify_service["notify-service"]
    n_profile_service["profile-service"]
    n_report_service["report-service"]
    n_rules_service["rules-service"]
    n_screening_service["screening-service"]
    n_txn_service["txn-service"]
  end
  n_db_postgresql_account[("postgresql: account")]
  n_db_postgresql_alerts[("postgresql: alerts")]
  n_db_postgresql_audit[("postgresql: audit")]
  n_db_postgresql_case[("postgresql: case")]
  n_db_postgresql_customer[("postgresql: customer")]
  n_db_postgresql_gateway[("postgresql: gateway")]
  n_db_postgresql_ledger[("postgresql: ledger")]
  n_db_postgresql_limits[("postgresql: limits")]
  n_db_postgresql_notify[("postgresql: notify")]
  n_db_postgresql_profile[("postgresql: profile")]
  n_db_postgresql_report[("postgresql: report")]
  n_db_postgresql_risk[("postgresql: risk")]
  n_db_postgresql_txn[("postgresql: txn")]
  client --> n_account_service
  n_account_service --> n_db_postgresql_account
  n_alerts_service -.-> n_case_service
  n_alerts_service -.-> n_notify_service
  n_alerts_service --> n_db_postgresql_alerts
  n_audit_service --> n_db_postgresql_audit
  n_case_service --> n_alerts_service
  n_case_service -.-> n_audit_service
  n_case_service -.-> n_notify_service
  n_case_service -.-> n_report_service
  n_case_service --> n_db_postgresql_case
  n_customer_service --> n_account_service
  n_customer_service --> n_db_postgresql_customer
  n_gateway_service --> n_account_service
  n_gateway_service --> n_customer_service
  n_gateway_service --> n_db_postgresql_gateway
  n_ledger_service --> n_db_postgresql_ledger
  n_limits_service --> n_db_postgresql_limits
  n_notify_service --> n_profile_service
  n_notify_service --> n_db_postgresql_notify
  n_profile_service --> n_db_postgresql_profile
  n_report_service --> n_ledger_service
  n_report_service --> n_db_postgresql_report
  n_rules_service --> n_db_postgresql_risk
  n_screening_service --> n_rules_service
  n_screening_service -.-> n_alerts_service
  n_screening_service -.-> n_audit_service
  n_screening_service --> n_db_postgresql_risk
  n_txn_service --> n_account_service
  n_txn_service -.-> n_ledger_service
  n_txn_service -.-> n_limits_service
  n_txn_service -.-> n_screening_service
  n_txn_service --> n_db_postgresql_txn
```

## L1 · Runtime links

REST and event traffic only. Build-time library use is below.

```mermaid
flowchart LR
  subgraph services [Services]
    n_account_service["account-service<br/>:8102"]
    n_alerts_service["alerts-service<br/>:8105"]
    n_audit_service["audit-service<br/>:8110"]
    n_case_service["case-service<br/>:8106"]
    n_customer_service["customer-service<br/>:8101"]
    n_gateway_service["gateway-service<br/>:8100"]
    n_ledger_service["ledger-service<br/>:8111"]
    n_limits_service["limits-service<br/>:8112"]
    n_notify_service["notify-service<br/>:8109"]
    n_profile_service["profile-service<br/>:8113"]
    n_report_service["report-service<br/>:8108"]
    n_rules_service["rules-service<br/>:8107"]
    n_screening_service["screening-service<br/>:8104"]
    n_txn_service["txn-service<br/>:8103"]
  end
  n_alerts_service -.->|"alert.raised"| n_case_service
  n_alerts_service -.->|"alert.raised"| n_notify_service
  n_case_service -->|"REST (AlertsClient)"| n_alerts_service
  n_case_service -.->|"case.closed"| n_audit_service
  n_case_service -.->|"case.closed"| n_notify_service
  n_case_service -.->|"case.closed"| n_report_service
  n_customer_service -->|"REST (AccountClient)"| n_account_service
  n_gateway_service -->|"REST (AccountClient)"| n_account_service
  n_gateway_service -->|"REST (CustomerClient)"| n_customer_service
  n_notify_service -->|"REST (ProfileClient)"| n_profile_service
  n_report_service -->|"REST (LedgerClient)"| n_ledger_service
  n_screening_service -->|"REST (RulesClient)"| n_rules_service
  n_screening_service -.->|"screening.hit"| n_alerts_service
  n_screening_service -.->|"screening.hit"| n_audit_service
  n_txn_service -->|"REST (AccountClient)"| n_account_service
  n_txn_service -.->|"txn.posted"| n_ledger_service
  n_txn_service -.->|"txn.posted"| n_limits_service
  n_txn_service -.->|"txn.posted"| n_screening_service
```

## L1 · Build dependencies

```mermaid
flowchart LR
  n_audit_service["audit-service"]
  n_ledger_service["ledger-service"]
  n_report_kit[/"report-kit"/]
  n_report_service["report-service"]
  n_audit_service --> n_report_kit
  n_ledger_service --> n_report_kit
  n_report_service --> n_report_kit
```

Ubiquitous libraries (edges hidden for readability):

- **common-core** · used by 14 projects
- **common-logging** · used by 14 projects
- **common-security** · used by 10 projects
- **common-web** · used by 6 projects
- **risk-models** · used by 4 projects
- **schema-registry** · used by 6 projects

## Projects

| Project | Kind | Port | Endpoints | Consumes | Produces | Detail |
|---|---|---|---|---|---|---|
| account-service | service | 8102 | 2 | 0 | 0 | [account-service.md](services/account-service.md) |
| alerts-service | service | 8105 | 2 | 1 | 1 | [alerts-service.md](services/alerts-service.md) |
| audit-kit | lib | — | 0 | 0 | 0 | [audit-kit.md](services/audit-kit.md) |
| audit-service | service | 8110 | 2 | 2 | 0 | [audit-service.md](services/audit-service.md) |
| case-service | service | 8106 | 2 | 1 | 1 | [case-service.md](services/case-service.md) |
| common-core | lib | — | 0 | 0 | 0 | [common-core.md](services/common-core.md) |
| common-logging | lib | — | 0 | 0 | 0 | [common-logging.md](services/common-logging.md) |
| common-security | lib | — | 0 | 0 | 0 | [common-security.md](services/common-security.md) |
| common-web | lib | — | 0 | 0 | 0 | [common-web.md](services/common-web.md) |
| customer-service | service | 8101 | 2 | 0 | 0 | [customer-service.md](services/customer-service.md) |
| gateway-service | service | 8100 | 2 | 0 | 0 | [gateway-service.md](services/gateway-service.md) |
| ledger-service | service | 8111 | 2 | 1 | 0 | [ledger-service.md](services/ledger-service.md) |
| limits-service | service | 8112 | 2 | 1 | 0 | [limits-service.md](services/limits-service.md) |
| notify-service | service | 8109 | 2 | 2 | 0 | [notify-service.md](services/notify-service.md) |
| profile-service | service | 8113 | 2 | 0 | 0 | [profile-service.md](services/profile-service.md) |
| report-kit | lib | — | 0 | 0 | 0 | [report-kit.md](services/report-kit.md) |
| report-service | service | 8108 | 2 | 1 | 0 | [report-service.md](services/report-service.md) |
| risk-models | lib | — | 0 | 0 | 0 | [risk-models.md](services/risk-models.md) |
| rules-service | service | 8107 | 2 | 0 | 0 | [rules-service.md](services/rules-service.md) |
| schema-registry | lib | — | 0 | 0 | 0 | [schema-registry.md](services/schema-registry.md) |
| screening-service | service | 8104 | 2 | 1 | 1 | [screening-service.md](services/screening-service.md) |
| txn-service | service | 8103 | 2 | 0 | 1 | [txn-service.md](services/txn-service.md) |

## External systems

| System | Kind |
|---|---|
| postgresql: account | db |
| postgresql: alerts | db |
| postgresql: audit | db |
| postgresql: case | db |
| postgresql: customer | db |
| postgresql: gateway | db |
| postgresql: ledger | db |
| postgresql: limits | db |
| postgresql: notify | db |
| postgresql: profile | db |
| postgresql: report | db |
| postgresql: risk | db |
| postgresql: txn | db |
