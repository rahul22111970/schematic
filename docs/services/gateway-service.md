# gateway-service

| | |
|---|---|
| Kind | service (maven) |
| Path | `gateway-service` |
| App name | `gateway-service` |
| Port | 8100 |
| Uses | common-core, common-logging, common-security, common-web |

## API

| Method | Path | Handler | Flow | Source |
|---|---|---|---|---|
| POST | `/api/gateway` | GatewayController.create | GatewayService.create → GatewayRepository.save → CustomerClient.call → AccountClient.call | [GatewayController.java:22](../../gateway-service/src/main/java/com/acme/gateway/api/GatewayController.java#L22) |
| GET | `/api/gateway/{id}` | GatewayController.get | GatewayService.find → GatewayRepository.load | [GatewayController.java:27](../../gateway-service/src/main/java/com/acme/gateway/api/GatewayController.java#L27) |

## Outbound clients

- AccountClient → `account-service`
- CustomerClient → `customer-service`

## Entities

| Class | Table |
|---|---|
| Gateway | `gateways` |

## Neighborhood

```mermaid
flowchart LR
  n_gateway_service["gateway-service"]:::focus
  n_common_core[/"common-core"/]
  n_common_logging[/"common-logging"/]
  n_common_security[/"common-security"/]
  n_common_web[/"common-web"/]
  n_account_service["account-service"]
  n_customer_service["customer-service"]
  n_db_postgresql_gateway(["postgresql: gateway"])
  n_gateway_service -->|"uses"| n_common_core
  n_gateway_service -->|"uses"| n_common_logging
  n_gateway_service -->|"uses"| n_common_security
  n_gateway_service -->|"uses"| n_common_web
  n_gateway_service -->|"REST (AccountClient)"| n_account_service
  n_gateway_service -->|"REST (CustomerClient)"| n_customer_service
  n_gateway_service -->|"reads/writes"| n_db_postgresql_gateway
  classDef focus stroke-width:3px,font-weight:bold
```

## L2 · Components

```mermaid
flowchart TB
  subgraph n_gateway_serviceWeb [Web]
    n_GatewayController["GatewayController"]
  end
  subgraph n_gateway_serviceApplication [Application]
    n_GatewayService["GatewayService"]
  end
  subgraph n_gateway_servicePersistence [Persistence]
    n_Gateway["Gateway"]
    n_GatewayRepository["GatewayRepository"]
  end
  subgraph n_gateway_serviceIntegration [Integration]
    n_AccountClient["AccountClient"]
    n_CustomerClient["CustomerClient"]
  end
  n_GatewayController --> n_GatewayService
  n_GatewayService --> n_AccountClient
  n_GatewayService --> n_CustomerClient
  n_GatewayService --> n_GatewayRepository
```

## Flow · GatewayController

```mermaid
sequenceDiagram
  autonumber
  actor Client
  participant GatewayController
  participant GatewayService
  participant GatewayRepository
  participant CustomerClient
  participant AccountClient
  Client->>GatewayController: POST /api/gateway
  GatewayController->>GatewayService: create()
  GatewayService->>GatewayRepository: save()
  GatewayService->>CustomerClient: call()
  GatewayService->>AccountClient: call()
  GatewayController-->>Client: response
  Client->>GatewayController: GET /api/gateway/{id}
  GatewayController->>GatewayService: find()
  GatewayService->>GatewayRepository: load()
  GatewayController-->>Client: response
```

## L3 · Classes

### `com.acme.gateway.client`

```mermaid
classDiagram
  class AccountClient {
    <<interface>>
    +call(String) void
  }
  class CustomerClient {
    <<interface>>
    +call(String) void
  }
```

### `com.acme.gateway.api`

```mermaid
classDiagram
  class GatewayController {
    -GatewayService gatewayService
    +create(String) String
    +get(String) String
  }
```

### `com.acme.gateway.domain`

```mermaid
classDiagram
  class Gateway {
    <<entity>>
    -String id
    -String status
    -String createdBy
    -String updatedAt
  }
```

### `com.acme.gateway.repo`

```mermaid
classDiagram
  class GatewayRepository {
    +save(String) String
    +load(String) String
  }
```

### `com.acme.gateway.service`

```mermaid
classDiagram
  class GatewayService {
    -GatewayRepository gatewayRepository
    -CustomerClient customerClient
    -AccountClient accountClient
    +create(String) String
    +find(String) String
  }
```

### `com.acme.gateway`

```mermaid
classDiagram
  class GatewayApplication {
    +main(String[]) void
  }
```

## File map

- `gateway-service/src/main/java/com/acme/gateway/GatewayApplication.java:7` — class **GatewayApplication** (model)
- `gateway-service/src/main/java/com/acme/gateway/api/GatewayController.java:13` — class **GatewayController** (controller)
- `gateway-service/src/main/java/com/acme/gateway/client/AccountClient.java:8` — interface **AccountClient** (client)
- `gateway-service/src/main/java/com/acme/gateway/client/CustomerClient.java:8` — interface **CustomerClient** (client)
- `gateway-service/src/main/java/com/acme/gateway/domain/Gateway.java:9` — class **Gateway** (entity)
- `gateway-service/src/main/java/com/acme/gateway/repo/GatewayRepository.java:6` — class **GatewayRepository** (repository)
- `gateway-service/src/main/java/com/acme/gateway/service/GatewayService.java:9` — class **GatewayService** (service)
