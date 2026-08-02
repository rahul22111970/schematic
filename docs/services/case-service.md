# case-service

| | |
|---|---|
| Kind | service (maven) |
| Path | `case-service` |
| App name | `case-service` |
| Port | 8106 |
| Uses | common-core, common-logging, common-security |

## API

| Method | Path | Handler | Flow | Source |
|---|---|---|---|---|
| POST | `/api/case` | CaseController.create | CaseService.create → CaseRepository.save → AlertsClient.call → CaseEvents.emit → publish «case.closed» | [CaseController.java:22](../../case-service/src/main/java/com/acme/case/api/CaseController.java#L22) |
| GET | `/api/case/{id}` | CaseController.get | CaseService.find → CaseRepository.load | [CaseController.java:27](../../case-service/src/main/java/com/acme/case/api/CaseController.java#L27) |

## Events

- consumes `alert.raised` → AlertRaisedListener.on (AlertRaisedListener.java)
- produces `case.closed` (CaseEvents.java)

## Outbound clients

- AlertsClient → `alerts-service`

## Entities

| Class | Table |
|---|---|
| Case | `cases` |

## Neighborhood

```mermaid
flowchart LR
  n_case_service["case-service"]:::focus
  n_alerts_service["alerts-service"]
  n_common_core[/"common-core"/]
  n_common_logging[/"common-logging"/]
  n_common_security[/"common-security"/]
  n_audit_service["audit-service"]
  n_notify_service["notify-service"]
  n_report_service["report-service"]
  n_db_postgresql_case(["postgresql: case"])
  n_alerts_service -.->|"alert.raised"| n_case_service
  n_case_service -->|"uses"| n_common_core
  n_case_service -->|"uses"| n_common_logging
  n_case_service -->|"uses"| n_common_security
  n_case_service -->|"REST (AlertsClient)"| n_alerts_service
  n_case_service -.->|"case.closed"| n_audit_service
  n_case_service -.->|"case.closed"| n_notify_service
  n_case_service -.->|"case.closed"| n_report_service
  n_case_service -->|"reads/writes"| n_db_postgresql_case
  classDef focus stroke-width:3px,font-weight:bold
```

## L2 · Components

```mermaid
flowchart TB
  subgraph n_case_serviceWeb [Web]
    n_CaseController["CaseController"]
  end
  subgraph n_case_serviceApplication [Application]
    n_AlertRaisedListener["AlertRaisedListener"]
    n_CaseService["CaseService"]
    n_CaseEvents["CaseEvents"]
  end
  subgraph n_case_servicePersistence [Persistence]
    n_Case["Case"]
    n_CaseRepository["CaseRepository"]
  end
  subgraph n_case_serviceIntegration [Integration]
    n_AlertsClient["AlertsClient"]
  end
  n_AlertRaisedListener --> n_CaseService
  n_CaseController --> n_CaseService
  n_CaseService --> n_AlertsClient
  n_CaseService --> n_CaseEvents
  n_CaseService --> n_CaseRepository
```

## Flow · CaseController

```mermaid
sequenceDiagram
  autonumber
  actor Client
  participant CaseController
  participant CaseService
  participant CaseRepository
  participant AlertsClient
  participant CaseEvents
  participant Kafka
  Client->>CaseController: POST /api/case
  CaseController->>CaseService: create()
  CaseService->>CaseRepository: save()
  CaseService->>AlertsClient: call()
  CaseService->>CaseEvents: emit()
  CaseEvents-->>Kafka: publish «case.closed»
  CaseController-->>Client: response
  Client->>CaseController: GET /api/case/{id}
  CaseController->>CaseService: find()
  CaseService->>CaseRepository: load()
  CaseController-->>Client: response
```

## L3 · Classes

### `com.acme.case.api`

```mermaid
classDiagram
  class CaseController {
    -CaseService caseService
    +create(String) String
    +get(String) String
  }
```

### `com.acme.case.client`

```mermaid
classDiagram
  class AlertsClient {
    <<interface>>
    +call(String) void
  }
```

### `com.acme.case.domain`

```mermaid
classDiagram
  class Case {
    <<entity>>
    -String id
    -String status
    -String createdBy
    -String updatedAt
  }
```

### `com.acme.case.listener`

```mermaid
classDiagram
  class AlertRaisedListener {
    -CaseService caseService
    +on(String) void
  }
```

### `com.acme.case.messaging`

```mermaid
classDiagram
  class CaseEvents {
    -KafkaTemplate~String, String~ kafkaTemplate
    +emit(String) void
  }
```

### `com.acme.case.repo`

```mermaid
classDiagram
  class CaseRepository {
    +save(String) String
    +load(String) String
  }
```

_2 more package(s) omitted — see graph.json for all._

## File map

- `case-service/src/main/java/com/acme/case/CaseApplication.java:7` — class **CaseApplication** (model)
- `case-service/src/main/java/com/acme/case/api/CaseController.java:13` — class **CaseController** (controller)
- `case-service/src/main/java/com/acme/case/client/AlertsClient.java:8` — interface **AlertsClient** (client)
- `case-service/src/main/java/com/acme/case/domain/Case.java:9` — class **Case** (entity)
- `case-service/src/main/java/com/acme/case/listener/AlertRaisedListener.java:8` — class **AlertRaisedListener** (component)
- `case-service/src/main/java/com/acme/case/messaging/CaseEvents.java:7` — class **CaseEvents** (component)
- `case-service/src/main/java/com/acme/case/repo/CaseRepository.java:6` — class **CaseRepository** (repository)
- `case-service/src/main/java/com/acme/case/service/CaseService.java:9` — class **CaseService** (service)
