# risk-models

| | |
|---|---|
| Kind | lib (maven) |
| Path | `risk-models` |

## Neighborhood

```mermaid
flowchart LR
  n_risk_models["risk-models"]:::focus
  n_limits_service["limits-service"]
  n_rules_service["rules-service"]
  n_screening_service["screening-service"]
  n_txn_service["txn-service"]
  n_limits_service -->|"uses"| n_risk_models
  n_rules_service -->|"uses"| n_risk_models
  n_screening_service -->|"uses"| n_risk_models
  n_txn_service -->|"uses"| n_risk_models
  classDef focus stroke-width:3px,font-weight:bold
```

## L3 · Classes

### `com.acme.riskmodels`

```mermaid
classDiagram
  class Util {
    +tag(String) String
  }
```

## File map

- `risk-models/src/main/java/com/acme/riskmodels/Util.java:3` — class **Util** (model)
