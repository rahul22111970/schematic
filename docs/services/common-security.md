# common-security

| | |
|---|---|
| Kind | lib (maven) |
| Path | `common-security` |

## Neighborhood

```mermaid
flowchart LR
  n_common_security["common-security"]:::focus
  n_account_service["account-service"]
  n_alerts_service["alerts-service"]
  n_case_service["case-service"]
  n_customer_service["customer-service"]
  n_gateway_service["gateway-service"]
  n_notify_service["notify-service"]
  n_profile_service["profile-service"]
  n_report_service["report-service"]
  n_rules_service["rules-service"]
  n_txn_service["txn-service"]
  n_account_service -->|"uses"| n_common_security
  n_alerts_service -->|"uses"| n_common_security
  n_case_service -->|"uses"| n_common_security
  n_customer_service -->|"uses"| n_common_security
  n_gateway_service -->|"uses"| n_common_security
  n_notify_service -->|"uses"| n_common_security
  n_profile_service -->|"uses"| n_common_security
  n_report_service -->|"uses"| n_common_security
  n_rules_service -->|"uses"| n_common_security
  n_txn_service -->|"uses"| n_common_security
  classDef focus stroke-width:3px,font-weight:bold
```

## L3 · Classes

### `com.acme.commonsecurity`

```mermaid
classDiagram
  class Util {
    +tag(String) String
  }
```

## File map

- `common-security/src/main/java/com/acme/commonsecurity/Util.java:3` — class **Util** (model)
