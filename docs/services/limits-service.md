# limits-service

| | |
|---|---|
| Kind | service (maven) |
| Path | `limits-service` |
| App name | `limits-service` |
| Port | 8112 |
| Uses | common-core, common-logging, risk-models |

## API

| Method | Path | Handler | Flow | Source |
|---|---|---|---|---|
| POST | `/api/limits` | LimitsController.create | LimitsService.create → LimitsRepository.save | [LimitsController.java:22](../../limits-service/src/main/java/com/acme/limits/api/LimitsController.java#L22) |
| GET | `/api/limits/{id}` | LimitsController.get | LimitsService.find → LimitsRepository.load | [LimitsController.java:27](../../limits-service/src/main/java/com/acme/limits/api/LimitsController.java#L27) |

## Events

- consumes `txn.posted` → TxnPostedListener.on (TxnPostedListener.java)

## Entities

| Class | Table |
|---|---|
| Limits | `limitss` |

## Neighborhood

```mermaid
flowchart LR
  n_limits_service["limits-service"]:::focus
  n_common_core[/"common-core"/]
  n_common_logging[/"common-logging"/]
  n_risk_models[/"risk-models"/]
  n_db_postgresql_limits(["postgresql: limits"])
  n_txn_service["txn-service"]
  n_limits_service -->|"uses"| n_common_core
  n_limits_service -->|"uses"| n_common_logging
  n_limits_service -->|"uses"| n_risk_models
  n_limits_service -->|"reads/writes"| n_db_postgresql_limits
  n_txn_service -.->|"txn.posted"| n_limits_service
  classDef focus stroke-width:3px,font-weight:bold
```

## L2 · Components

```mermaid
flowchart TB
  subgraph n_limits_serviceWeb [Web]
    n_LimitsController["LimitsController"]
  end
  subgraph n_limits_serviceApplication [Application]
    n_TxnPostedListener["TxnPostedListener"]
    n_LimitsService["LimitsService"]
  end
  subgraph n_limits_servicePersistence [Persistence]
    n_Limits["Limits"]
    n_LimitsRepository["LimitsRepository"]
  end
  n_TxnPostedListener --> n_LimitsService
  n_LimitsController --> n_LimitsService
  n_LimitsService --> n_LimitsRepository
```

## Flow · LimitsController

```mermaid
sequenceDiagram
  autonumber
  actor Client
  participant LimitsController
  participant LimitsService
  participant LimitsRepository
  Client->>LimitsController: POST /api/limits
  LimitsController->>LimitsService: create()
  LimitsService->>LimitsRepository: save()
  LimitsController-->>Client: response
  Client->>LimitsController: GET /api/limits/{id}
  LimitsController->>LimitsService: find()
  LimitsService->>LimitsRepository: load()
  LimitsController-->>Client: response
```

## L3 · Classes

### `com.acme.limits.api`

```mermaid
classDiagram
  class LimitsController {
    -LimitsService limitsService
    +create(String) String
    +get(String) String
  }
```

### `com.acme.limits.domain`

```mermaid
classDiagram
  class Limits {
    <<entity>>
    -String id
    -String status
    -String createdBy
    -String updatedAt
  }
```

### `com.acme.limits.listener`

```mermaid
classDiagram
  class TxnPostedListener {
    -LimitsService limitsService
    +on(String) void
  }
```

### `com.acme.limits.repo`

```mermaid
classDiagram
  class LimitsRepository {
    +save(String) String
    +load(String) String
  }
```

### `com.acme.limits.service`

```mermaid
classDiagram
  class LimitsService {
    -LimitsRepository limitsRepository
    +create(String) String
    +find(String) String
  }
```

### `com.acme.limits`

```mermaid
classDiagram
  class LimitsApplication {
    +main(String[]) void
  }
```

## File map

- `limits-service/src/main/java/com/acme/limits/LimitsApplication.java:7` — class **LimitsApplication** (model)
- `limits-service/src/main/java/com/acme/limits/api/LimitsController.java:13` — class **LimitsController** (controller)
- `limits-service/src/main/java/com/acme/limits/domain/Limits.java:9` — class **Limits** (entity)
- `limits-service/src/main/java/com/acme/limits/listener/TxnPostedListener.java:8` — class **TxnPostedListener** (component)
- `limits-service/src/main/java/com/acme/limits/repo/LimitsRepository.java:6` — class **LimitsRepository** (repository)
- `limits-service/src/main/java/com/acme/limits/service/LimitsService.java:7` — class **LimitsService** (service)
