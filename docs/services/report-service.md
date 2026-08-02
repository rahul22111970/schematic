# report-service

| | |
|---|---|
| Kind | service (maven) |
| Path | `report-service` |
| App name | `report-service` |
| Port | 8108 |
| Uses | common-core, common-logging, common-security, report-kit, schema-registry |

## API

| Method | Path | Handler | Flow | Source |
|---|---|---|---|---|
| POST | `/api/report` | ReportController.create | ReportService.create → ReportRepository.save → LedgerClient.call | [ReportController.java:22](../../report-service/src/main/java/com/acme/report/api/ReportController.java#L22) |
| GET | `/api/report/{id}` | ReportController.get | ReportService.find → ReportRepository.load | [ReportController.java:27](../../report-service/src/main/java/com/acme/report/api/ReportController.java#L27) |

## Events

- consumes `case.closed` → CaseClosedListener.on (CaseClosedListener.java)

## Outbound clients

- LedgerClient → `ledger-service`

## Entities

| Class | Table |
|---|---|
| Report | `reports` |

## Neighborhood

```mermaid
flowchart LR
  n_report_service["report-service"]:::focus
  n_case_service["case-service"]
  n_common_core[/"common-core"/]
  n_common_logging[/"common-logging"/]
  n_common_security[/"common-security"/]
  n_report_kit[/"report-kit"/]
  n_schema_registry[/"schema-registry"/]
  n_ledger_service["ledger-service"]
  n_db_postgresql_report(["postgresql: report"])
  n_case_service -.->|"case.closed"| n_report_service
  n_report_service -->|"uses"| n_common_core
  n_report_service -->|"uses"| n_common_logging
  n_report_service -->|"uses"| n_common_security
  n_report_service -->|"uses"| n_report_kit
  n_report_service -->|"uses"| n_schema_registry
  n_report_service -->|"REST (LedgerClient)"| n_ledger_service
  n_report_service -->|"reads/writes"| n_db_postgresql_report
  classDef focus stroke-width:3px,font-weight:bold
```

## L2 · Components

```mermaid
flowchart TB
  subgraph n_report_serviceWeb [Web]
    n_ReportController["ReportController"]
  end
  subgraph n_report_serviceApplication [Application]
    n_CaseClosedListener["CaseClosedListener"]
    n_ReportService["ReportService"]
  end
  subgraph n_report_servicePersistence [Persistence]
    n_Report["Report"]
    n_ReportRepository["ReportRepository"]
  end
  subgraph n_report_serviceIntegration [Integration]
    n_LedgerClient["LedgerClient"]
  end
  n_CaseClosedListener --> n_ReportService
  n_ReportController --> n_ReportService
  n_ReportService --> n_LedgerClient
  n_ReportService --> n_ReportRepository
```

## Flow · ReportController

```mermaid
sequenceDiagram
  autonumber
  actor Client
  participant ReportController
  participant ReportService
  participant ReportRepository
  participant LedgerClient
  Client->>ReportController: POST /api/report
  ReportController->>ReportService: create()
  ReportService->>ReportRepository: save()
  ReportService->>LedgerClient: call()
  ReportController-->>Client: response
  Client->>ReportController: GET /api/report/{id}
  ReportController->>ReportService: find()
  ReportService->>ReportRepository: load()
  ReportController-->>Client: response
```

## L3 · Classes

### `com.acme.report.api`

```mermaid
classDiagram
  class ReportController {
    -ReportService reportService
    +create(String) String
    +get(String) String
  }
```

### `com.acme.report.client`

```mermaid
classDiagram
  class LedgerClient {
    <<interface>>
    +call(String) void
  }
```

### `com.acme.report.domain`

```mermaid
classDiagram
  class Report {
    <<entity>>
    -String id
    -String status
    -String createdBy
    -String updatedAt
  }
```

### `com.acme.report.listener`

```mermaid
classDiagram
  class CaseClosedListener {
    -ReportService reportService
    +on(String) void
  }
```

### `com.acme.report.repo`

```mermaid
classDiagram
  class ReportRepository {
    +save(String) String
    +load(String) String
  }
```

### `com.acme.report.service`

```mermaid
classDiagram
  class ReportService {
    -ReportRepository reportRepository
    -LedgerClient ledgerClient
    +create(String) String
    +find(String) String
  }
```

_1 more package(s) omitted — see graph.json for all._

## File map

- `report-service/src/main/java/com/acme/report/ReportApplication.java:7` — class **ReportApplication** (model)
- `report-service/src/main/java/com/acme/report/api/ReportController.java:13` — class **ReportController** (controller)
- `report-service/src/main/java/com/acme/report/client/LedgerClient.java:8` — interface **LedgerClient** (client)
- `report-service/src/main/java/com/acme/report/domain/Report.java:9` — class **Report** (entity)
- `report-service/src/main/java/com/acme/report/listener/CaseClosedListener.java:8` — class **CaseClosedListener** (component)
- `report-service/src/main/java/com/acme/report/repo/ReportRepository.java:6` — class **ReportRepository** (repository)
- `report-service/src/main/java/com/acme/report/service/ReportService.java:8` — class **ReportService** (service)
