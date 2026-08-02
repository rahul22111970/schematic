# account-service

| | |
|---|---|
| Kind | service (maven) |
| Path | `account-service` |
| App name | `account-service` |
| Port | 8102 |
| Uses | common-core, common-logging, common-security, schema-registry |

## API

| Method | Path | Handler | Flow | Source |
|---|---|---|---|---|
| POST | `/api/account` | AccountController.create | AccountService.create → AccountRepository.save | [AccountController.java:22](../../account-service/src/main/java/com/acme/account/api/AccountController.java#L22) |
| GET | `/api/account/{id}` | AccountController.get | AccountService.find → AccountRepository.load | [AccountController.java:27](../../account-service/src/main/java/com/acme/account/api/AccountController.java#L27) |

## Entities

| Class | Table |
|---|---|
| Account | `accounts` |

## Neighborhood

```mermaid
flowchart LR
  n_account_service["account-service"]:::focus
  n_common_core[/"common-core"/]
  n_common_logging[/"common-logging"/]
  n_common_security[/"common-security"/]
  n_schema_registry[/"schema-registry"/]
  n_db_postgresql_account(["postgresql: account"])
  n_customer_service["customer-service"]
  n_gateway_service["gateway-service"]
  n_txn_service["txn-service"]
  n_account_service -->|"uses"| n_common_core
  n_account_service -->|"uses"| n_common_logging
  n_account_service -->|"uses"| n_common_security
  n_account_service -->|"uses"| n_schema_registry
  n_account_service -->|"reads/writes"| n_db_postgresql_account
  n_customer_service -->|"REST (AccountClient)"| n_account_service
  n_gateway_service -->|"REST (AccountClient)"| n_account_service
  n_txn_service -->|"REST (AccountClient)"| n_account_service
  classDef focus stroke-width:3px,font-weight:bold
```

## L2 · Components

```mermaid
flowchart TB
  subgraph n_account_serviceWeb [Web]
    n_AccountController["AccountController"]
  end
  subgraph n_account_serviceApplication [Application]
    n_AccountService["AccountService"]
  end
  subgraph n_account_servicePersistence [Persistence]
    n_Account["Account"]
    n_AccountRepository["AccountRepository"]
  end
  n_AccountController --> n_AccountService
  n_AccountService --> n_AccountRepository
```

## Flow · AccountController

```mermaid
sequenceDiagram
  autonumber
  actor Client
  participant AccountController
  participant AccountService
  participant AccountRepository
  Client->>AccountController: POST /api/account
  AccountController->>AccountService: create()
  AccountService->>AccountRepository: save()
  AccountController-->>Client: response
  Client->>AccountController: GET /api/account/{id}
  AccountController->>AccountService: find()
  AccountService->>AccountRepository: load()
  AccountController-->>Client: response
```

## L3 · Classes

### `com.acme.account.api`

```mermaid
classDiagram
  class AccountController {
    -AccountService accountService
    +create(String) String
    +get(String) String
  }
```

### `com.acme.account.domain`

```mermaid
classDiagram
  class Account {
    <<entity>>
    -String id
    -String status
    -String createdBy
    -String updatedAt
  }
```

### `com.acme.account.repo`

```mermaid
classDiagram
  class AccountRepository {
    +save(String) String
    +load(String) String
  }
```

### `com.acme.account.service`

```mermaid
classDiagram
  class AccountService {
    -AccountRepository accountRepository
    +create(String) String
    +find(String) String
  }
```

### `com.acme.account`

```mermaid
classDiagram
  class AccountApplication {
    +main(String[]) void
  }
```

## File map

- `account-service/src/main/java/com/acme/account/AccountApplication.java:7` — class **AccountApplication** (model)
- `account-service/src/main/java/com/acme/account/api/AccountController.java:13` — class **AccountController** (controller)
- `account-service/src/main/java/com/acme/account/domain/Account.java:9` — class **Account** (entity)
- `account-service/src/main/java/com/acme/account/repo/AccountRepository.java:6` — class **AccountRepository** (repository)
- `account-service/src/main/java/com/acme/account/service/AccountService.java:7` — class **AccountService** (service)
