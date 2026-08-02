# notify-service

| | |
|---|---|
| Kind | service (maven) |
| Path | `notify-service` |
| App name | `notify-service` |
| Port | 8109 |
| Uses | common-core, common-logging, common-security, common-web, schema-registry |

## API

| Method | Path | Handler | Flow | Source |
|---|---|---|---|---|
| POST | `/api/notify` | NotifyController.create | NotifyService.create → NotifyRepository.save → ProfileClient.call | [NotifyController.java:22](../../notify-service/src/main/java/com/acme/notify/api/NotifyController.java#L22) |
| GET | `/api/notify/{id}` | NotifyController.get | NotifyService.find → NotifyRepository.load | [NotifyController.java:27](../../notify-service/src/main/java/com/acme/notify/api/NotifyController.java#L27) |

## Events

- consumes `case.closed` → CaseClosedListener.on (CaseClosedListener.java)
- consumes `alert.raised` → AlertRaisedListener.on (AlertRaisedListener.java)

## Outbound clients

- ProfileClient → `profile-service`

## Entities

| Class | Table |
|---|---|
| Notify | `notifys` |

## Neighborhood

```mermaid
flowchart LR
  n_notify_service["notify-service"]:::focus
  n_alerts_service["alerts-service"]
  n_case_service["case-service"]
  n_common_core[/"common-core"/]
  n_common_logging[/"common-logging"/]
  n_common_security[/"common-security"/]
  n_common_web[/"common-web"/]
  n_schema_registry[/"schema-registry"/]
  n_profile_service["profile-service"]
  n_db_postgresql_notify(["postgresql: notify"])
  n_alerts_service -.->|"alert.raised"| n_notify_service
  n_case_service -.->|"case.closed"| n_notify_service
  n_notify_service -->|"uses"| n_common_core
  n_notify_service -->|"uses"| n_common_logging
  n_notify_service -->|"uses"| n_common_security
  n_notify_service -->|"uses"| n_common_web
  n_notify_service -->|"uses"| n_schema_registry
  n_notify_service -->|"REST (ProfileClient)"| n_profile_service
  n_notify_service -->|"reads/writes"| n_db_postgresql_notify
  classDef focus stroke-width:3px,font-weight:bold
```

## L2 · Components

```mermaid
flowchart TB
  subgraph n_notify_serviceWeb [Web]
    n_NotifyController["NotifyController"]
  end
  subgraph n_notify_serviceApplication [Application]
    n_CaseClosedListener["CaseClosedListener"]
    n_AlertRaisedListener["AlertRaisedListener"]
    n_NotifyService["NotifyService"]
  end
  subgraph n_notify_servicePersistence [Persistence]
    n_Notify["Notify"]
    n_NotifyRepository["NotifyRepository"]
  end
  subgraph n_notify_serviceIntegration [Integration]
    n_ProfileClient["ProfileClient"]
  end
  n_CaseClosedListener --> n_NotifyService
  n_AlertRaisedListener --> n_NotifyService
  n_NotifyController --> n_NotifyService
  n_NotifyService --> n_NotifyRepository
  n_NotifyService --> n_ProfileClient
```

## Flow · NotifyController

```mermaid
sequenceDiagram
  autonumber
  actor Client
  participant NotifyController
  participant NotifyService
  participant NotifyRepository
  participant ProfileClient
  Client->>NotifyController: POST /api/notify
  NotifyController->>NotifyService: create()
  NotifyService->>NotifyRepository: save()
  NotifyService->>ProfileClient: call()
  NotifyController-->>Client: response
  Client->>NotifyController: GET /api/notify/{id}
  NotifyController->>NotifyService: find()
  NotifyService->>NotifyRepository: load()
  NotifyController-->>Client: response
```

## L3 · Classes

### `com.acme.notify.listener`

```mermaid
classDiagram
  class CaseClosedListener {
    -NotifyService notifyService
    +on(String) void
  }
  class AlertRaisedListener {
    -NotifyService notifyService
    +on(String) void
  }
```

### `com.acme.notify.api`

```mermaid
classDiagram
  class NotifyController {
    -NotifyService notifyService
    +create(String) String
    +get(String) String
  }
```

### `com.acme.notify.client`

```mermaid
classDiagram
  class ProfileClient {
    <<interface>>
    +call(String) void
  }
```

### `com.acme.notify.domain`

```mermaid
classDiagram
  class Notify {
    <<entity>>
    -String id
    -String status
    -String createdBy
    -String updatedAt
  }
```

### `com.acme.notify.repo`

```mermaid
classDiagram
  class NotifyRepository {
    +save(String) String
    +load(String) String
  }
```

### `com.acme.notify.service`

```mermaid
classDiagram
  class NotifyService {
    -NotifyRepository notifyRepository
    -ProfileClient profileClient
    +create(String) String
    +find(String) String
  }
```

_1 more package(s) omitted — see graph.json for all._

## File map

- `notify-service/src/main/java/com/acme/notify/NotifyApplication.java:7` — class **NotifyApplication** (model)
- `notify-service/src/main/java/com/acme/notify/api/NotifyController.java:13` — class **NotifyController** (controller)
- `notify-service/src/main/java/com/acme/notify/client/ProfileClient.java:8` — interface **ProfileClient** (client)
- `notify-service/src/main/java/com/acme/notify/domain/Notify.java:9` — class **Notify** (entity)
- `notify-service/src/main/java/com/acme/notify/listener/AlertRaisedListener.java:8` — class **AlertRaisedListener** (component)
- `notify-service/src/main/java/com/acme/notify/listener/CaseClosedListener.java:8` — class **CaseClosedListener** (component)
- `notify-service/src/main/java/com/acme/notify/repo/NotifyRepository.java:6` — class **NotifyRepository** (repository)
- `notify-service/src/main/java/com/acme/notify/service/NotifyService.java:8` — class **NotifyService** (service)
