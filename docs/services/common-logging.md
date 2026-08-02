# common-logging

| | |
|---|---|
| Kind | lib (maven) |
| Path | `common-logging` |

## Neighborhood

```mermaid
flowchart LR
  n_common_logging["common-logging"]:::focus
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
  n_account_service -->|"uses"| n_common_logging
  n_alerts_service -->|"uses"| n_common_logging
  n_audit_service -->|"uses"| n_common_logging
  n_case_service -->|"uses"| n_common_logging
  n_customer_service -->|"uses"| n_common_logging
  n_gateway_service -->|"uses"| n_common_logging
  n_ledger_service -->|"uses"| n_common_logging
  n_limits_service -->|"uses"| n_common_logging
  n_notify_service -->|"uses"| n_common_logging
  n_profile_service -->|"uses"| n_common_logging
  n_report_service -->|"uses"| n_common_logging
  n_rules_service -->|"uses"| n_common_logging
  n_screening_service -->|"uses"| n_common_logging
  n_txn_service -->|"uses"| n_common_logging
  classDef focus stroke-width:3px,font-weight:bold
```

## L3 · Classes

### `com.acme.commonlogging`

```mermaid
classDiagram
  class Util {
    +tag(String) String
  }
```

## File map

- `common-logging/src/main/java/com/acme/commonlogging/Util.java:3` — class **Util** (model)
