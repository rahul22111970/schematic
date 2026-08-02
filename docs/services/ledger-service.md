# ledger-service

| | |
|---|---|
| Kind | service (maven) |
| Path | `ledger-service` |
| App name | `ledger-service` |
| Port | 8111 |
| Uses | common-core, common-logging, report-kit |

## API

| Method | Path | Handler | Flow | Source |
|---|---|---|---|---|
| POST | `/api/ledger` | LedgerController.create | LedgerService.create → LedgerRepository.save | [LedgerController.java:22](../../ledger-service/src/main/java/com/acme/ledger/api/LedgerController.java#L22) |
| GET | `/api/ledger/{id}` | LedgerController.get | LedgerService.find → LedgerRepository.load | [LedgerController.java:27](../../ledger-service/src/main/java/com/acme/ledger/api/LedgerController.java#L27) |

## Events

- consumes `txn.posted` → TxnPostedListener.on (TxnPostedListener.java)

## Entities

| Class | Table |
|---|---|
| Ledger | `ledgers` |

## Neighborhood

```mermaid
flowchart LR
  n_ledger_service["ledger-service"]:::focus
  n_common_core[/"common-core"/]
  n_common_logging[/"common-logging"/]
  n_report_kit[/"report-kit"/]
  n_db_postgresql_ledger(["postgresql: ledger"])
  n_report_service["report-service"]
  n_txn_service["txn-service"]
  n_ledger_service -->|"uses"| n_common_core
  n_ledger_service -->|"uses"| n_common_logging
  n_ledger_service -->|"uses"| n_report_kit
  n_ledger_service -->|"reads/writes"| n_db_postgresql_ledger
  n_report_service -->|"REST (LedgerClient)"| n_ledger_service
  n_txn_service -.->|"txn.posted"| n_ledger_service
  classDef focus stroke-width:3px,font-weight:bold
```

## L2 · Components

```mermaid
flowchart TB
  subgraph n_ledger_serviceWeb [Web]
    n_LedgerController["LedgerController"]
  end
  subgraph n_ledger_serviceApplication [Application]
    n_TxnPostedListener["TxnPostedListener"]
    n_LedgerService["LedgerService"]
  end
  subgraph n_ledger_servicePersistence [Persistence]
    n_Ledger["Ledger"]
    n_LedgerRepository["LedgerRepository"]
  end
  n_TxnPostedListener --> n_LedgerService
  n_LedgerController --> n_LedgerService
  n_LedgerService --> n_LedgerRepository
```

## Flow · LedgerController

```mermaid
sequenceDiagram
  autonumber
  actor Client
  participant LedgerController
  participant LedgerService
  participant LedgerRepository
  Client->>LedgerController: POST /api/ledger
  LedgerController->>LedgerService: create()
  LedgerService->>LedgerRepository: save()
  LedgerController-->>Client: response
  Client->>LedgerController: GET /api/ledger/{id}
  LedgerController->>LedgerService: find()
  LedgerService->>LedgerRepository: load()
  LedgerController-->>Client: response
```

## L3 · Classes

### `com.acme.ledger.api`

```mermaid
classDiagram
  class LedgerController {
    -LedgerService ledgerService
    +create(String) String
    +get(String) String
  }
```

### `com.acme.ledger.domain`

```mermaid
classDiagram
  class Ledger {
    <<entity>>
    -String id
    -String status
    -String createdBy
    -String updatedAt
  }
```

### `com.acme.ledger.listener`

```mermaid
classDiagram
  class TxnPostedListener {
    -LedgerService ledgerService
    +on(String) void
  }
```

### `com.acme.ledger.repo`

```mermaid
classDiagram
  class LedgerRepository {
    +save(String) String
    +load(String) String
  }
```

### `com.acme.ledger.service`

```mermaid
classDiagram
  class LedgerService {
    -LedgerRepository ledgerRepository
    +create(String) String
    +find(String) String
  }
```

### `com.acme.ledger`

```mermaid
classDiagram
  class LedgerApplication {
    +main(String[]) void
  }
```

## File map

- `ledger-service/src/main/java/com/acme/ledger/LedgerApplication.java:7` — class **LedgerApplication** (model)
- `ledger-service/src/main/java/com/acme/ledger/api/LedgerController.java:13` — class **LedgerController** (controller)
- `ledger-service/src/main/java/com/acme/ledger/domain/Ledger.java:9` — class **Ledger** (entity)
- `ledger-service/src/main/java/com/acme/ledger/listener/TxnPostedListener.java:8` — class **TxnPostedListener** (component)
- `ledger-service/src/main/java/com/acme/ledger/repo/LedgerRepository.java:6` — class **LedgerRepository** (repository)
- `ledger-service/src/main/java/com/acme/ledger/service/LedgerService.java:7` — class **LedgerService** (service)
