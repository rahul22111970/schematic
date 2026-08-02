# txn-service

| | |
|---|---|
| Kind | service (maven) |
| Path | `txn-service` |
| App name | `txn-service` |
| Port | 8103 |
| Uses | common-core, common-logging, common-security, risk-models, schema-registry |

## API

| Method | Path | Handler | Flow | Source |
|---|---|---|---|---|
| POST | `/api/txn` | TxnController.create | TxnService.create → TxnRepository.save → AccountClient.call → TxnEvents.emit → publish «txn.posted» | [TxnController.java:22](../../txn-service/src/main/java/com/acme/txn/api/TxnController.java#L22) |
| GET | `/api/txn/{id}` | TxnController.get | TxnService.find → TxnRepository.load | [TxnController.java:27](../../txn-service/src/main/java/com/acme/txn/api/TxnController.java#L27) |

## Events

- produces `txn.posted` (TxnEvents.java)

## Outbound clients

- AccountClient → `account-service`

## Entities

| Class | Table |
|---|---|
| Txn | `txns` |

## Neighborhood

```mermaid
flowchart LR
  n_txn_service["txn-service"]:::focus
  n_common_core[/"common-core"/]
  n_common_logging[/"common-logging"/]
  n_common_security[/"common-security"/]
  n_risk_models[/"risk-models"/]
  n_schema_registry[/"schema-registry"/]
  n_account_service["account-service"]
  n_ledger_service["ledger-service"]
  n_limits_service["limits-service"]
  n_screening_service["screening-service"]
  n_db_postgresql_txn(["postgresql: txn"])
  n_txn_service -->|"uses"| n_common_core
  n_txn_service -->|"uses"| n_common_logging
  n_txn_service -->|"uses"| n_common_security
  n_txn_service -->|"uses"| n_risk_models
  n_txn_service -->|"uses"| n_schema_registry
  n_txn_service -->|"REST (AccountClient)"| n_account_service
  n_txn_service -.->|"txn.posted"| n_ledger_service
  n_txn_service -.->|"txn.posted"| n_limits_service
  n_txn_service -.->|"txn.posted"| n_screening_service
  n_txn_service -->|"reads/writes"| n_db_postgresql_txn
  classDef focus stroke-width:3px,font-weight:bold
```

## L2 · Components

```mermaid
flowchart TB
  subgraph n_txn_serviceWeb [Web]
    n_TxnController["TxnController"]
  end
  subgraph n_txn_serviceApplication [Application]
    n_TxnService["TxnService"]
    n_TxnEvents["TxnEvents"]
  end
  subgraph n_txn_servicePersistence [Persistence]
    n_Txn["Txn"]
    n_TxnRepository["TxnRepository"]
  end
  subgraph n_txn_serviceIntegration [Integration]
    n_AccountClient["AccountClient"]
  end
  n_TxnController --> n_TxnService
  n_TxnService --> n_AccountClient
  n_TxnService --> n_TxnEvents
  n_TxnService --> n_TxnRepository
```

## Flow · TxnController

```mermaid
sequenceDiagram
  autonumber
  actor Client
  participant TxnController
  participant TxnService
  participant TxnRepository
  participant AccountClient
  participant TxnEvents
  participant Kafka
  Client->>TxnController: POST /api/txn
  TxnController->>TxnService: create()
  TxnService->>TxnRepository: save()
  TxnService->>AccountClient: call()
  TxnService->>TxnEvents: emit()
  TxnEvents-->>Kafka: publish «txn.posted»
  TxnController-->>Client: response
  Client->>TxnController: GET /api/txn/{id}
  TxnController->>TxnService: find()
  TxnService->>TxnRepository: load()
  TxnController-->>Client: response
```

## L3 · Classes

### `com.acme.txn.api`

```mermaid
classDiagram
  class TxnController {
    -TxnService txnService
    +create(String) String
    +get(String) String
  }
```

### `com.acme.txn.client`

```mermaid
classDiagram
  class AccountClient {
    <<interface>>
    +call(String) void
  }
```

### `com.acme.txn.domain`

```mermaid
classDiagram
  class Txn {
    <<entity>>
    -String id
    -String status
    -String createdBy
    -String updatedAt
  }
```

### `com.acme.txn.messaging`

```mermaid
classDiagram
  class TxnEvents {
    -KafkaTemplate~String, String~ kafkaTemplate
    +emit(String) void
  }
```

### `com.acme.txn.repo`

```mermaid
classDiagram
  class TxnRepository {
    +save(String) String
    +load(String) String
  }
```

### `com.acme.txn.service`

```mermaid
classDiagram
  class TxnService {
    -TxnRepository txnRepository
    -AccountClient accountClient
    -TxnEvents txnEvents
    +create(String) String
    +find(String) String
  }
```

_1 more package(s) omitted — see graph.json for all._

## File map

- `txn-service/src/main/java/com/acme/txn/TxnApplication.java:7` — class **TxnApplication** (model)
- `txn-service/src/main/java/com/acme/txn/api/TxnController.java:13` — class **TxnController** (controller)
- `txn-service/src/main/java/com/acme/txn/client/AccountClient.java:8` — interface **AccountClient** (client)
- `txn-service/src/main/java/com/acme/txn/domain/Txn.java:9` — class **Txn** (entity)
- `txn-service/src/main/java/com/acme/txn/messaging/TxnEvents.java:7` — class **TxnEvents** (component)
- `txn-service/src/main/java/com/acme/txn/repo/TxnRepository.java:6` — class **TxnRepository** (repository)
- `txn-service/src/main/java/com/acme/txn/service/TxnService.java:9` — class **TxnService** (service)
