# SCHEMATIC

One Python file. Point it at a workspace of services and libs. Get an
architecture atlas from high abstraction down to LLD, readable by humans
and by coding agents.

```
python3 schematic.py /path/to/workspace
python3 schematic.py . --out docs/atlas --exclude legacy
```

Try the bundled demo:

```
python3 schematic.py example
open example/_atlas/index.html
```

## What it emits

| File | Level |
|---|---|
| `ARCHITECTURE.md` | L0 system context + L1 runtime links + L1 build dependencies |
| `services/<name>.md` | One-hop neighborhood, L2 component map, endpoint flows as sequence diagrams, L3 class diagrams, file map with line numbers |
| `graph.json` | The whole graph, machine-readable. Agents start here. |
| `AGENT_GUIDE.md` | Recipes: bug symptom → file, spec → owning service and layer |
| `index.html` | Explorer (interactive force-layout map: filter by edge type, click to focus, drag, zoom; zero dependencies, works offline) plus every mermaid diagram |

## Built to stay readable on big workspaces

- Runtime links (REST, events, DB) and build-time "uses" edges are separate
  diagrams. Mixing them is what turns big maps into spaghetti.
- Libraries used by 4+ projects are dropped from the build diagram and listed
  as text instead. Their edges carry no information.
- Every service page opens with a one-hop neighborhood diagram, which stays
  small no matter how large the workspace grows.
- The Explorer defaults to runtime edges only, hides isolated nodes, and
  collapses to a single service's neighborhood on click.

Diagrams are Mermaid inside Markdown, so they render in VS Code
(Mermaid preview extension), GitHub, GitLab, and Bitbucket.

## What it understands

- **Maven / Gradle**: modules, internal jar dependencies.
- **Spring**: `@RestController` endpoints with paths, `@FeignClient` calls
  (resolved to the target service via `spring.application.name`),
  `@KafkaListener` + `kafkaTemplate.send` (producer and consumer joined by
  topic), `@Entity` tables, `@Scheduled` jobs, datasource URLs.
- **Call flows**: controller → service → repository/client chains traced two
  levels deep from method bodies, including Kafka publishes.
- **Node projects**: name, scripts, internal package deps (shallow, on purpose).

## What it is not

Regex-based static analysis, stdlib only, zero network, zero installs.
It will miss reflection, dynamic wiring, and exotic code styles. It is a
map for orientation and agent navigation, not a compiler. Verify in code.

## Wiring it into agents

Add to the repo's `CLAUDE.md` / Copilot instructions:

```
Before exploring the codebase, read _atlas/AGENT_GUIDE.md and _atlas/graph.json.
Re-run `python3 schematic.py . --out _atlas` after structural changes.
```

## Work-laptop notes

- The script makes no network calls and needs nothing installed beyond
  Python 3.8+. It is one auditable file, which makes a security review easy.
- The generated atlas describes proprietary code. Keep it inside the same
  repo or internal wiki. Never paste it into external tools.
- Company policy still applies to running personal scripts. Ask if unsure.
