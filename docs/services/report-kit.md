# report-kit

| | |
|---|---|
| Kind | lib (maven) |
| Path | `report-kit` |

## Neighborhood

```mermaid
flowchart LR
  n_report_kit["report-kit"]:::focus
  n_audit_service["audit-service"]
  n_ledger_service["ledger-service"]
  n_report_service["report-service"]
  n_audit_service -->|"uses"| n_report_kit
  n_ledger_service -->|"uses"| n_report_kit
  n_report_service -->|"uses"| n_report_kit
  classDef focus stroke-width:3px,font-weight:bold
```

## L3 · Classes

### `com.acme.reportkit`

```mermaid
classDiagram
  class Util {
    +tag(String) String
  }
```

## File map

- `report-kit/src/main/java/com/acme/reportkit/Util.java:3` — class **Util** (model)
