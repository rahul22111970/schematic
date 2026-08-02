# audit-service

| | |
|---|---|
| Kind | service (maven) |
| Path | `audit-service` |
| App name | `audit-service` |
| Port | 8110 |
| Uses | common-core, common-logging, report-kit |

## API

| Method | Path | Handler | Flow | Source |
|---|---|---|---|---|
| POST | `/api/audit` | AuditController.create | AuditService.create → AuditRepository.save | [AuditController.java:22](../../audit-service/src/main/java/com/acme/audit/api/AuditController.java#L22) |
| GET | `/api/audit/{id}` | AuditController.get | AuditService.find → AuditRepository.load | [AuditController.java:27](../../audit-service/src/main/java/com/acme/audit/api/AuditController.java#L27) |

## Events

- consumes `case.closed` → CaseClosedListener.on (CaseClosedListener.java)
- consumes `screening.hit` → ScreeningHitListener.on (ScreeningHitListener.java)

## Entities

| Class | Table |
|---|---|
| Audit | `audits` |

## Neighborhood

```mermaid
flowchart LR
  n_audit_service["audit-service"]:::focus
  n_common_core[/"common-core"/]
  n_common_logging[/"common-logging"/]
  n_report_kit[/"report-kit"/]
  n_db_postgresql_audit(["postgresql: audit"])
  n_case_service["case-service"]
  n_screening_service["screening-service"]
  n_audit_service -->|"uses"| n_common_core
  n_audit_service -->|"uses"| n_common_logging
  n_audit_service -->|"uses"| n_report_kit
  n_audit_service -->|"reads/writes"| n_db_postgresql_audit
  n_case_service -.->|"case.closed"| n_audit_service
  n_screening_service -.->|"screening.hit"| n_audit_service
  classDef focus stroke-width:3px,font-weight:bold
```

## L2 · Components

```mermaid
flowchart TB
  subgraph n_audit_serviceWeb [Web]
    n_AuditController["AuditController"]
  end
  subgraph n_audit_serviceApplication [Application]
    n_CaseClosedListener["CaseClosedListener"]
    n_ScreeningHitListener["ScreeningHitListener"]
    n_AuditService["AuditService"]
  end
  subgraph n_audit_servicePersistence [Persistence]
    n_Audit["Audit"]
    n_AuditRepository["AuditRepository"]
  end
  n_CaseClosedListener --> n_AuditService
  n_ScreeningHitListener --> n_AuditService
  n_AuditController --> n_AuditService
  n_AuditService --> n_AuditRepository
```

## Flow · AuditController

```mermaid
sequenceDiagram
  autonumber
  actor Client
  participant AuditController
  participant AuditService
  participant AuditRepository
  Client->>AuditController: POST /api/audit
  AuditController->>AuditService: create()
  AuditService->>AuditRepository: save()
  AuditController-->>Client: response
  Client->>AuditController: GET /api/audit/{id}
  AuditController->>AuditService: find()
  AuditService->>AuditRepository: load()
  AuditController-->>Client: response
```

## L3 · Classes

### `com.acme.audit.listener`

```mermaid
classDiagram
  class CaseClosedListener {
    -AuditService auditService
    +on(String) void
  }
  class ScreeningHitListener {
    -AuditService auditService
    +on(String) void
  }
```

### `com.acme.audit.api`

```mermaid
classDiagram
  class AuditController {
    -AuditService auditService
    +create(String) String
    +get(String) String
  }
```

### `com.acme.audit.domain`

```mermaid
classDiagram
  class Audit {
    <<entity>>
    -String id
    -String status
    -String createdBy
    -String updatedAt
  }
```

### `com.acme.audit.repo`

```mermaid
classDiagram
  class AuditRepository {
    +save(String) String
    +load(String) String
  }
```

### `com.acme.audit.service`

```mermaid
classDiagram
  class AuditService {
    -AuditRepository auditRepository
    +create(String) String
    +find(String) String
  }
```

### `com.acme.audit`

```mermaid
classDiagram
  class AuditApplication {
    +main(String[]) void
  }
```

## File map

- `audit-service/src/main/java/com/acme/audit/AuditApplication.java:7` — class **AuditApplication** (model)
- `audit-service/src/main/java/com/acme/audit/api/AuditController.java:13` — class **AuditController** (controller)
- `audit-service/src/main/java/com/acme/audit/domain/Audit.java:9` — class **Audit** (entity)
- `audit-service/src/main/java/com/acme/audit/listener/CaseClosedListener.java:8` — class **CaseClosedListener** (component)
- `audit-service/src/main/java/com/acme/audit/listener/ScreeningHitListener.java:8` — class **ScreeningHitListener** (component)
- `audit-service/src/main/java/com/acme/audit/repo/AuditRepository.java:6` — class **AuditRepository** (repository)
- `audit-service/src/main/java/com/acme/audit/service/AuditService.java:7` — class **AuditService** (service)
