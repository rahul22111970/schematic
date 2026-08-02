# rules-service

| | |
|---|---|
| Kind | service (maven) |
| Path | `rules-service` |
| App name | `rules-service` |
| Port | 8107 |
| Uses | common-core, common-logging, common-security, common-web, risk-models |

## API

| Method | Path | Handler | Flow | Source |
|---|---|---|---|---|
| POST | `/api/rules` | RulesController.create | RulesService.create → RulesRepository.save | [RulesController.java:22](../../rules-service/src/main/java/com/acme/rules/api/RulesController.java#L22) |
| GET | `/api/rules/{id}` | RulesController.get | RulesService.find → RulesRepository.load | [RulesController.java:27](../../rules-service/src/main/java/com/acme/rules/api/RulesController.java#L27) |

## Entities

| Class | Table |
|---|---|
| Rules | `ruless` |

## Neighborhood

```mermaid
flowchart LR
  n_rules_service["rules-service"]:::focus
  n_common_core[/"common-core"/]
  n_common_logging[/"common-logging"/]
  n_common_security[/"common-security"/]
  n_common_web[/"common-web"/]
  n_risk_models[/"risk-models"/]
  n_db_postgresql_risk(["postgresql: risk"])
  n_screening_service["screening-service"]
  n_rules_service -->|"uses"| n_common_core
  n_rules_service -->|"uses"| n_common_logging
  n_rules_service -->|"uses"| n_common_security
  n_rules_service -->|"uses"| n_common_web
  n_rules_service -->|"uses"| n_risk_models
  n_rules_service -->|"reads/writes"| n_db_postgresql_risk
  n_screening_service -->|"REST (RulesClient)"| n_rules_service
  classDef focus stroke-width:3px,font-weight:bold
```

## L2 · Components

```mermaid
flowchart TB
  subgraph n_rules_serviceWeb [Web]
    n_RulesController["RulesController"]
  end
  subgraph n_rules_serviceApplication [Application]
    n_RulesService["RulesService"]
  end
  subgraph n_rules_servicePersistence [Persistence]
    n_Rules["Rules"]
    n_RulesRepository["RulesRepository"]
  end
  n_RulesController --> n_RulesService
  n_RulesService --> n_RulesRepository
```

## Flow · RulesController

```mermaid
sequenceDiagram
  autonumber
  actor Client
  participant RulesController
  participant RulesService
  participant RulesRepository
  Client->>RulesController: POST /api/rules
  RulesController->>RulesService: create()
  RulesService->>RulesRepository: save()
  RulesController-->>Client: response
  Client->>RulesController: GET /api/rules/{id}
  RulesController->>RulesService: find()
  RulesService->>RulesRepository: load()
  RulesController-->>Client: response
```

## L3 · Classes

### `com.acme.rules.api`

```mermaid
classDiagram
  class RulesController {
    -RulesService rulesService
    +create(String) String
    +get(String) String
  }
```

### `com.acme.rules.domain`

```mermaid
classDiagram
  class Rules {
    <<entity>>
    -String id
    -String status
    -String createdBy
    -String updatedAt
  }
```

### `com.acme.rules.repo`

```mermaid
classDiagram
  class RulesRepository {
    +save(String) String
    +load(String) String
  }
```

### `com.acme.rules.service`

```mermaid
classDiagram
  class RulesService {
    -RulesRepository rulesRepository
    +create(String) String
    +find(String) String
  }
```

### `com.acme.rules`

```mermaid
classDiagram
  class RulesApplication {
    +main(String[]) void
  }
```

## File map

- `rules-service/src/main/java/com/acme/rules/RulesApplication.java:7` — class **RulesApplication** (model)
- `rules-service/src/main/java/com/acme/rules/api/RulesController.java:13` — class **RulesController** (controller)
- `rules-service/src/main/java/com/acme/rules/domain/Rules.java:9` — class **Rules** (entity)
- `rules-service/src/main/java/com/acme/rules/repo/RulesRepository.java:6` — class **RulesRepository** (repository)
- `rules-service/src/main/java/com/acme/rules/service/RulesService.java:7` — class **RulesService** (service)
