# alerts-service

| | |
|---|---|
| Kind | service (maven) |
| Path | `alerts-service` |
| App name | `alerts-service` |
| Port | 8105 |
| Uses | common-core, common-logging, common-security, common-web |

## API

| Method | Path | Handler | Flow | Source |
|---|---|---|---|---|
| POST | `/api/alerts` | AlertsController.create | AlertsService.create → AlertsRepository.save → AlertsEvents.emit → publish «alert.raised» | [AlertsController.java:22](../../alerts-service/src/main/java/com/acme/alerts/api/AlertsController.java#L22) |
| GET | `/api/alerts/{id}` | AlertsController.get | AlertsService.find → AlertsRepository.load | [AlertsController.java:27](../../alerts-service/src/main/java/com/acme/alerts/api/AlertsController.java#L27) |

## Events

- consumes `screening.hit` → ScreeningHitListener.on (ScreeningHitListener.java)
- produces `alert.raised` (AlertsEvents.java)

## Entities

| Class | Table |
|---|---|
| Alerts | `alertss` |

## Neighborhood

```mermaid
flowchart LR
  n_alerts_service["alerts-service"]:::focus
  n_common_core[/"common-core"/]
  n_common_logging[/"common-logging"/]
  n_common_security[/"common-security"/]
  n_common_web[/"common-web"/]
  n_case_service["case-service"]
  n_notify_service["notify-service"]
  n_db_postgresql_alerts(["postgresql: alerts"])
  n_screening_service["screening-service"]
  n_alerts_service -->|"uses"| n_common_core
  n_alerts_service -->|"uses"| n_common_logging
  n_alerts_service -->|"uses"| n_common_security
  n_alerts_service -->|"uses"| n_common_web
  n_alerts_service -.->|"alert.raised"| n_case_service
  n_alerts_service -.->|"alert.raised"| n_notify_service
  n_alerts_service -->|"reads/writes"| n_db_postgresql_alerts
  n_case_service -->|"REST (AlertsClient)"| n_alerts_service
  n_screening_service -.->|"screening.hit"| n_alerts_service
  classDef focus stroke-width:3px,font-weight:bold
```

## L2 · Components

```mermaid
flowchart TB
  subgraph n_alerts_serviceWeb [Web]
    n_AlertsController["AlertsController"]
  end
  subgraph n_alerts_serviceApplication [Application]
    n_ScreeningHitListener["ScreeningHitListener"]
    n_AlertsService["AlertsService"]
    n_AlertsEvents["AlertsEvents"]
  end
  subgraph n_alerts_servicePersistence [Persistence]
    n_Alerts["Alerts"]
    n_AlertsRepository["AlertsRepository"]
  end
  n_ScreeningHitListener --> n_AlertsService
  n_AlertsController --> n_AlertsService
  n_AlertsService --> n_AlertsEvents
  n_AlertsService --> n_AlertsRepository
```

## Flow · AlertsController

```mermaid
sequenceDiagram
  autonumber
  actor Client
  participant AlertsController
  participant AlertsService
  participant AlertsRepository
  participant AlertsEvents
  participant Kafka
  Client->>AlertsController: POST /api/alerts
  AlertsController->>AlertsService: create()
  AlertsService->>AlertsRepository: save()
  AlertsService->>AlertsEvents: emit()
  AlertsEvents-->>Kafka: publish «alert.raised»
  AlertsController-->>Client: response
  Client->>AlertsController: GET /api/alerts/{id}
  AlertsController->>AlertsService: find()
  AlertsService->>AlertsRepository: load()
  AlertsController-->>Client: response
```

## L3 · Classes

### `com.acme.alerts.api`

```mermaid
classDiagram
  class AlertsController {
    -AlertsService alertsService
    +create(String) String
    +get(String) String
  }
```

### `com.acme.alerts.domain`

```mermaid
classDiagram
  class Alerts {
    <<entity>>
    -String id
    -String status
    -String createdBy
    -String updatedAt
  }
```

### `com.acme.alerts.listener`

```mermaid
classDiagram
  class ScreeningHitListener {
    -AlertsService alertsService
    +on(String) void
  }
```

### `com.acme.alerts.messaging`

```mermaid
classDiagram
  class AlertsEvents {
    -KafkaTemplate~String, String~ kafkaTemplate
    +emit(String) void
  }
```

### `com.acme.alerts.repo`

```mermaid
classDiagram
  class AlertsRepository {
    +save(String) String
    +load(String) String
  }
```

### `com.acme.alerts.service`

```mermaid
classDiagram
  class AlertsService {
    -AlertsRepository alertsRepository
    -AlertsEvents alertsEvents
    +create(String) String
    +find(String) String
  }
```

_1 more package(s) omitted — see graph.json for all._

## File map

- `alerts-service/src/main/java/com/acme/alerts/AlertsApplication.java:7` — class **AlertsApplication** (model)
- `alerts-service/src/main/java/com/acme/alerts/api/AlertsController.java:13` — class **AlertsController** (controller)
- `alerts-service/src/main/java/com/acme/alerts/domain/Alerts.java:9` — class **Alerts** (entity)
- `alerts-service/src/main/java/com/acme/alerts/listener/ScreeningHitListener.java:8` — class **ScreeningHitListener** (component)
- `alerts-service/src/main/java/com/acme/alerts/messaging/AlertsEvents.java:7` — class **AlertsEvents** (component)
- `alerts-service/src/main/java/com/acme/alerts/repo/AlertsRepository.java:6` — class **AlertsRepository** (repository)
- `alerts-service/src/main/java/com/acme/alerts/service/AlertsService.java:8` — class **AlertsService** (service)
