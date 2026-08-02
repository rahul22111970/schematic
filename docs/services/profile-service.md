# profile-service

| | |
|---|---|
| Kind | service (maven) |
| Path | `profile-service` |
| App name | `profile-service` |
| Port | 8113 |
| Uses | common-core, common-logging, common-security, common-web, schema-registry |

## API

| Method | Path | Handler | Flow | Source |
|---|---|---|---|---|
| POST | `/api/profile` | ProfileController.create | ProfileService.create → ProfileRepository.save | [ProfileController.java:22](../../profile-service/src/main/java/com/acme/profile/api/ProfileController.java#L22) |
| GET | `/api/profile/{id}` | ProfileController.get | ProfileService.find → ProfileRepository.load | [ProfileController.java:27](../../profile-service/src/main/java/com/acme/profile/api/ProfileController.java#L27) |

## Entities

| Class | Table |
|---|---|
| Profile | `profiles` |

## Neighborhood

```mermaid
flowchart LR
  n_profile_service["profile-service"]:::focus
  n_notify_service["notify-service"]
  n_common_core[/"common-core"/]
  n_common_logging[/"common-logging"/]
  n_common_security[/"common-security"/]
  n_common_web[/"common-web"/]
  n_schema_registry[/"schema-registry"/]
  n_db_postgresql_profile(["postgresql: profile"])
  n_notify_service -->|"REST (ProfileClient)"| n_profile_service
  n_profile_service -->|"uses"| n_common_core
  n_profile_service -->|"uses"| n_common_logging
  n_profile_service -->|"uses"| n_common_security
  n_profile_service -->|"uses"| n_common_web
  n_profile_service -->|"uses"| n_schema_registry
  n_profile_service -->|"reads/writes"| n_db_postgresql_profile
  classDef focus stroke-width:3px,font-weight:bold
```

## L2 · Components

```mermaid
flowchart TB
  subgraph n_profile_serviceWeb [Web]
    n_ProfileController["ProfileController"]
  end
  subgraph n_profile_serviceApplication [Application]
    n_ProfileService["ProfileService"]
  end
  subgraph n_profile_servicePersistence [Persistence]
    n_Profile["Profile"]
    n_ProfileRepository["ProfileRepository"]
  end
  n_ProfileController --> n_ProfileService
  n_ProfileService --> n_ProfileRepository
```

## Flow · ProfileController

```mermaid
sequenceDiagram
  autonumber
  actor Client
  participant ProfileController
  participant ProfileService
  participant ProfileRepository
  Client->>ProfileController: POST /api/profile
  ProfileController->>ProfileService: create()
  ProfileService->>ProfileRepository: save()
  ProfileController-->>Client: response
  Client->>ProfileController: GET /api/profile/{id}
  ProfileController->>ProfileService: find()
  ProfileService->>ProfileRepository: load()
  ProfileController-->>Client: response
```

## L3 · Classes

### `com.acme.profile.api`

```mermaid
classDiagram
  class ProfileController {
    -ProfileService profileService
    +create(String) String
    +get(String) String
  }
```

### `com.acme.profile.domain`

```mermaid
classDiagram
  class Profile {
    <<entity>>
    -String id
    -String status
    -String createdBy
    -String updatedAt
  }
```

### `com.acme.profile.repo`

```mermaid
classDiagram
  class ProfileRepository {
    +save(String) String
    +load(String) String
  }
```

### `com.acme.profile.service`

```mermaid
classDiagram
  class ProfileService {
    -ProfileRepository profileRepository
    +create(String) String
    +find(String) String
  }
```

### `com.acme.profile`

```mermaid
classDiagram
  class ProfileApplication {
    +main(String[]) void
  }
```

## File map

- `profile-service/src/main/java/com/acme/profile/ProfileApplication.java:7` — class **ProfileApplication** (model)
- `profile-service/src/main/java/com/acme/profile/api/ProfileController.java:13` — class **ProfileController** (controller)
- `profile-service/src/main/java/com/acme/profile/domain/Profile.java:9` — class **Profile** (entity)
- `profile-service/src/main/java/com/acme/profile/repo/ProfileRepository.java:6` — class **ProfileRepository** (repository)
- `profile-service/src/main/java/com/acme/profile/service/ProfileService.java:7` — class **ProfileService** (service)
