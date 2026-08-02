# screening-service

| | |
|---|---|
| Kind | service (maven) |
| Path | `screening-service` |
| App name | `screening-service` |
| Port | 8104 |
| Uses | common-core, common-logging, risk-models |

## API

| Method | Path | Handler | Flow | Source |
|---|---|---|---|---|
| POST | `/api/screening` | ScreeningController.create | ScreeningService.create → ScreeningRepository.save → RulesClient.call → ScreeningEvents.emit → publish «screening.hit» | [ScreeningController.java:22](../../screening-service/src/main/java/com/acme/screening/api/ScreeningController.java#L22) |
| GET | `/api/screening/{id}` | ScreeningController.get | ScreeningService.find → ScreeningRepository.load | [ScreeningController.java:27](../../screening-service/src/main/java/com/acme/screening/api/ScreeningController.java#L27) |

## Events

- consumes `txn.posted` → TxnPostedListener.on (TxnPostedListener.java)
- produces `screening.hit` (ScreeningEvents.java)

## Outbound clients

- RulesClient → `rules-service`

## Entities

| Class | Table |
|---|---|
| Screening | `screenings` |

## Neighborhood

```mermaid
flowchart LR
  n_screening_service["screening-service"]:::focus
  n_common_core[/"common-core"/]
  n_common_logging[/"common-logging"/]
  n_risk_models[/"risk-models"/]
  n_rules_service["rules-service"]
  n_alerts_service["alerts-service"]
  n_audit_service["audit-service"]
  n_db_postgresql_risk(["postgresql: risk"])
  n_txn_service["txn-service"]
  n_screening_service -->|"uses"| n_common_core
  n_screening_service -->|"uses"| n_common_logging
  n_screening_service -->|"uses"| n_risk_models
  n_screening_service -->|"REST (RulesClient)"| n_rules_service
  n_screening_service -.->|"screening.hit"| n_alerts_service
  n_screening_service -.->|"screening.hit"| n_audit_service
  n_screening_service -->|"reads/writes"| n_db_postgresql_risk
  n_txn_service -.->|"txn.posted"| n_screening_service
  classDef focus stroke-width:3px,font-weight:bold
```

## L2 · Components

```mermaid
flowchart TB
  subgraph n_screening_serviceWeb [Web]
    n_ScreeningController["ScreeningController"]
  end
  subgraph n_screening_serviceApplication [Application]
    n_TxnPostedListener["TxnPostedListener"]
    n_ScreeningService["ScreeningService"]
    n_ScreeningEvents["ScreeningEvents"]
  end
  subgraph n_screening_servicePersistence [Persistence]
    n_Screening["Screening"]
    n_ScreeningRepository["ScreeningRepository"]
  end
  subgraph n_screening_serviceIntegration [Integration]
    n_RulesClient["RulesClient"]
  end
  n_TxnPostedListener --> n_ScreeningService
  n_ScreeningController --> n_ScreeningService
  n_ScreeningService --> n_RulesClient
  n_ScreeningService --> n_ScreeningEvents
  n_ScreeningService --> n_ScreeningRepository
```

## Flow · ScreeningController

```mermaid
sequenceDiagram
  autonumber
  actor Client
  participant ScreeningController
  participant ScreeningService
  participant ScreeningRepository
  participant RulesClient
  participant ScreeningEvents
  participant Kafka
  Client->>ScreeningController: POST /api/screening
  ScreeningController->>ScreeningService: create()
  ScreeningService->>ScreeningRepository: save()
  ScreeningService->>RulesClient: call()
  ScreeningService->>ScreeningEvents: emit()
  ScreeningEvents-->>Kafka: publish «screening.hit»
  ScreeningController-->>Client: response
  Client->>ScreeningController: GET /api/screening/{id}
  ScreeningController->>ScreeningService: find()
  ScreeningService->>ScreeningRepository: load()
  ScreeningController-->>Client: response
```

## L3 · Classes

### `com.acme.screening.api`

```mermaid
classDiagram
  class ScreeningController {
    -ScreeningService screeningService
    +create(String) String
    +get(String) String
  }
```

### `com.acme.screening.client`

```mermaid
classDiagram
  class RulesClient {
    <<interface>>
    +call(String) void
  }
```

### `com.acme.screening.domain`

```mermaid
classDiagram
  class Screening {
    <<entity>>
    -String id
    -String status
    -String createdBy
    -String updatedAt
  }
```

### `com.acme.screening.listener`

```mermaid
classDiagram
  class TxnPostedListener {
    -ScreeningService screeningService
    +on(String) void
  }
```

### `com.acme.screening.messaging`

```mermaid
classDiagram
  class ScreeningEvents {
    -KafkaTemplate~String, String~ kafkaTemplate
    +emit(String) void
  }
```

### `com.acme.screening.repo`

```mermaid
classDiagram
  class ScreeningRepository {
    +save(String) String
    +load(String) String
  }
```

_2 more package(s) omitted — see graph.json for all._

## File map

- `screening-service/src/main/java/com/acme/screening/ScreeningApplication.java:7` — class **ScreeningApplication** (model)
- `screening-service/src/main/java/com/acme/screening/api/ScreeningController.java:13` — class **ScreeningController** (controller)
- `screening-service/src/main/java/com/acme/screening/client/RulesClient.java:8` — interface **RulesClient** (client)
- `screening-service/src/main/java/com/acme/screening/domain/Screening.java:9` — class **Screening** (entity)
- `screening-service/src/main/java/com/acme/screening/listener/TxnPostedListener.java:8` — class **TxnPostedListener** (component)
- `screening-service/src/main/java/com/acme/screening/messaging/ScreeningEvents.java:7` — class **ScreeningEvents** (component)
- `screening-service/src/main/java/com/acme/screening/repo/ScreeningRepository.java:6` — class **ScreeningRepository** (repository)
- `screening-service/src/main/java/com/acme/screening/service/ScreeningService.java:9` — class **ScreeningService** (service)
