# common-web

| | |
|---|---|
| Kind | lib (maven) |
| Path | `common-web` |

## Neighborhood

```mermaid
flowchart LR
  n_common_web["common-web"]:::focus
  n_alerts_service["alerts-service"]
  n_customer_service["customer-service"]
  n_gateway_service["gateway-service"]
  n_notify_service["notify-service"]
  n_profile_service["profile-service"]
  n_rules_service["rules-service"]
  n_alerts_service -->|"uses"| n_common_web
  n_customer_service -->|"uses"| n_common_web
  n_gateway_service -->|"uses"| n_common_web
  n_notify_service -->|"uses"| n_common_web
  n_profile_service -->|"uses"| n_common_web
  n_rules_service -->|"uses"| n_common_web
  classDef focus stroke-width:3px,font-weight:bold
```

## L3 · Classes

### `com.acme.commonweb`

```mermaid
classDiagram
  class Util {
    +tag(String) String
  }
```

## File map

- `common-web/src/main/java/com/acme/commonweb/Util.java:3` — class **Util** (model)
