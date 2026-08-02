# customer-service

| | |
|---|---|
| Kind | service (maven) |
| Path | `customer-service` |
| App name | `customer-service` |
| Port | 8101 |
| Uses | common-core, common-logging, common-security, common-web, schema-registry |

## API

| Method | Path | Handler | Flow | Source |
|---|---|---|---|---|
| POST | `/api/customer` | CustomerController.create | CustomerService.create → CustomerRepository.save → AccountClient.call | [CustomerController.java:22](../../customer-service/src/main/java/com/acme/customer/api/CustomerController.java#L22) |
| GET | `/api/customer/{id}` | CustomerController.get | CustomerService.find → CustomerRepository.load | [CustomerController.java:27](../../customer-service/src/main/java/com/acme/customer/api/CustomerController.java#L27) |

## Outbound clients

- AccountClient → `account-service`

## Entities

| Class | Table |
|---|---|
| Customer | `customers` |

## Neighborhood

```mermaid
flowchart LR
  n_customer_service["customer-service"]:::focus
  n_common_core[/"common-core"/]
  n_common_logging[/"common-logging"/]
  n_common_security[/"common-security"/]
  n_common_web[/"common-web"/]
  n_schema_registry[/"schema-registry"/]
  n_account_service["account-service"]
  n_db_postgresql_customer(["postgresql: customer"])
  n_gateway_service["gateway-service"]
  n_customer_service -->|"uses"| n_common_core
  n_customer_service -->|"uses"| n_common_logging
  n_customer_service -->|"uses"| n_common_security
  n_customer_service -->|"uses"| n_common_web
  n_customer_service -->|"uses"| n_schema_registry
  n_customer_service -->|"REST (AccountClient)"| n_account_service
  n_customer_service -->|"reads/writes"| n_db_postgresql_customer
  n_gateway_service -->|"REST (CustomerClient)"| n_customer_service
  classDef focus stroke-width:3px,font-weight:bold
```

## L2 · Components

```mermaid
flowchart TB
  subgraph n_customer_serviceWeb [Web]
    n_CustomerController["CustomerController"]
  end
  subgraph n_customer_serviceApplication [Application]
    n_CustomerService["CustomerService"]
  end
  subgraph n_customer_servicePersistence [Persistence]
    n_Customer["Customer"]
    n_CustomerRepository["CustomerRepository"]
  end
  subgraph n_customer_serviceIntegration [Integration]
    n_AccountClient["AccountClient"]
  end
  n_CustomerController --> n_CustomerService
  n_CustomerService --> n_AccountClient
  n_CustomerService --> n_CustomerRepository
```

## Flow · CustomerController

```mermaid
sequenceDiagram
  autonumber
  actor Client
  participant CustomerController
  participant CustomerService
  participant CustomerRepository
  participant AccountClient
  Client->>CustomerController: POST /api/customer
  CustomerController->>CustomerService: create()
  CustomerService->>CustomerRepository: save()
  CustomerService->>AccountClient: call()
  CustomerController-->>Client: response
  Client->>CustomerController: GET /api/customer/{id}
  CustomerController->>CustomerService: find()
  CustomerService->>CustomerRepository: load()
  CustomerController-->>Client: response
```

## L3 · Classes

### `com.acme.customer.api`

```mermaid
classDiagram
  class CustomerController {
    -CustomerService customerService
    +create(String) String
    +get(String) String
  }
```

### `com.acme.customer.client`

```mermaid
classDiagram
  class AccountClient {
    <<interface>>
    +call(String) void
  }
```

### `com.acme.customer.domain`

```mermaid
classDiagram
  class Customer {
    <<entity>>
    -String id
    -String status
    -String createdBy
    -String updatedAt
  }
```

### `com.acme.customer.repo`

```mermaid
classDiagram
  class CustomerRepository {
    +save(String) String
    +load(String) String
  }
```

### `com.acme.customer.service`

```mermaid
classDiagram
  class CustomerService {
    -CustomerRepository customerRepository
    -AccountClient accountClient
    +create(String) String
    +find(String) String
  }
```

### `com.acme.customer`

```mermaid
classDiagram
  class CustomerApplication {
    +main(String[]) void
  }
```

## File map

- `customer-service/src/main/java/com/acme/customer/CustomerApplication.java:7` — class **CustomerApplication** (model)
- `customer-service/src/main/java/com/acme/customer/api/CustomerController.java:13` — class **CustomerController** (controller)
- `customer-service/src/main/java/com/acme/customer/client/AccountClient.java:8` — interface **AccountClient** (client)
- `customer-service/src/main/java/com/acme/customer/domain/Customer.java:9` — class **Customer** (entity)
- `customer-service/src/main/java/com/acme/customer/repo/CustomerRepository.java:6` — class **CustomerRepository** (repository)
- `customer-service/src/main/java/com/acme/customer/service/CustomerService.java:8` — class **CustomerService** (service)
