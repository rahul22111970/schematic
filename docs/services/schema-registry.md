# schema-registry

| | |
|---|---|
| Kind | lib (maven) |
| Path | `schema-registry` |

## Neighborhood

```mermaid
flowchart LR
  n_schema_registry["schema-registry"]:::focus
  n_account_service["account-service"]
  n_customer_service["customer-service"]
  n_notify_service["notify-service"]
  n_profile_service["profile-service"]
  n_report_service["report-service"]
  n_txn_service["txn-service"]
  n_account_service -->|"uses"| n_schema_registry
  n_customer_service -->|"uses"| n_schema_registry
  n_notify_service -->|"uses"| n_schema_registry
  n_profile_service -->|"uses"| n_schema_registry
  n_report_service -->|"uses"| n_schema_registry
  n_txn_service -->|"uses"| n_schema_registry
  classDef focus stroke-width:3px,font-weight:bold
```

## L3 · Classes

### `com.acme.schemaregistry`

```mermaid
classDiagram
  class Util {
    +tag(String) String
  }
```

## File map

- `schema-registry/src/main/java/com/acme/schemaregistry/Util.java:3` — class **Util** (model)
