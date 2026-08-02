# SCHEMATIC

One Python file. Point it at a workspace of services and libs. Get an
**architecture atlas**: an interactive app that answers the three questions
that actually cost you time on a big codebase.

- **Where does this feature go?** Type a feature description, get the owning
  service, the target packages, a concrete file plan, and a copy-paste brief
  for a coding agent.
- **What breaks if I change this?** Click any service, library, topic, or
  database and see the blast radius, including which API endpoints' flows
  pass through it.
- **How does this request actually work?** Pick any endpoint or Kafka topic
  and follow it end to end: controller → service → repository, Feign hops
  into other services, Kafka fan-out into every consumer, with file:line for
  each step.

```
python3 schematic.py /path/to/workspace          # writes <workspace>/_atlas/
open _atlas/index.html
```

Try the bundled demo: `python3 schematic.py example && open example/_atlas/index.html`

## The atlas app (`_atlas/index.html`)

Self-contained, zero dependencies, works fully offline. Five instruments:

| Tab | What it does |
|---|---|
| MAP | Tiered system map: services laid out by call order, Kafka topics as pills between producer and consumers, databases attached to their owners. Click anything for its card. |
| TRACE | End-to-end flow of any endpoint or topic across services, numbered on the map and listed with files. "Copy for agent" exports the trace. |
| IMPACT | Upstream callers, downstream dependencies, and affected entry points for any node. Works for libraries too (dependents + rebuild scope). |
| PLAN | The feature-placement engine. Also available headless: `schematic.py . --plan "customer limit alerts" --json` for coding agents. |
| DIAGRAMS | Every generated Mermaid diagram (C4 levels, per-service components, sequence flows, class diagrams) in one browser. |

Plus global search (`/`) across services, endpoints, topics, entities, and classes.

## Files emitted

| File | Purpose |
|---|---|
| `index.html` | The atlas app above |
| `ARCHITECTURE.md` | L0 context, L1 runtime links, L1 build deps as Mermaid-in-Markdown (renders on GitHub/VS Code) |
| `services/<name>.md` | Neighborhood, components, sequence flows, class-level LLD, file map |
| `graph.json` | The whole graph, machine-readable (`schematic/2`). Agents start here. |
| `AGENT_GUIDE.md` | Recipes for coding agents: symptom → file, spec → service + layer |

## What it understands

Maven/Gradle modules and internal jar deps; Spring `@RestController` routes,
`@FeignClient` calls resolved to target services and their endpoints,
`@KafkaListener` / `kafkaTemplate.send` joined by topic, `@Entity` tables,
`@Scheduled` jobs, datasource URLs (shared DBs detected); call chains traced
through method bodies, across REST hops and topic fan-out. Node projects get
shallow support (name, scripts, internal deps).

## What it is not

Regex-based static analysis, stdlib only, zero network, zero installs. It
misses reflection and dynamic wiring. It is a map for orientation and agent
navigation, not a compiler. Verify in code.

## Wiring into agents

Add to the repo's `CLAUDE.md` / Copilot instructions:

```
Before exploring, read _atlas/AGENT_GUIDE.md and _atlas/graph.json.
For feature placement run: python3 schematic.py . --plan "<spec words>" --json
Re-run `python3 schematic.py . ` after structural changes.
```

## Work-laptop notes

- No network calls, nothing to install beyond Python 3.8+. One auditable file.
- The atlas describes proprietary code: keep it internal, never paste it into
  external tools.
- Company policy still applies to running personal scripts. Ask if unsure.
