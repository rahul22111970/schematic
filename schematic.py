#!/usr/bin/env python3
"""
SCHEMATIC — turn a workspace of services and libs into an architecture atlas.

  python3 schematic.py /path/to/workspace            # writes <workspace>/_atlas/
  python3 schematic.py . --out docs/atlas
  python3 schematic.py . --exclude legacy --exclude sandbox

Output:
  _atlas/ARCHITECTURE.md   L0 system context + L1 container map (Mermaid)
  _atlas/services/<x>.md   L2 components + L3 class-level LLD per service
  _atlas/AGENT_GUIDE.md    how a coding agent should use the atlas
  _atlas/graph.json        machine-readable graph (agents read this first)
  _atlas/index.html        browser viewer for all diagrams

Stdlib only. No network. Regex-based static analysis: Maven/Gradle + Spring
(controllers, Feign, Kafka, JPA, config) with a generic fallback for Node
projects. Best effort by design — the atlas is a map, not a compiler.
"""

import argparse
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

SKIP_DIRS = {
    ".git", ".svn", ".hg", "node_modules", "target", "build", "dist", "out",
    ".idea", ".vscode", "__pycache__", ".next", ".gradle", ".mvn", "coverage",
    "venv", ".venv", "bin", "obj", "generated", "_atlas",
}
MAX_FILE_BYTES = 1_500_000

# ---------------------------------------------------------------- regexes

TYPE_RE = re.compile(
    r'((?:@[\w.]+(?:\((?:[^()]|\([^()]*\))*\))?\s*)*)'
    r'(?:public\s+|protected\s+|private\s+|final\s+|abstract\s+|sealed\s+|static\s+)*'
    r'\b(class|interface|enum|record)\s+(\w+)'
    r'(?:<[^>{;]*>)?'
    r'(?:\s*\(([^)]*)\))?'
    r'(?:\s+extends\s+([\w.<>,\s]+?))?'
    r'(?:\s+implements\s+([\w.<>,\s]+?))?'
    r'\s*\{', re.S)

FIELD_RE = re.compile(
    r'^\s*(?:private|protected|public)\s+(?:static\s+)?(?:final\s+)?'
    r'([\w.]+(?:<[^;={]*>)?(?:\[\])?)\s+(\w+)\s*(?:=[^;]*)?;', re.M)

METHOD_RE = re.compile(
    r'^[ \t]*((?:@[\w.]+(?:\((?:[^()]|\([^()]*\))*\))?\s*)*)'
    r'(?:public|protected|private)\s+(?:static\s+)?(?:final\s+)?(?:synchronized\s+)?'
    r'([\w.<>\[\],\s?]+?)\s+(\w+)\s*\(([^)]*)\)\s*(?:throws\s+[\w.,\s]+?)?\s*\{', re.M)

# interface / abstract signatures end with ';' and carry no visibility modifier
IFACE_METHOD_RE = re.compile(
    r'^[ \t]*((?:@[\w.]+(?:\((?:[^()]|\([^()]*\))*\))?\s*)*)'
    r'(?:public\s+|abstract\s+)*'
    r'([\w.<>\[\],\s?]+?)\s+(\w+)\s*\(([^)]*)\)\s*(?:throws\s+[\w.,\s]+?)?\s*;', re.M)

CONST_RE = re.compile(r'static\s+final\s+String\s+(\w+)\s*=\s*"([^"]+)"')
SEND_LITERAL_RE = re.compile(r'\.send\(\s*"([^"]+)"')
SEND_CONST_RE = re.compile(r'\.send\(\s*([A-Za-z_]\w*(?:\.[A-Z_][A-Z0-9_]*)?)\s*[,)]')
URL_LITERAL_RE = re.compile(r'https?://[\w.:-]+')


def line_of(text, idx):
    return text.count("\n", 0, idx) + 1


def brace_block(text, open_idx):
    depth = 0
    for i in range(open_idx, len(text)):
        c = text[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return text[open_idx + 1:i], i
    return text[open_idx + 1:], len(text)


def mapping_of(annos):
    m = re.search(r'@(\w*?)Mapping\b\s*(\((?:[^()]|\([^()]*\))*\))?', annos or "")
    if not m:
        return None
    verb = {"Get": "GET", "Post": "POST", "Put": "PUT", "Delete": "DELETE",
            "Patch": "PATCH"}.get(m.group(1), "ANY")
    path = ""
    if m.group(2):
        pm = re.search(r'"([^"]*)"', m.group(2))
        if pm:
            path = pm.group(1)
    return verb, path


def kafka_topics_of(annos, resolver):
    m = re.search(r'@KafkaListener\s*\((?:[^()]|\([^()]*\))*\)', annos or "")
    if not m:
        return []
    blob = m.group(0)
    tm = re.search(r'topics\s*=\s*(\{[^}]*\}|"[^"]*"|[\w.]+)', blob)
    if not tm:
        return []
    raw = tm.group(1)
    topics = re.findall(r'"([^"]+)"', raw)
    if not topics:
        topics = [raw.strip()]
    return [resolver(t) for t in topics]


def role_of(annos, extends):
    annos = annos or ""
    ext = extends or ""
    if "@RestController" in annos or re.search(r'@Controller\b', annos):
        return "controller"
    if "@ControllerAdvice" in annos or "@RestControllerAdvice" in annos:
        return "advice"
    if "@FeignClient" in annos:
        return "client"
    if "@Service" in annos:
        return "service"
    if "@Repository" in annos or re.search(
            r'(Jpa|Crud|PagingAndSorting|Mongo|Cassandra|Elasticsearch|Reactive\w*)Repository', ext):
        return "repository"
    if "@Entity" in annos or "@Document" in annos:
        return "entity"
    if "@Configuration" in annos or "@ConfigurationProperties" in annos:
        return "config"
    if "@Component" in annos:
        return "component"
    return "model"


# ---------------------------------------------------------------- build files

def _children(el):
    return {c.tag.split("}")[-1]: c for c in el}


def _child_text(el, name):
    for c in el:
        if c.tag.split("}")[-1] == name:
            return (c.text or "").strip()
    return ""


def parse_pom(path):
    try:
        root = ET.parse(path).getroot()
    except Exception:
        return None
    group = _child_text(root, "groupId")
    parent = _children(root).get("parent")
    if not group and parent is not None:
        group = _child_text(parent, "groupId")
    info = {
        "build": "maven",
        "groupId": group,
        "artifactId": _child_text(root, "artifactId") or path.parent.name,
        "packaging": _child_text(root, "packaging") or "jar",
        "deps": [],
    }
    for deps_el in root:
        if deps_el.tag.split("}")[-1] != "dependencies":
            continue
        for dep in deps_el:
            g, a = _child_text(dep, "groupId"), _child_text(dep, "artifactId")
            if g and a:
                info["deps"].append((g, a))
    return info


def parse_gradle(path):
    try:
        text = path.read_text(errors="replace")
    except Exception:
        return None
    deps = []
    for m in re.finditer(r"project\s*\(\s*['\"]:?([\w-]+)['\"]\s*\)", text):
        deps.append(("__project__", m.group(1)))
    for m in re.finditer(r"(?:implementation|api|compileOnly|runtimeOnly)\s*\(?['\"]([\w.-]+):([\w.-]+):", text):
        deps.append((m.group(1), m.group(2)))
    return {"build": "gradle", "groupId": "", "artifactId": path.parent.name,
            "packaging": "jar", "deps": deps}


def parse_package_json(path):
    try:
        data = json.loads(path.read_text(errors="replace"))
    except Exception:
        return None
    deps = {}
    for key in ("dependencies", "devDependencies"):
        deps.update(data.get(key) or {})
    return {"build": "npm", "name": data.get("name") or path.parent.name,
            "deps": sorted(deps), "scripts": data.get("scripts") or {}}


# ---------------------------------------------------------------- config files

def flatten_yaml(text):
    flat, stack = {}, []
    for raw in text.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#") or raw.strip() == "---":
            continue
        m = re.match(r'^(\s*)([\w.\[\]$-]+)\s*:\s*(.*)$', raw)
        if not m:
            continue
        indent, key, value = len(m.group(1)), m.group(2), m.group(3).strip()
        while stack and stack[-1][0] >= indent:
            stack.pop()
        stack.append((indent, key))
        if value and not value.startswith("#"):
            flat[".".join(k for _, k in stack)] = value.strip("'\"")
    return flat


def parse_properties(text):
    flat = {}
    for raw in text.splitlines():
        raw = raw.strip()
        if not raw or raw.startswith(("#", "!")):
            continue
        if "=" in raw:
            k, v = raw.split("=", 1)
            flat[k.strip()] = v.strip()
    return flat


def load_config(project_dir):
    flat = {}
    for sub in ("src/main/resources", "src/main/resources/config", "config", "."):
        d = project_dir / sub
        if not d.is_dir():
            continue
        for f in sorted(d.iterdir()):
            if not f.is_file():
                continue
            if re.match(r'application[\w-]*\.(yml|yaml)$', f.name):
                flat.update(flatten_yaml(f.read_text(errors="replace")))
            elif re.match(r'application[\w-]*\.properties$', f.name):
                flat.update(parse_properties(f.read_text(errors="replace")))
        if flat:
            break
    return flat


# ---------------------------------------------------------------- java model

def parse_java(path, rel, text):
    pkg = ""
    pm = re.search(r'^\s*package\s+([\w.]+)\s*;', text, re.M)
    if pm:
        pkg = pm.group(1)
    classes = []
    for tm in TYPE_RE.finditer(text):
        annos, kind, name = tm.group(1) or "", tm.group(2), tm.group(3)
        body, _ = brace_block(text, tm.end() - 1)
        cls = {
            "name": name, "kind": kind, "package": pkg, "file": rel,
            "line": line_of(text, tm.start(2)),
            "annotations": re.findall(r'@[\w.]+', annos),
            "anno_blob": annos,
            "extends": (tm.group(5) or "").strip(),
            "implements": (tm.group(6) or "").strip(),
            "fields": [], "methods": [], "_bodies": {},
        }
        cls["role"] = role_of(annos, cls["extends"])
        for fm in FIELD_RE.finditer(body):
            cls["fields"].append({"type": fm.group(1).strip(), "name": fm.group(2)})
        if kind == "record" and tm.group(4):
            for comp in tm.group(4).split(","):
                bits = comp.strip().rsplit(" ", 1)
                if len(bits) == 2:
                    cls["fields"].append({"type": bits[0].strip(), "name": bits[1]})
        for mm in METHOD_RE.finditer(body):
            mannos, ret, mname, params = mm.group(1) or "", mm.group(2).strip(), mm.group(3), mm.group(4)
            if mname == name or ret in ("new", "return", "else"):
                continue
            mbody, _ = brace_block(body, mm.end() - 1)
            cls["methods"].append({
                "name": mname, "returns": ret,
                "params": re.sub(r'\s+', ' ', params.strip()),
                "line": cls["line"] + line_of(body, mm.start(3)) - 1,
                "anno_blob": mannos,
            })
            cls["_bodies"][mname] = mbody
        if kind == "interface":
            for mm in IFACE_METHOD_RE.finditer(body):
                mannos, ret, mname = mm.group(1) or "", mm.group(2).strip(), mm.group(3)
                if mname == name or ret.split()[-1] in ("new", "return", "import", "package"):
                    continue
                if any(m["name"] == mname for m in cls["methods"]):
                    continue
                cls["methods"].append({
                    "name": mname, "returns": ret,
                    "params": re.sub(r'\s+', ' ', mm.group(4).strip()),
                    "line": cls["line"] + line_of(body, mm.start(3)) - 1,
                    "anno_blob": mannos,
                })
        classes.append(cls)
    return classes


# ---------------------------------------------------------------- projects

class Project:
    def __init__(self, name, path, kind, build):
        self.name, self.path, self.kind, self.build = name, path, kind, build
        self.language = "java" if build in ("maven", "gradle") else "node"
        self.group_id = ""
        self.raw_deps = []
        self.internal_deps = []
        self.scripts = {}
        self.classes = []
        self.config = {}
        self.app_name = ""
        self.port = ""
        self.endpoints = []
        self.consumes = []
        self.produces = []
        self.clients = []
        self.entities = []
        self.scheduled = []
        self.constants = {}
        self.url_literals = set()
        self.class_index = {}
        self.call_map = {}


def discover(root, excludes):
    markers = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames
                       if d not in SKIP_DIRS and not d.startswith(".") and d not in excludes]
        p = Path(dirpath)
        if "pom.xml" in filenames:
            markers[p] = "maven"
        elif "build.gradle" in filenames or "build.gradle.kts" in filenames:
            markers[p] = "gradle"
        elif "package.json" in filenames and p != root:
            markers[p] = "npm"
    java_dirs = [p for p, b in markers.items()
                 if b in ("maven", "gradle") and (p / "src").is_dir()]
    projects = []
    for p, build in sorted(markers.items()):
        if build == "npm" and any(p != j and j in p.parents for j in java_dirs):
            continue
        projects.append((p, build))
    return projects


def owned_java_files(project_dir, all_project_dirs):
    nested = [d for d in all_project_dirs if d != project_dir and project_dir in d.parents]
    for dirpath, dirnames, filenames in os.walk(project_dir):
        dp = Path(dirpath)
        dirnames[:] = [d for d in dirnames
                       if d not in SKIP_DIRS and not d.startswith(".")
                       and dp / d not in nested]
        if "src/test/" in str(dp) + "/" or dp.name == "test":
            continue
        for f in filenames:
            if f.endswith(".java"):
                yield dp / f


def analyze(root, excludes):
    root = root.resolve()
    found = discover(root, excludes)
    all_dirs = [p for p, _ in found]
    projects, files_parsed = [], 0

    for pdir, build in found:
        if build == "maven":
            info = parse_pom(pdir / "pom.xml")
            if not info:
                continue
            if info["packaging"] == "pom":
                has_own_src = (pdir / "src" / "main" / "java").is_dir()
                if not has_own_src:
                    continue
            proj = Project(info["artifactId"], pdir, "lib", "maven")
            proj.group_id = info["groupId"]
            proj.raw_deps = info["deps"]
        elif build == "gradle":
            gfile = pdir / "build.gradle"
            if not gfile.exists():
                gfile = pdir / "build.gradle.kts"
            info = parse_gradle(gfile)
            if not info:
                continue
            proj = Project(info["artifactId"], pdir, "lib", "gradle")
            proj.raw_deps = info["deps"]
        else:
            info = parse_package_json(pdir / "package.json")
            if not info:
                continue
            proj = Project(info["name"], pdir, "node", "npm")
            proj.raw_deps = info["deps"]
            proj.scripts = info["scripts"]
            projects.append(proj)
            continue

        proj.config = load_config(pdir)
        proj.app_name = proj.config.get("spring.application.name", "")
        proj.port = proj.config.get("server.port", "")

        for jf in owned_java_files(pdir, all_dirs):
            try:
                if jf.stat().st_size > MAX_FILE_BYTES:
                    continue
                text = jf.read_text(errors="replace")
            except OSError:
                continue
            files_parsed += 1
            rel = str(jf.relative_to(root))
            proj.constants.update(CONST_RE.findall(text))
            for u in URL_LITERAL_RE.findall(text):
                proj.url_literals.add(u)
            for topic in SEND_LITERAL_RE.findall(text):
                proj.produces.append({"topic": topic, "file": rel})
            for const in SEND_CONST_RE.findall(text):
                key = const.split(".")[-1]
                if key in proj.constants:
                    proj.produces.append({"topic": proj.constants[key], "file": rel})
            proj.classes.extend(parse_java(jf, rel, text))

        if any("@SpringBootApplication" in c["annotations"] or c["role"] == "controller"
               for c in proj.classes):
            proj.kind = "service"
        projects.append(proj)

    for proj in projects:
        if proj.language != "java":
            continue
        proj.class_index = {c["name"]: c for c in proj.classes}

        def resolve_value(v):
            v = v.strip()
            m = re.match(r'\$\{([^}:]+)(?::([^}]*))?\}', v)
            if m:
                return proj.config.get(m.group(1), m.group(2) or v)
            key = v.split(".")[-1]
            return proj.constants.get(key, v)

        for cls in proj.classes:
            field_types = {}
            for f in cls["fields"]:
                base = re.findall(r'\w+', f["type"])
                target = next((b for b in base if b in proj.class_index and b != cls["name"]), None)
                if target:
                    field_types[f["name"]] = target
            cls["depends_on"] = sorted(set(field_types.values()))
            calls = {}
            for mname, body in cls["_bodies"].items():
                found_calls = []
                if field_types:
                    pat = re.compile(r'\b(' + "|".join(map(re.escape, field_types)) + r')\.(\w+)\s*\(')
                    for fname, callee in pat.findall(body):
                        found_calls.append((field_types[fname], callee))
                for t in SEND_LITERAL_RE.findall(body):
                    found_calls.append(("__kafka__", t))
                calls[mname] = found_calls
            proj.call_map[cls["name"]] = calls

        for cls in proj.classes:
            if cls["role"] == "controller":
                base = mapping_of(cls["anno_blob"])
                base_path = base[1] if base else ""
                for m in cls["methods"]:
                    mp = mapping_of(m["anno_blob"])
                    if not mp or "Mapping" not in m["anno_blob"]:
                        continue
                    proj.endpoints.append({
                        "http": mp[0], "path": (base_path + mp[1]) or "/",
                        "handler": f'{cls["name"]}.{m["name"]}',
                        "file": cls["file"], "line": m["line"],
                        "flow": trace_flow(proj, cls["name"], m["name"]),
                    })
            if cls["role"] == "client":
                fm = re.search(r'@FeignClient\s*\((?:[^()]|\([^()]*\))*\)', cls["anno_blob"])
                name = url = ""
                if fm:
                    blob = fm.group(0)
                    nm = re.search(r'(?:name|value)\s*=\s*"([^"]*)"', blob) or \
                         re.search(r'\(\s*"([^"]*)"', blob)
                    if nm:
                        name = resolve_value(nm.group(1))
                    um = re.search(r'url\s*=\s*"([^"]*)"', blob)
                    if um:
                        url = resolve_value(um.group(1))
                methods = []
                for m in cls["methods"]:
                    if "Mapping" not in m["anno_blob"]:
                        continue
                    mp = mapping_of(m["anno_blob"])
                    if not mp:
                        continue
                    methods.append({"name": m["name"], "http": mp[0], "path": mp[1]})
                proj.clients.append({"class": cls["name"], "name": name, "url": url,
                                     "file": cls["file"], "methods": methods})
            if cls["role"] == "entity":
                tbl = re.search(r'@Table\s*\(\s*name\s*=\s*"([^"]*)"', cls["anno_blob"])
                proj.entities.append({"class": cls["name"],
                                      "table": tbl.group(1) if tbl else cls["name"].lower(),
                                      "file": cls["file"]})
            for m in cls["methods"]:
                for topic in kafka_topics_of(m["anno_blob"], resolve_value):
                    proj.consumes.append({"topic": topic,
                                          "handler": f'{cls["name"]}.{m["name"]}',
                                          "file": cls["file"],
                                          "flow": trace_flow(proj, cls["name"], m["name"])})
                sch = re.search(r'@Scheduled\s*\(([^)]*)\)', m["anno_blob"])
                if sch:
                    proj.scheduled.append({"handler": f'{cls["name"]}.{m["name"]}',
                                           "spec": sch.group(1).strip(), "file": cls["file"]})
        dedup = {(p["topic"], p["file"]): p for p in proj.produces}
        proj.produces = list(dedup.values())

    link_internal_deps(projects)
    return projects, files_parsed


def trace_flow(proj, cls_name, method_name, depth=0):
    if depth > 2:
        return []
    steps = []
    for target, callee in proj.call_map.get(cls_name, {}).get(method_name, []):
        if target == "__kafka__":
            steps.append(f"publish «{callee}»")
            continue
        role = proj.class_index.get(target, {}).get("role", "")
        if role in ("service", "component", "repository", "client"):
            step = f"{target}.{callee}"
            if step not in steps:
                steps.append(step)
                if role in ("service", "component"):
                    for sub in trace_flow(proj, target, callee, depth + 1):
                        if sub not in steps:
                            steps.append(sub)
    return steps


def link_internal_deps(projects):
    by_artifact = {p.name: p for p in projects}
    by_app_name = {p.app_name: p for p in projects if p.app_name}
    for proj in projects:
        names = set()
        for dep in proj.raw_deps:
            if proj.build == "npm":
                if dep in by_artifact and dep != proj.name:
                    names.add(dep)
            else:
                g, a = dep
                if a in by_artifact and a != proj.name:
                    target = by_artifact[a]
                    if g == "__project__" or not target.group_id or g == target.group_id:
                        names.add(a)
        proj.internal_deps = sorted(names)
    return by_artifact, by_app_name


# ---------------------------------------------------------------- linking

def build_edges(projects):
    edges, externals = [], {}
    by_artifact = {p.name: p for p in projects}
    by_app_name = {p.app_name: p for p in projects if p.app_name}
    by_port = {p.port: p for p in projects if p.port}
    consumers = defaultdict(list)
    for p in projects:
        for c in p.consumes:
            consumers[c["topic"]].append(p.name)

    def ext(kind, name):
        key = f"{kind}:{name}"
        externals[key] = {"id": key, "kind": kind, "name": name}
        return key

    for p in projects:
        for dep in p.internal_deps:
            kind = "jar" if by_artifact[dep].language == "java" else "pkg"
            edges.append({"from": p.name, "to": dep, "kind": kind, "label": "uses"})

        for cl in p.clients:
            target = by_app_name.get(cl["name"]) or by_artifact.get(cl["name"])
            if not target and cl["url"]:
                pm = re.search(r'localhost:(\d+)|127\.0\.0\.1:(\d+)', cl["url"])
                if pm:
                    target = by_port.get(pm.group(1) or pm.group(2))
            if target:
                edges.append({"from": p.name, "to": target.name, "kind": "rest",
                              "label": f'REST ({cl["class"]})'})
            else:
                label = cl["name"] or cl["url"] or cl["class"]
                edges.append({"from": p.name, "to": ext("api", label), "kind": "rest",
                              "label": f'REST ({cl["class"]})'})

        seen_topics = set()
        for pr in p.produces:
            t = pr["topic"]
            if t in seen_topics:
                continue
            seen_topics.add(t)
            targets = [c for c in consumers.get(t, []) if c != p.name]
            if targets:
                for c in targets:
                    edges.append({"from": p.name, "to": c, "kind": "event", "label": t})
            else:
                edges.append({"from": p.name, "to": ext("broker", "Kafka"), "kind": "event",
                              "label": t})
        for c in p.consumes:
            if not any(c["topic"] == pr["topic"] for q in projects for pr in q.produces
                       if q.name != p.name):
                edges.append({"from": ext("broker", "Kafka"), "to": p.name, "kind": "event",
                              "label": c["topic"]})

        ds = p.config.get("spring.datasource.url") or p.config.get("spring.data.mongodb.uri", "")
        if ds:
            dm = re.match(r'jdbc:(\w+):.*?(?://([^/;?]+))?[/;]([\w-]+)', ds)
            if dm:
                dbname = f'{dm.group(1)}: {dm.group(3)}'
            elif ds.startswith("mongodb"):
                dbname = "mongodb: " + ds.rstrip("/").rsplit("/", 1)[-1].split("?")[0]
            else:
                dbname = ds[:40]
            edges.append({"from": p.name, "to": ext("db", dbname), "kind": "db",
                          "label": "reads/writes"})

    uniq, seen = [], set()
    for e in edges:
        key = (e["from"], e["to"], e["kind"], e["label"])
        if key not in seen:
            seen.add(key)
            uniq.append(e)
    return uniq, list(externals.values())


# ---------------------------------------------------------------- mermaid

def mid(s):
    return "n_" + re.sub(r'\W+', "_", s)


def esc(s):
    return str(s).replace('"', "'").replace("<", "~").replace(">", "~")


def mermaid_context(projects, edges, externals):
    lines = ["flowchart LR", '  client([User / Upstream])']
    services = [p for p in projects if p.kind == "service"]
    lines.append("  subgraph platform [Platform]")
    for p in services:
        lines.append(f'    {mid(p.name)}["{esc(p.name)}"]')
    lines.append("  end")
    for x in externals:
        shape = '[("{}")]' if x["kind"] == "db" else '{{{{"{}"}}}}' if x["kind"] == "broker" else '(["{}"])'
        lines.append(f'  {mid(x["id"])}{shape.format(esc(x["name"]))}')
    svc_names = {p.name for p in services}
    if services:
        lines.append(f'  client --> {mid(services[0].name)}')
    seen = set()
    for e in edges:
        if e["kind"] in ("jar", "pkg"):
            continue
        f = mid(e["from"]) if e["from"] in svc_names else mid(e["from"])
        t = mid(e["to"]) if e["to"] in svc_names else mid(e["to"])
        if e["from"] not in svc_names and not e["from"].startswith(("db:", "broker:", "api:")):
            continue
        arrow = "-.->" if e["kind"] == "event" else "-->"
        key = (f, t, e["kind"])
        if key in seen:
            continue
        seen.add(key)
        lines.append(f'  {f} {arrow} {t}')
    return "\n".join(lines)


def mermaid_containers(projects, edges):
    """L1 runtime view: services and frontends with REST/event links only.
    Build-time 'uses' edges live in mermaid_build — mixing them in is what
    turns big workspaces into spaghetti."""
    lines = ["flowchart LR"]
    services = [p for p in projects if p.kind == "service"]
    nodes = [p for p in projects if p.kind == "node"]
    lines.append("  subgraph services [Services]")
    for p in services:
        port = f'<br/>:{p.port}' if p.port else ""
        lines.append(f'    {mid(p.name)}["{esc(p.name)}{port}"]')
    lines.append("  end")
    if nodes:
        lines.append("  subgraph web [Node / frontend]")
        for p in nodes:
            lines.append(f'    {mid(p.name)}(["{esc(p.name)}"])')
        lines.append("  end")
    known = {p.name for p in projects}
    drawn = False
    for e in edges:
        if e["from"] not in known or e["to"] not in known:
            continue
        if e["kind"] == "event":
            lines.append(f'  {mid(e["from"])} -.->|"{esc(e["label"])}"| {mid(e["to"])}')
            drawn = True
        elif e["kind"] == "rest":
            lines.append(f'  {mid(e["from"])} -->|"{esc(e["label"])}"| {mid(e["to"])}')
            drawn = True
    if not drawn:
        lines.append('  hint["no REST or event links detected between projects"]')
    return "\n".join(lines)


UBIQ_THRESHOLD = 4


def mermaid_build(projects, edges):
    """Build-dependency view. Libraries used by >= UBIQ_THRESHOLD projects are
    dropped from the diagram (their edges are pure clutter) and returned as a
    (lib, dependent-count) list to print as text instead."""
    uses = [e for e in edges if e["kind"] in ("jar", "pkg")]
    if not uses:
        return "", []
    dependents = defaultdict(set)
    for e in uses:
        dependents[e["to"]].add(e["from"])
    ubiquitous = sorted(t for t, d in dependents.items() if len(d) >= UBIQ_THRESHOLD)
    shown = [e for e in uses if e["to"] not in ubiquitous]
    kinds = {p.name: p.kind for p in projects}
    lines = ["flowchart LR"]
    names = sorted({n for e in shown for n in (e["from"], e["to"])})
    for n in names:
        shape = '[/"{}"/]' if kinds.get(n) == "lib" else '["{}"]'
        lines.append(f'  {mid(n)}{shape.format(esc(n))}')
    for e in shown:
        lines.append(f'  {mid(e["from"])} --> {mid(e["to"])}')
    if not shown:
        lines.append('  hint["every library link is ubiquitous - see the list below"]')
    return "\n".join(lines), [(t, len(dependents[t])) for t in ubiquitous]


def mermaid_neighborhood(proj, projects, edges, externals, cap=25):
    """One service, one hop. Always readable no matter how big the workspace."""
    kinds = {p.name: p.kind for p in projects}
    ext_names = {x["id"]: x["name"] for x in externals}
    mine = [e for e in edges if e["from"] == proj.name or e["to"] == proj.name]
    if not mine:
        return ""
    truncated = len(mine) - cap
    mine = mine[:cap]
    lines = ["flowchart LR", f'  {mid(proj.name)}["{esc(proj.name)}"]:::focus']
    seen = {proj.name}
    for e in mine:
        for n in (e["from"], e["to"]):
            if n in seen:
                continue
            seen.add(n)
            if n in ext_names:
                lines.append(f'  {mid(n)}(["{esc(ext_names[n])}"])')
            elif kinds.get(n) == "lib":
                lines.append(f'  {mid(n)}[/"{esc(n)}"/]')
            else:
                lines.append(f'  {mid(n)}["{esc(n)}"]')
    for e in mine:
        arrow = "-.->" if e["kind"] == "event" else "-->"
        lines.append(f'  {mid(e["from"])} {arrow}|"{esc(e["label"])}"| {mid(e["to"])}')
    if truncated > 0:
        lines.append(f'  more["...{truncated} more links - see Explorer"]')
    lines.append("  classDef focus stroke-width:3px,font-weight:bold")
    return "\n".join(lines)


LAYERS = [("Web", ("controller", "advice")), ("Application", ("service", "component")),
          ("Persistence", ("repository", "entity")), ("Integration", ("client",)),
          ("Config", ("config",))]


def mermaid_components(proj, cap=40):
    shown, lines = set(), ["flowchart TB"]
    for label, roles in LAYERS:
        members = [c for c in proj.classes if c["role"] in roles][:cap]
        if not members:
            continue
        lines.append(f'  subgraph {mid(proj.name + label)} [{label}]')
        for c in members:
            if len(shown) >= cap:
                break
            shown.add(c["name"])
            lines.append(f'    {mid(c["name"])}["{esc(c["name"])}"]')
        lines.append("  end")
    count = 0
    for c in proj.classes:
        if c["name"] not in shown:
            continue
        for dep in c.get("depends_on", []):
            if dep in shown and count < 120:
                lines.append(f'  {mid(c["name"])} --> {mid(dep)}')
                count += 1
    total = sum(1 for c in proj.classes if c["role"] != "model")
    if total > cap:
        lines.append(f'  note["...{total - cap} more classes truncated"]')
    return "\n".join(lines) if len(lines) > 1 else ""


def mermaid_classes(proj, package, classes, member_cap=12):
    lines = ["classDiagram"]
    names = {c["name"] for c in classes}
    for c in classes:
        lines.append(f'  class {c["name"]} {{')
        if c["kind"] == "interface":
            lines.append("    <<interface>>")
        elif c["role"] in ("entity", "config"):
            lines.append(f'    <<{c["role"]}>>')
        for f in c["fields"][:member_cap]:
            lines.append(f'    -{esc(f["type"])} {f["name"]}')
        for m in c["methods"][:member_cap]:
            clean = re.sub(r'@\w+(?:\([^)]*\))?\s*', '', m["params"])
            ptypes = ",".join(x.strip().split(" ")[0] for x in clean.split(",") if x.strip())
            lines.append(f'    +{m["name"]}({esc(ptypes)}) {esc(m["returns"])}')
        extra = max(0, len(c["fields"]) - member_cap) + max(0, len(c["methods"]) - member_cap)
        if extra:
            lines.append(f'    +...{extra}_more()')
        lines.append("  }")
        for dep in c.get("depends_on", []):
            if dep in names:
                lines.append(f'  {c["name"]} --> {dep}')
        for parent in re.findall(r'\w+', c["extends"]):
            if parent in names:
                lines.append(f'  {parent} <|-- {c["name"]}')
        for iface in re.findall(r'\w+', c["implements"]):
            if iface in names:
                lines.append(f'  {iface} <|.. {c["name"]}')
    return "\n".join(lines)


def mermaid_sequence(proj, controller):
    eps = [e for e in proj.endpoints if e["handler"].startswith(controller + ".")][:8]
    if not eps or not any(e["flow"] for e in eps):
        return ""
    participants = [controller]
    for e in eps:
        for step in e["flow"]:
            actor = step.split(".")[0]
            if not step.startswith("publish") and actor not in participants:
                participants.append(actor)
    lines = ["sequenceDiagram", "  autonumber", "  actor Client"]
    for p in participants:
        lines.append(f"  participant {p}")
    if any(step.startswith("publish") for e in eps for step in e["flow"]):
        lines.append("  participant Kafka")
    roles = {c["name"]: c["role"] for c in proj.classes}
    for e in eps:
        lines.append(f'  Client->>{controller}: {e["http"]} {e["path"]}')
        caller = controller
        for step in e["flow"]:
            if step.startswith("publish"):
                lines.append(f'  {caller}-->>Kafka: {esc(step)}')
                continue
            actor, meth = step.split(".", 1)
            lines.append(f'  {caller}->>{actor}: {meth}()')
            if roles.get(actor) in ("service", "component"):
                caller = actor
        lines.append(f'  {controller}-->>Client: response')
    return "\n".join(lines)


# ---------------------------------------------------------------- emit

def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def slug(name):
    return re.sub(r'[^\w-]+', "-", name).strip("-").lower()


def emit(root, out, projects, edges, externals, files_parsed):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    diagrams = []
    services = [p for p in projects if p.kind == "service"]

    ctx = mermaid_context(projects, edges, externals)
    cont = mermaid_containers(projects, edges)
    build, ubiq = mermaid_build(projects, edges)
    diagrams.append(("System", "L0 · System context", ctx))
    diagrams.append(("System", "L1 · Runtime links", cont))
    if build:
        diagrams.append(("System", "L1 · Build dependencies", build))

    md = [f"# Architecture Atlas", "",
          f"Generated {now} by SCHEMATIC from `{root}`. "
          f"{len(projects)} projects, {files_parsed} Java files parsed.",
          "", "Levels: **L0** system context → **L1** containers → "
          "**L2** components (per service page) → **L3** classes (per service page). "
          "Interactive map: open [index.html](index.html) (Explorer). "
          "Machine-readable twin: [graph.json](graph.json). "
          "Agents: read [AGENT_GUIDE.md](AGENT_GUIDE.md) first.", "",
          "## L0 · System context", "", "```mermaid", ctx, "```", "",
          "## L1 · Runtime links", "",
          "REST and event traffic only. Build-time library use is below.", "",
          "```mermaid", cont, "```", ""]
    if build:
        md += ["## L1 · Build dependencies", "", "```mermaid", build, "```", ""]
    if ubiq:
        md += ["Ubiquitous libraries (edges hidden for readability):", ""]
        for lib, count in ubiq:
            md.append(f"- **{lib}** · used by {count} projects")
        md.append("")
    md += ["## Projects", "",
          "| Project | Kind | Port | Endpoints | Consumes | Produces | Detail |",
          "|---|---|---|---|---|---|---|"]
    for p in projects:
        link = f"[{slug(p.name)}.md](services/{slug(p.name)}.md)" if p.language == "java" else "—"
        md.append(f"| {p.name} | {p.kind} | {p.port or '—'} | {len(p.endpoints)} "
                  f"| {len(p.consumes)} | {len(p.produces)} | {link} |")
    if externals:
        md += ["", "## External systems", "", "| System | Kind |", "|---|---|"]
        for x in externals:
            md.append(f"| {x['name']} | {x['kind']} |")
    write(out / "ARCHITECTURE.md", "\n".join(md) + "\n")

    for p in projects:
        if p.language != "java":
            continue
        s = [f"# {p.name}", "",
             f"| | |", "|---|---|",
             f"| Kind | {p.kind} ({p.build}) |",
             f"| Path | `{p.path.relative_to(root) if p.path != root else '.'}` |"]
        if p.app_name:
            s.append(f"| App name | `{p.app_name}` |")
        if p.port:
            s.append(f"| Port | {p.port} |")
        if p.internal_deps:
            s.append(f"| Uses | {', '.join(p.internal_deps)} |")
        s.append("")

        if p.endpoints:
            s += ["## API", "", "| Method | Path | Handler | Flow | Source |", "|---|---|---|---|---|"]
            for e in p.endpoints:
                flow = " → ".join(e["flow"]) or "—"
                s.append(f"| {e['http']} | `{e['path']}` | {e['handler']} | {flow} "
                         f"| [{Path(e['file']).name}:{e['line']}]({rel_link(out, root, e['file'], e['line'])}) |")
            s.append("")
        if p.consumes or p.produces:
            s += ["## Events", ""]
            for c in p.consumes:
                s.append(f"- consumes `{c['topic']}` → {c['handler']} ({Path(c['file']).name})")
            for pr in p.produces:
                s.append(f"- produces `{pr['topic']}` ({Path(pr['file']).name})")
            s.append("")
        if p.clients:
            s += ["## Outbound clients", ""]
            for cl in p.clients:
                s.append(f"- {cl['class']} → `{cl['name'] or cl['url']}`")
            s.append("")
        if p.entities:
            s += ["## Entities", "", "| Class | Table |", "|---|---|"]
            for en in p.entities:
                s.append(f"| {en['class']} | `{en['table']}` |")
            s.append("")
        if p.scheduled:
            s += ["## Scheduled jobs", ""]
            for j in p.scheduled:
                s.append(f"- {j['handler']} (`{j['spec']}`)")
            s.append("")

        nb = mermaid_neighborhood(p, projects, edges, externals)
        if nb:
            s += ["## Neighborhood", "", "```mermaid", nb, "```", ""]
            diagrams.append((p.name, f"{p.name} · neighborhood", nb))

        comp = mermaid_components(p)
        if comp:
            s += ["## L2 · Components", "", "```mermaid", comp, "```", ""]
            diagrams.append((p.name, f"{p.name} · L2 components", comp))

        controllers = [c["name"] for c in p.classes if c["role"] == "controller"][:3]
        for ctrl in controllers:
            seq = mermaid_sequence(p, ctrl)
            if seq:
                s += [f"## Flow · {ctrl}", "", "```mermaid", seq, "```", ""]
                diagrams.append((p.name, f"{p.name} · {ctrl} flow", seq))

        by_pkg = defaultdict(list)
        for c in p.classes:
            by_pkg[c["package"]].append(c)
        pkgs = sorted(by_pkg, key=lambda k: (-sum(1 for c in by_pkg[k] if c["role"] != "model"), k))[:6]
        if pkgs:
            s += ["## L3 · Classes", ""]
            for pkg in pkgs:
                classes = by_pkg[pkg][:25]
                cd = mermaid_classes(p, pkg, classes)
                s += [f"### `{pkg or '(default)'}`", "", "```mermaid", cd, "```", ""]
                diagrams.append((p.name, f"{p.name} · {pkg.split('.')[-1] or 'classes'}", cd))
            if len(by_pkg) > 6:
                s.append(f"_{len(by_pkg) - 6} more package(s) omitted — see graph.json for all._")
                s.append("")

        s += ["## File map", ""]
        for c in sorted(p.classes, key=lambda c: (c["file"], c["line"])):
            s.append(f"- `{c['file']}:{c['line']}` — {c['kind']} **{c['name']}** ({c['role']})")
        write(out / "services" / f"{slug(p.name)}.md", "\n".join(s) + "\n")

    graph = {
        "schema": "schematic/2",
        "generated": now,
        "root": str(root),
        "projects": [{
            "name": p.name, "path": str(p.path.relative_to(root) if p.path != root else "."),
            "kind": p.kind, "build": p.build, "language": p.language,
            "app_name": p.app_name, "port": p.port,
            "internal_deps": p.internal_deps,
            "endpoints": p.endpoints, "consumes": p.consumes, "produces": p.produces,
            "clients": p.clients, "entities": p.entities, "scheduled": p.scheduled,
            "scripts": p.scripts,
            "classes": [{k: c[k] for k in
                         ("name", "kind", "package", "role", "file", "line",
                          "annotations", "extends", "implements", "fields")} |
                        {"methods": [{k: m[k] for k in ("name", "returns", "params", "line")}
                                     for m in c["methods"]],
                         "depends_on": c.get("depends_on", [])}
                        for c in p.classes],
        } for p in projects],
        "edges": edges,
        "externals": externals,
    }
    write(out / "graph.json", json.dumps(graph, indent=1))

    guide = f"""# Agent guide

This atlas was generated by SCHEMATIC on {now}. Regenerate after structural
changes: `python3 schematic.py {root} --out {out}`.

## Read order
1. `graph.json` — full machine-readable graph. Load it before grepping.
2. `ARCHITECTURE.md` — system + container view.
3. `services/<name>.md` — components, flows, classes, file map.

## Locating code for a bug
- Symptom names an HTTP path or verb → search `projects[].endpoints[]` on
  `path`/`http`; `handler` + `file` + `line` give the entry point, `flow`
  gives the call chain to walk.
- Symptom names a Kafka topic or async behavior → `projects[].consumes[]` and
  `produces[]`; the consumer's `handler` is where processing starts.
- Symptom names a table or domain object → `projects[].entities[]`, then the
  repository classes in the same service (`classes[].role == "repository"`).
- Cross-service symptom → `edges[]` (kinds: rest, event, jar, db) shows which
  services talk and how.

## Adding a feature from a spec
0. Fastest path: run `python3 schematic.py {root} --plan "<feature words>" --json`
   — it scores owning-service candidates and emits a concrete file plan
   (packages, naming patterns, suggested paths). Humans get the same thing
   in index.html under PLAN.
1. Match spec nouns to `entities` and `endpoints` to pick the owning service.
2. Open that service's md page; follow its existing layering (Web →
   Application → Persistence) — put new code in the same layers.
3. `classes[].depends_on` shows the injection graph; wire new components the
   same way the neighbors are wired.
4. If the spec crosses services, check `edges[]` for the existing REST/event
   channel before inventing a new one.

## Caveats
- Static, regex-based analysis. Reflection, dynamic dispatch, and
  config-driven wiring may be missing. Trust it as a map, verify in code.
- Line numbers drift as files change; re-run the tool to refresh.
"""
    write(out / "AGENT_GUIDE.md", guide)

    graph_min = {
        "schema": "schematic/2",
        "generated": now,
        "root": str(root),
        "projects": [{
            "name": p.name, "kind": p.kind, "build": p.build, "language": p.language,
            "app_name": p.app_name, "port": p.port,
            "path": str(p.path.relative_to(root) if p.path != root else "."),
            "internal_deps": p.internal_deps,
            "endpoints": p.endpoints, "consumes": p.consumes, "produces": p.produces,
            "clients": p.clients, "entities": p.entities, "scheduled": p.scheduled,
            "classes": [{"name": c["name"], "kind": c["kind"], "package": c["package"],
                         "role": c["role"], "file": c["file"], "line": c["line"],
                         "depends_on": c.get("depends_on", [])}
                        for c in p.classes],
        } for p in projects],
        "edges": edges,
        "externals": externals,
    }
    emit_html(out, diagrams, now, root, graph_min)


def rel_link(out, root, rel_file, line):
    try:
        up = os.path.relpath(root, out / "services")
    except ValueError:
        up = "../.."
    return f"{up}/{rel_file}#L{line}"


def emit_html(out, diagrams, now, root, graph_min):
    data = json.dumps([{"g": g, "t": t, "c": c} for g, t, c in diagrams])
    gdata = json.dumps(graph_min)
    html = r"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Architecture Atlas</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
:root{--bg:#0e1114;--panel:#161b20;--panel2:#1b2127;--ink:#d7dde4;--dim:#7b8794;--faint:#4a5560;
--acc:#e8a13c;--blue:#6aa9ff;--green:#57c99b;--purple:#b48ce8;--red:#e06c60;--line:#262c33}
*{box-sizing:border-box;margin:0;padding:0}
html,body{height:100%}
body{font:13px/1.5 ui-monospace,Menlo,Consolas,monospace;background:var(--bg);color:var(--ink);
display:flex;flex-direction:column;overflow:hidden}
/* top bar */
#bar{display:flex;align-items:center;gap:18px;padding:10px 16px;border-bottom:1px solid var(--line);flex-shrink:0}
#brand{font-size:13px;letter-spacing:.22em;color:var(--acc);font-weight:bold;white-space:nowrap}
#brand small{display:block;letter-spacing:.04em;color:var(--dim);font-size:10px;font-weight:normal}
#tabs{display:flex;gap:4px}
#tabs button{background:none;border:1px solid transparent;color:var(--dim);font:inherit;font-size:12px;
letter-spacing:.12em;padding:5px 14px;border-radius:6px;cursor:pointer}
#tabs button.on{color:var(--acc);border-color:var(--line);background:var(--panel)}
#tabs button:hover{color:var(--ink)}
#sbox{margin-left:auto;position:relative}
#search{width:340px;padding:6px 10px;background:var(--panel);border:1px solid var(--line);border-radius:6px;
color:var(--ink);font:inherit;font-size:12px}
#search:focus{outline:none;border-color:var(--acc)}
#sres{position:absolute;top:34px;right:0;width:420px;max-height:400px;overflow:auto;background:var(--panel2);
border:1px solid var(--line);border-radius:8px;display:none;z-index:50;box-shadow:0 10px 30px #0009}
#sres div{padding:6px 12px;cursor:pointer;display:flex;gap:8px;align-items:baseline}
#sres div:hover{background:var(--panel)}
#sres .k{font-size:10px;color:var(--dim);width:64px;flex-shrink:0;text-align:right}
/* body */
#main{display:flex;flex:1;min-height:0}
#stage{flex:1;position:relative;min-width:0}
#map{width:100%;height:100%;display:block;touch-action:none;cursor:grab;
background-image:radial-gradient(circle,#1c2229 1px,transparent 1px);background-size:26px 26px}
#legend{position:absolute;left:14px;bottom:12px;display:flex;gap:14px;font-size:11px;color:var(--dim);
background:#0e1114cc;padding:6px 12px;border-radius:6px;border:1px solid var(--line)}
.lg{display:flex;align-items:center;gap:5px}
.sw{width:14px;height:3px;border-radius:2px}
.swd{width:10px;height:10px;border-radius:50%}
#hud{position:absolute;left:14px;top:12px;font-size:11px;color:var(--dim);background:#0e1114cc;
padding:6px 12px;border-radius:6px;border:1px solid var(--line);max-width:60%}
#hud b{color:var(--ink)}
/* drawer */
#drawer{width:400px;flex-shrink:0;border-left:1px solid var(--line);overflow-y:auto;padding:16px;background:var(--panel)}
#drawer h3{font-size:13px;color:var(--acc);margin-bottom:2px;letter-spacing:.04em}
#drawer h4{font-size:11px;color:var(--dim);text-transform:uppercase;letter-spacing:.12em;margin:16px 0 6px}
#drawer .sub{font-size:11px;color:var(--dim);margin-bottom:10px}
.chips{display:flex;gap:6px;flex-wrap:wrap;margin:8px 0}
.chip{font-size:10.5px;padding:2px 8px;border-radius:10px;border:1px solid var(--line);color:var(--dim);background:var(--bg)}
.chip.amber{color:var(--acc);border-color:#e8a13c44}
.chip.blue{color:var(--blue);border-color:#6aa9ff44}
.chip.green{color:var(--green);border-color:#57c99b44}
.chip.red{color:var(--red);border-color:#e06c6044}
.row{padding:6px 8px;border-radius:6px;font-size:12px;cursor:pointer;display:flex;gap:8px;align-items:baseline}
.row:hover{background:var(--panel2)}
.row .m{color:var(--acc);width:44px;flex-shrink:0;font-size:10.5px}
.row .dim{color:var(--dim);font-size:11px}
.file{font-size:10.5px;color:var(--faint);word-break:break-all;cursor:pointer}
.file:hover{color:var(--dim)}
.step{display:flex;gap:10px;padding:7px 0;border-bottom:1px solid #1d232a}
.step .n{width:22px;height:22px;border-radius:50%;background:var(--panel2);border:1px solid var(--line);
flex-shrink:0;display:flex;align-items:center;justify-content:center;font-size:10px;color:var(--dim)}
.step.entry .n{border-color:var(--acc);color:var(--acc)}
.step.publish .n{border-color:var(--blue);color:var(--blue)}
.step.consume .n{border-color:var(--blue);color:var(--blue)}
.step .t{font-size:12px}
.step .svc{font-size:10px;color:var(--dim);letter-spacing:.06em}
textarea{width:100%;background:var(--bg);border:1px solid var(--line);border-radius:6px;color:var(--ink);
font:inherit;font-size:12px;padding:8px;resize:vertical;min-height:64px}
textarea:focus{outline:none;border-color:var(--acc)}
button.act{background:var(--acc);color:#14100a;border:none;border-radius:6px;padding:7px 14px;font:inherit;
font-size:12px;font-weight:bold;cursor:pointer;margin-top:8px}
button.ghost{background:none;border:1px solid var(--line);color:var(--dim);border-radius:6px;padding:5px 12px;
font:inherit;font-size:11px;cursor:pointer;margin-top:8px}
button.ghost:hover{color:var(--ink);border-color:var(--dim)}
.score{font-size:11px;color:var(--dim)}
.cand{border:1px solid var(--line);border-radius:8px;padding:10px 12px;margin:8px 0;cursor:pointer}
.cand:hover{border-color:var(--acc)}
.cand.win{border-color:var(--acc)}
.cand b{color:var(--acc)}
.plan-file{font-size:11px;padding:4px 8px;background:var(--bg);border-radius:4px;margin:3px 0;word-break:break-all}
.plan-file b{color:var(--green);font-weight:normal}
.note{font-size:11px;color:var(--dim);padding:8px 10px;border:1px dashed var(--line);border-radius:6px;margin:8px 0}
/* map svg */
.nodeS rect{fill:var(--panel2);stroke:var(--line);stroke-width:1.2;rx:8}
.nodeS text.nm{fill:var(--ink);font-size:13px;font-weight:bold}
.nodeS text.pt{fill:var(--dim);font-size:10.5px}
.nodeS.sel rect{stroke:#fff;stroke-width:1.8}
.nodeS.hot rect{stroke:var(--acc);stroke-width:1.8}
.nodeS.up rect{stroke:var(--red);stroke-width:1.6}
.nodeS.down rect{stroke:var(--acc);stroke-width:1.6}
.nodeS.dimd,.edgeP.dimd,.nodeT.dimd,.sat.dimd{opacity:.3}
.nodeT rect{fill:#131a24;stroke:var(--blue);stroke-dasharray:4 3;stroke-width:1;rx:11}
.nodeT text{fill:var(--blue);font-size:10px}
.nodeT.hot rect{stroke-width:2;stroke-dasharray:none}
.sat ellipse,.sat rect{fill:#12181c;stroke:var(--green);stroke-width:1;opacity:.9}
.sat.api rect{stroke:var(--red)}
.sat text{fill:var(--dim);font-size:9.5px}
.edgeP{fill:none;stroke-width:1.4}
.edgeP.rest{stroke:var(--acc);opacity:.55}
.edgeP.event{stroke:var(--blue);stroke-dasharray:6 4;opacity:.55}
.edgeP.db{stroke:var(--green);opacity:.4}
.edgeP.api{stroke:var(--red);opacity:.4}
.edgeP.hot{opacity:1;stroke-width:2.2;animation:dashflow .7s linear infinite}
@keyframes dashflow{to{stroke-dashoffset:-20}}
.badge{fill:var(--acc);font-size:11px;font-weight:bold}
svg.lowzoom .nodeS text.nm{font-size:16px}
svg.lowzoom .nodeS text.pt{display:none}
svg.lowzoom .sat text{display:none}
svg.lowzoom .nodeT text{font-size:13px}
#dia{display:none;flex:1;min-width:0;padding:18px;overflow:auto}
#dia select{background:var(--panel);color:var(--ink);border:1px solid var(--line);border-radius:6px;
padding:6px 10px;font:inherit;margin-bottom:14px;max-width:100%}
#diaview{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:16px;overflow:auto}
pre.fallback{white-space:pre-wrap;font-size:11.5px;color:var(--dim)}
::-webkit-scrollbar{width:8px;height:8px}::-webkit-scrollbar-thumb{background:#2a323b;border-radius:4px}
</style></head><body>
<div id="bar">
  <div id="brand">SCHEMATIC<small id="meta"></small></div>
  <div id="tabs">
    <button data-m="map" class="on">MAP</button>
    <button data-m="trace">TRACE</button>
    <button data-m="impact">IMPACT</button>
    <button data-m="plan">PLAN</button>
    <button data-m="dia">DIAGRAMS</button>
  </div>
  <div id="sbox"><input id="search" placeholder="search services, endpoints, topics, classes…  ( / )">
  <div id="sres"></div></div>
</div>
<div id="main">
  <div id="stage">
    <svg id="map"></svg>
    <div id="hud"></div>
    <div id="legend">
      <span class="lg"><span class="swd" style="background:var(--acc)"></span>service</span>
      <span class="lg"><span class="swd" style="background:var(--blue)"></span>topic</span>
      <span class="lg"><span class="swd" style="background:var(--green)"></span>database</span>
      <span class="lg"><span class="sw" style="background:var(--acc)"></span>REST</span>
      <span class="lg"><span class="sw" style="background:var(--blue)"></span>event</span>
    </div>
  </div>
  <div id="dia"></div>
  <div id="drawer"></div>
</div>
<script>
window.__GRAPH__=@@GRAPH@@;
window.__DIAGRAMS__=@@DIAGRAMS@@;
</script>
<script>
'use strict';
const G=window.__GRAPH__||{projects:[],edges:[],externals:[]};
const DIA=window.__DIAGRAMS__||[];
const P=G.projects||[];
const services=P.filter(p=>p.kind==='service');
const fronts=P.filter(p=>p.kind==='node');
const libs=P.filter(p=>p.kind==='lib');
const byName={},byApp={};
P.forEach(p=>{byName[p.name]=p;if(p.app_name)byApp[p.app_name]=p;
p._cls={};(p.classes||[]).forEach(c=>p._cls[c.name]=c);});
const topics={};
function topicRec(t){if(!topics[t])topics[t]={name:t,producers:[],consumers:[]};return topics[t]}
P.forEach(p=>{(p.produces||[]).forEach(pr=>{const r=topicRec(pr.topic);if(!r.producers.includes(p.name))r.producers.push(p.name)});
(p.consumes||[]).forEach(c=>{const r=topicRec(c.topic);if(!r.consumers.includes(p.name))r.consumers.push(p.name)});});
const externals={};(G.externals||[]).forEach(x=>externals[x.id]=x);

/* ---------- graph model for map: services + fronts + topics; externals as satellites ---------- */
const NODES={};  // id -> {id,type,label,w,h,x,y,layer,ord,sats:[]}
const EDGES=[];  // {f,t,kind,key}
services.concat(fronts).forEach(p=>{NODES[p.name]={id:p.name,type:p.kind==='node'?'front':'svc',
label:p.name,w:168,h:44,sats:[]}});
Object.values(topics).forEach(t=>{NODES['topic:'+t.name]={id:'topic:'+t.name,type:'topic',label:t.name,
w:Math.max(90,t.name.length*6.6+26),h:24,sats:[]}});
(G.edges||[]).forEach(e=>{
  if(e.kind==='rest'&&NODES[e.from]&&NODES[e.to])EDGES.push({f:e.from,t:e.to,kind:'rest',label:e.label});
  if(e.kind==='rest'&&NODES[e.from]&&externals[e.to])NODES[e.from].sats.push({id:e.to,type:'api',label:externals[e.to].name});
  if(e.kind==='db'&&NODES[e.from]&&externals[e.to])NODES[e.from].sats.push({id:e.to,type:'db',label:externals[e.to].name});
});
Object.values(topics).forEach(t=>{
  t.producers.forEach(p=>{if(NODES[p])EDGES.push({f:p,t:'topic:'+t.name,kind:'event',label:t.name})});
  t.consumers.forEach(c=>{if(NODES[c])EDGES.push({f:'topic:'+t.name,t:c,kind:'event',label:t.name})});
});
EDGES.forEach(e=>e.key=e.f+'→'+e.t);

/* ---------- layered layout (sugiyama-lite) ---------- */
function computeLayout(){
  const ids=Object.keys(NODES);
  const out={},inn={};ids.forEach(i=>{out[i]=[];inn[i]=[]});
  const acyc=[];
  const state={},back=new Set();
  function dfs(u){state[u]=1;
    EDGES.filter(e=>e.f===u).forEach(e=>{
      if(state[e.t]===1)back.add(e.key);
      else if(!state[e.t])dfs(e.t);});
    state[u]=2;}
  ids.forEach(i=>{if(!state[i])dfs(i)});
  EDGES.forEach(e=>{if(!back.has(e.key)){out[e.f].push(e.t);inn[e.t].push(e.f);acyc.push(e)}});
  const layer={};ids.forEach(i=>layer[i]=0);
  const indeg={};ids.forEach(i=>indeg[i]=inn[i].length);
  const q=ids.filter(i=>indeg[i]===0);
  while(q.length){const u=q.shift();
    out[u].forEach(v=>{layer[v]=Math.max(layer[v],layer[u]+1);if(--indeg[v]===0)q.push(v)});}
  const cols={};ids.forEach(i=>{(cols[layer[i]]=cols[layer[i]]||[]).push(i)});
  const L=Object.keys(cols).map(Number).sort((a,b)=>a-b);
  L.forEach(l=>cols[l].sort());
  for(let s=0;s<4;s++){
    const dir=s%2===0?L:[...L].reverse();
    dir.forEach(l=>{
      const ref=n=>{const nb=s%2===0?inn[n]:out[n];if(!nb.length)return NODES[n]._bc||0;
        return nb.reduce((a,m)=>a+(NODES[m]._bc||0),0)/nb.length};
      cols[l].forEach((n,i)=>NODES[n]._bc=NODES[n]._bc===undefined?i:NODES[n]._bc);
      cols[l].sort((a,b)=>ref(a)-ref(b));
      cols[l].forEach((n,i)=>NODES[n]._bc=i);});}
  const XGAP=205,PADX=90,PADY=50,HTARGET=680;
  let maxH=0;
  L.forEach(l=>{
    const col=cols[l],k=col.length;
    const need=col.reduce((a,id)=>a+NODES[id].h+42+NODES[id].sats.length*30,0);
    const H=Math.max(HTARGET,need);
    const step=H/k;
    col.forEach((id,i)=>{const n=NODES[id];n.layer=l;
      n.x=PADX+l*XGAP;
      n.y=PADY+step*(i+0.5)-n.h/2+((k===1&&l%2===1)?44:0);});
    maxH=Math.max(maxH,PADY+H);});
  return {w:PADX*2+(L[L.length-1]||0)*XGAP+220,h:maxH+PADY};
}

/* ---------- svg render ---------- */
const SVGNS='http://www.w3.org/2000/svg';
const svg=document.getElementById('map');
let world=null,vt={x:20,y:10,s:1};
function el(t,attrs,parent){const e=document.createElementNS(SVGNS,t);
for(const k in attrs)e.setAttribute(k,attrs[k]);if(parent)parent.appendChild(e);return e}
const topicLane={};Object.keys(topics).sort().forEach((t,i)=>topicLane[t]=i);
function edgePath(e){
  const a=NODES[e.f],b=NODES[e.t];
  const lane=e.kind==='event'?((topicLane[e.label]||0)%4-1.5)*26:0;
  const x1=a.x+a.w,y1=a.y+a.h/2,x2=b.x,y2=b.y+b.h/2;
  if(x2>x1){const dx=Math.max(40,(x2-x1)/2);
    return 'M'+x1+' '+y1+' C'+(x1+dx)+' '+(y1+lane)+' '+(x2-dx)+' '+(y2+lane)+' '+x2+' '+y2;}
  const y=Math.max(y1,y2)+70;
  return 'M'+(a.x+a.w/2)+' '+(a.y+a.h)+' C'+(a.x+a.w/2)+' '+y+' '+(b.x+b.w/2)+' '+y+' '+(b.x+b.w/2)+' '+(b.y+b.h);}
function drawMap(){
  svg.innerHTML='';
  const defs=el('defs',{},svg);
  [['ah','var(--acc)'],['ahb','var(--blue)']].forEach(([id,c])=>{
    const m=el('marker',{id:id,viewBox:'0 0 10 10',refX:9,refY:5,markerWidth:7,markerHeight:7,orient:'auto-start-reverse'},defs);
    el('path',{d:'M0 0L10 5L0 10z',fill:c==='var(--acc)'?'#e8a13c':'#6aa9ff'},m);});
  world=el('g',{},svg);
  EDGES.forEach(e=>{
    const p=el('path',{d:edgePath(e),class:'edgeP '+e.kind,'data-key':e.key,
      'marker-end':e.kind==='rest'?'url(#ah)':'url(#ahb)'},world);
    el('title',{},p).textContent=e.f+' → '+e.t+(e.label?' · '+e.label:'');
    e._el=p;});
  Object.values(NODES).forEach(n=>{
    const g=el('g',{class:n.type==='topic'?'nodeT':'nodeS','data-id':n.id,
      transform:'translate('+n.x+' '+n.y+')'},world);
    g.style.cursor='pointer';
    el('rect',{width:n.w,height:n.h,rx:n.type==='topic'?12:8},g);
    if(n.type==='topic'){el('text',{x:n.w/2,y:16,'text-anchor':'middle'},g).textContent=n.label;}
    else{const p=byName[n.id];
      el('text',{x:12,y:19,class:'nm'},g).textContent=n.label;
      el('text',{x:12,y:34,class:'pt'},g).textContent=
        (p&&p.port?':'+p.port+'  ':'')+((p&&p.endpoints&&p.endpoints.length)?p.endpoints.length+' api':'')+
        ((p&&p.consumes&&p.consumes.length)?'  '+p.consumes.length+' sub':'');}
    n._el=g;
    n.sats.forEach((s,i)=>{
      const sy=n.y+n.h+12+i*30;
      const sg=el('g',{class:'sat'+(s.type==='api'?' api':''),'data-sat':s.id},world);
      if(s.type==='db'){el('ellipse',{cx:n.x+50,cy:sy+10,rx:48,ry:10},sg);}
      else{el('rect',{x:n.x+6,y:sy,width:96,height:20,rx:10},sg);}
      el('text',{x:n.x+50,y:sy+13,'text-anchor':'middle'},sg).textContent=
        s.label.length>17?s.label.slice(0,16)+'…':s.label;
      el('path',{d:'M'+(n.x+50)+' '+(n.y+n.h)+' L'+(n.x+50)+' '+sy,class:'edgeP '+(s.type==='api'?'api':'db')},world);
      s._el=sg;});
  });
  applyView();
}
function applyView(){if(world)world.setAttribute('transform','translate('+vt.x+' '+vt.y+') scale('+vt.s+')');svg.classList.toggle('lowzoom',vt.s<0.75)}
/* pan/zoom */
let panP=null,downAt=null,movedFar=false;
svg.addEventListener('pointerdown',ev=>{panP=[ev.clientX,ev.clientY];downAt=[ev.clientX,ev.clientY];movedFar=false;
svg.setPointerCapture(ev.pointerId);svg.style.cursor='grabbing'});
svg.addEventListener('pointermove',ev=>{if(!panP)return;
vt.x+=ev.clientX-panP[0];vt.y+=ev.clientY-panP[1];panP=[ev.clientX,ev.clientY];
if(downAt&&Math.hypot(ev.clientX-downAt[0],ev.clientY-downAt[1])>5)movedFar=true;applyView()});
svg.addEventListener('pointerup',ev=>{svg.style.cursor='grab';panP=null;
if(movedFar)return;
const g=ev.target.closest('[data-id]'),s=ev.target.closest('[data-sat]');
if(g)nodeClick(g.getAttribute('data-id'));
else if(s)nodeClick(s.getAttribute('data-sat'));
else if(MODE==='map'){select=null;clearHot();overviewCard();}});
svg.addEventListener('wheel',ev=>{ev.preventDefault();
const s0=vt.s;vt.s=Math.min(2.5,Math.max(0.25,vt.s*(ev.deltaY<0?1.1:0.9)));
const r=svg.getBoundingClientRect(),cx=ev.clientX-r.left,cy=ev.clientY-r.top;
vt.x=cx-(cx-vt.x)*vt.s/s0;vt.y=cy-(cy-vt.y)*vt.s/s0;applyView()},{passive:false});

/* ---------- highlight ---------- */
function clearHot(){
  Object.values(NODES).forEach(n=>{if(n._el)n._el.setAttribute('class',
    (n.type==='topic'?'nodeT':'nodeS'));n.sats.forEach(s=>{if(s._el)s._el.setAttribute('class','sat'+(s.type==='api'?' api':''))})});
  EDGES.forEach(e=>{if(e._el)e._el.setAttribute('class','edgeP '+e.kind)});
  world&&world.querySelectorAll('.tbadge').forEach(b=>b.remove());
}
function setHot(nodeCls,edgeKeys,dimRest){
  clearHot();
  Object.values(NODES).forEach(n=>{
    const cls=nodeCls[n.id];
    const base=n.type==='topic'?'nodeT':'nodeS';
    if(cls)n._el.setAttribute('class',base+' '+cls);
    else if(dimRest){n._el.setAttribute('class',base+' dimd');
      n.sats.forEach(s=>s._el&&s._el.setAttribute('class','sat dimd'))}});
  EDGES.forEach(e=>{
    if(edgeKeys[e.key])e._el.setAttribute('class','edgeP '+e.kind+' hot');
    else if(dimRest)e._el.setAttribute('class','edgeP '+e.kind+' dimd')});
}

/* ---------- trace engine ---------- */
function resolveClient(p,cls){const cl=(p.clients||[]).find(x=>x.class===cls);
  if(!cl)return null;return {cl,target:byApp[cl.name]||byName[cl.name]||null}}
function stitch(svcName,ep){
  const steps=[],visited=new Set(),pathNodes=[svcName],pathEdges=[];
  steps.push({type:'entry',svc:svcName,txt:ep.http+' '+ep.path,sub:ep.handler,file:ep.file,line:ep.line});
  walk(svcName,ep.flow||[],0);
  function walk(svc,flow,depth){
    if(depth>6)return;const p=byName[svc];if(!p)return;
    (flow||[]).forEach(st=>{
      const pm=st.match(/publish\s*«([^»]+)»/)||st.match(/publish\s+(.+)/);
      if(pm){const topic=pm[1];
        steps.push({type:'publish',svc:svc,txt:'publish '+topic});
        pathNodes.push('topic:'+topic);pathEdges.push(svc+'→topic:'+topic);
        (topicRec(topic).consumers||[]).forEach(cn=>{
          const key=cn+'#'+topic;if(visited.has(key))return;visited.add(key);
          const cp=byName[cn];const ce=cp&&(cp.consumes||[]).find(c=>c.topic===topic);
          steps.push({type:'consume',svc:cn,txt:(ce&&ce.handler)||'listener',file:ce&&ce.file});
          pathNodes.push(cn);pathEdges.push('topic:'+topic+'→'+cn);
          if(ce&&ce.flow)walk(cn,ce.flow,depth+1);});
        return;}
      const dot=st.indexOf('.');if(dot<0)return;
      const cls=st.slice(0,dot),meth=st.slice(dot+1);
      const c=p._cls[cls];
      steps.push({type:'call',svc:svc,txt:st,file:c&&c.file,line:c&&c.line,role:c&&c.role});
      if(c&&c.role==='client'){
        const r=resolveClient(p,cls);
        if(r&&r.target){
          pathNodes.push(r.target.name);pathEdges.push(svc+'→'+r.target.name);
          const m=(r.cl.methods||[]).find(mm=>mm.name===meth);
          const ep2=m&&(r.target.endpoints||[]).find(e2=>e2.path===m.path&&(e2.http===m.http||m.http==='ANY'||e2.http==='ANY'));
          const key=r.target.name+'#'+(m?m.http+m.path:meth);
          if(ep2&&!visited.has(key)){visited.add(key);
            steps.push({type:'entry',svc:r.target.name,txt:ep2.http+' '+ep2.path,sub:ep2.handler,file:ep2.file,line:ep2.line});
            walk(r.target.name,ep2.flow||[],depth+1);}}}
    });}
  return {steps,pathNodes,pathEdges};
}
function traceTopic(topic){
  const steps=[],pathNodes=['topic:'+topic],pathEdges=[];
  const visited=new Set();
  steps.push({type:'publish',svc:'',txt:'topic '+topic});
  (topicRec(topic).producers||[]).forEach(pn=>{pathNodes.push(pn);pathEdges.push(pn+'→topic:'+topic);
    steps.push({type:'call',svc:pn,txt:'produces'});});
  (topicRec(topic).consumers||[]).forEach(cn=>{
    const cp=byName[cn];const ce=cp&&(cp.consumes||[]).find(c=>c.topic===topic);
    pathNodes.push(cn);pathEdges.push('topic:'+topic+'→'+cn);
    steps.push({type:'consume',svc:cn,txt:(ce&&ce.handler)||'listener',file:ce&&ce.file});
    if(ce&&ce.flow){const st=stitchFlowOnly(cn,ce.flow,visited);
      steps.push(...st.steps);st.pathNodes.forEach(x=>pathNodes.push(x));st.pathEdges.forEach(x=>pathEdges.push(x));}});
  return {steps,pathNodes,pathEdges};
}
function stitchFlowOnly(svc,flow,visited){
  const fake={http:'',path:'',handler:'',flow:flow,file:'',line:0};
  const r=stitch(svc,fake);r.steps.shift();return r;
}
function showTrace(res,titleTxt){
  const nc={},ek={};
  res.pathNodes.forEach(n=>{if(NODES[n])nc[n]='hot'});
  res.pathEdges.forEach(k=>ek[k]=1);
  setHot(nc,ek,true);
  let i=0;const seenB={};
  res.pathNodes.forEach(n=>{const nd=NODES[n];if(!nd)return;i++;
    const dup=seenB[n]||0;seenB[n]=dup+1;
    const bx=nd.x+nd.w-4-dup*24,by=nd.y-6;
    const g=el('g',{class:'tbadge'},world);
    el('circle',{cx:bx,cy:by,r:10,fill:'#0e1114',stroke:'#e8a13c','stroke-width':1.5},g);
    el('text',{x:bx,y:by+3.5,'text-anchor':'middle',class:'badge'},g).textContent=i;});
  const d=document.getElementById('drawer');
  let h='<h3>'+escapeH(titleTxt)+'</h3><div class="sub">'+res.steps.length+' steps · '+
    new Set(res.steps.map(s=>s.svc).filter(Boolean)).size+' services</div>';
  h+='<button class="ghost" onclick="copyTrace()">copy for agent</button><div style="margin-top:10px">';
  res.steps.forEach((s,idx)=>{
    h+='<div class="step '+s.type+'"><div class="n">'+(idx+1)+'</div><div>'+
      '<div class="svc">'+escapeH(s.svc||'')+(s.type==='publish'?' ⇢ kafka':'')+(s.type==='consume'?' ⇠ kafka':'')+'</div>'+
      '<div class="t">'+escapeH(s.txt)+(s.sub?' <span class="dim">'+escapeH(s.sub)+'</span>':'')+'</div>'+
      (s.file?'<div class="file" title="'+escapeH(s.file)+'" data-f="'+escapeH(s.file)+(s.line?':'+s.line:'')+'" onclick="copyTxt(this.dataset.f)">'+escapeH(shortPath(s.file))+(s.line?':'+s.line:'')+'</div>':'')+
      '</div></div>';});
  h+='</div>';
  d.innerHTML=h;
  window._lastTrace={res,titleTxt};
}
function copyTrace(){
  const t=window._lastTrace;if(!t)return;
  let out='TRACE: '+t.titleTxt+'\n';
  t.res.steps.forEach((s,i)=>{out+=(i+1)+'. ['+(s.svc||'-')+'] '+s.txt+(s.file?'  ('+s.file+(s.line?':'+s.line:'')+')':'')+'\n'});
  copyTxt(out);
}
function copyTxt(t){try{navigator.clipboard.writeText(t)}catch(e){}}
function shortPath(f){const p=String(f||'').split('/');return p.length>2?'…/'+p.slice(-2).join('/'):f}

/* ---------- impact ---------- */
function fullAdj(){
  const out={},inn={};
  function add(f,t){(out[f]=out[f]||[]).push(t);(inn[t]=inn[t]||[]).push(f)}
  (G.edges||[]).forEach(e=>{
    if(e.kind==='rest'||e.kind==='db')add(e.from,e.to);
    if(e.kind==='jar'||e.kind==='pkg')add(e.from,e.to);});
  Object.values(topics).forEach(t=>{
    t.producers.forEach(p=>add(p,'topic:'+t.name));
    t.consumers.forEach(c=>add('topic:'+t.name,c));});
  return {out,inn};
}
function bfs(adj,start){const seen=new Set([start]),q=[start],order=[];
  while(q.length){const u=q.shift();(adj[u]||[]).forEach(v=>{if(!seen.has(v)){seen.add(v);order.push(v);q.push(v)}})}
  return order}
function runImpact(id){
  const {out,inn}=fullAdj();
  const down=bfs(out,id),up=bfs(inn,id);
  const nc={};nc[id]='sel';
  down.forEach(n=>{if(NODES[n]&&!nc[n])nc[n]='down'});
  up.forEach(n=>{if(NODES[n]&&!nc[n])nc[n]='up'});
  const ek={};
  EDGES.forEach(e=>{if(nc[e.f]&&nc[e.t])ek[e.key]=1});
  setHot(nc,ek,true);
  const affected=[];
  services.forEach(s=>(s.endpoints||[]).forEach(ep=>{
    const r=stitch(s.name,ep);
    if(r.pathNodes.includes(id)||(byName[id]===undefined&&r.steps.some(st=>st.file&&st.file.startsWith(id))))
      affected.push({svc:s.name,ep})}));
  const isLib=byName[id]&&byName[id].kind==='lib';
  const libDeps=isLib?P.filter(p=>(p.internal_deps||[]).includes(id)).map(p=>p.name):[];
  const d=document.getElementById('drawer');
  const name=externals[id]?externals[id].name:id;
  let h='<h3>Impact · '+escapeH(name)+'</h3>'+
    '<div class="sub">what could break if this changes</div>';
  if(isLib){h+='<h4>Dependents ('+libDeps.length+')</h4>'+
    libDeps.map(x=>'<div class="row" onclick="nodeClick(\''+esq(x)+'\')">'+escapeH(x)+'</div>').join('');
    const upSvcs=new Set(libDeps);
    h+='<div class="note">A change here rebuilds every dependent. Endpoints served by dependents: '+
      services.filter(s=>upSvcs.has(s.name)).reduce((a,s)=>a+(s.endpoints||[]).length,0)+'</div>';}
  else{
  h+='<h4>Upstream · calls into this ('+up.filter(n=>NODES[n]).length+')</h4><div class="chips">'+
    (up.filter(n=>NODES[n]).map(n=>'<span class="chip red">'+escapeH(n.replace('topic:','⚡'))+'</span>').join('')||'<span class="chip">none</span>')+'</div>';
  h+='<h4>Downstream · this depends on ('+down.length+')</h4><div class="chips">'+
    (down.map(n=>'<span class="chip amber">'+escapeH((externals[n]?externals[n].name:n).replace('topic:','⚡'))+'</span>').join('')||'<span class="chip">none</span>')+'</div>';
  h+='<h4>Entry points whose flow touches this ('+affected.length+')</h4>';
  affected.slice(0,30).forEach(a=>{h+='<div class="row" data-tr="'+esq(a.svc)+'|'+esq(a.ep.http)+'|'+esq(a.ep.path)+'">'+
    '<span class="m">'+a.ep.http+'</span><span>'+escapeH(a.ep.path)+'</span><span class="dim">'+escapeH(a.svc)+'</span></div>'});
  if(affected.length>30)h+='<div class="sub">…'+(affected.length-30)+' more</div>';
  }
  d.innerHTML=h;
  d.querySelectorAll('[data-tr]').forEach(r=>r.onclick=()=>{const[s,m,pt]=r.getAttribute('data-tr').split('|');
    setMode('trace');traceEndpointByKey(s,m,pt)});
}

/* ---------- planner ---------- */
const STOP=new Set(['a','an','the','for','to','of','in','on','new','add','feature','support','with','and','or','api','service']);
function planScore(q){
  const tokens=q.toLowerCase().split(/[^a-z0-9]+/).filter(t=>t&&!STOP.has(t));
  const ranked=services.map(p=>{
    let score=0;const ev=[];
    tokens.forEach(t=>{
      (p.entities||[]).forEach(en=>{if(en.class.toLowerCase().includes(t)||String(en.table).toLowerCase().includes(t)){score+=30;ev.push('entity:'+en.class)}});
      let epPts=0;(p.endpoints||[]).forEach(e=>{if((e.path+' '+e.handler).toLowerCase().includes(t)&&epPts<40){score+=20;epPts+=20;ev.push('endpoint:'+e.http+' '+e.path)}});
      const tps=[...(p.produces||[]).map(x=>x.topic),...(p.consumes||[]).map(x=>x.topic)];
      if(tps.some(x=>x.includes(t))){score+=20;ev.push('topic:'+tps.find(x=>x.includes(t)))}
      if(p.name.includes(t)){score+=25;ev.push('name:'+p.name)}
      let clPts=0;(p.classes||[]).forEach(c=>{if(c.name.toLowerCase().includes(t)&&clPts<16){score+=8;clPts+=8;ev.push('class:'+c.name)}});
      if((p.classes||[]).some(c=>(c.package||'').split('.').includes(t))){score+=10;ev.push('package:'+t)}
    });
    return {p,score,ev:[...new Set(ev)],tokens};
  }).filter(r=>r.score>0).sort((a,b)=>b.score-a.score||a.p.name.localeCompare(b.p.name));
  return {tokens,ranked};
}
function modeOf(arr){const c={};let best=null,bn=0;arr.forEach(x=>{c[x]=(c[x]||0)+1;if(c[x]>bn){bn=c[x];best=x}});return best}
function suffixOf(names){const sufs=names.map(n=>{const m=n.match(/[A-Z][a-z0-9]+$/);return m?m[0]:''}).filter(Boolean);
  return modeOf(sufs)||''}
function filePlan(p,tokens){
  const camel=tokens.slice(0,2).map(t=>t[0].toUpperCase()+t.slice(1)).join('')||'NewFeature';
  const layers=[['controller','api'],['service','application'],['repository','persistence'],['entity','domain']];
  const rows=[];
  layers.forEach(([role])=>{
    const cls=(p.classes||[]).filter(c=>c.role===role);
    if(!cls.length)return;
    const pkg=modeOf(cls.map(c=>c.package))||'';
    const suf=suffixOf(cls.map(c=>c.name))||(role==='entity'?'':role[0].toUpperCase()+role.slice(1));
    const fname=camel+(role==='entity'?'':suf)+'.java';
    rows.push({role,pkg,path:(p.path?p.path+'/':'')+'src/main/java/'+pkg.replace(/\./g,'/')+'/'+fname,
      near:cls[0].name+' ('+shortPath(cls[0].file)+')'});});
  return {camel,rows};
}
function runPlan(q){
  const {tokens,ranked}=planScore(q);
  const d=document.getElementById('drawer');
  if(!ranked.length){d.querySelector('#planout').innerHTML='<div class="note">No service matches those words. Try domain nouns: entity names, endpoint words, topic names.</div>';clearHot();return;}
  const top=ranked.slice(0,3);
  const nc={};top.forEach((r,i)=>{if(NODES[r.p.name])nc[r.p.name]=i===0?'hot':'down'});
  setHot(nc,{},true);
  const bk=r=>{const m={};r.ev.forEach(e=>{const k=e.split(':')[0];m[k]=(m[k]||0)+1});
    return Object.entries(m).map(([k,n])=>n+' '+k).join(' · ')};
  const win=top[0];const fp=filePlan(win.p,tokens);
  let h='<h4>Owning service</h4>';
  h+='<div class="cand win" onclick="nodeClick(\''+esq(win.p.name)+'\')"><b>'+escapeH(win.p.name)+
    '</b> <span class="score">score '+win.score+' · '+bk(win)+'</span><div class="chips">'+
    win.ev.slice(0,6).map(e=>'<span class="chip">'+escapeH(e)+'</span>').join('')+'</div></div>';
  h+='<h4>File plan</h4>';
  if(fp.rows.length)fp.rows.forEach(r=>{h+='<div class="plan-file"><b>'+r.role+'</b> → '+escapeH(r.path)+
    '<div class="file">pattern: next to '+escapeH(r.near)+'</div></div>'});
  else h+='<div class="note">No layered classes detected; follow the service\'s file map.</div>';
  if(top.length>1){h+='<h4>Also considered</h4>';
    top.slice(1).forEach((r,i)=>{h+='<div class="row" onclick="nodeClick(\''+esq(r.p.name)+'\')">'+
      '<span>'+(i+2)+'. '+escapeH(r.p.name)+'</span><span class="dim">score '+r.score+' · '+bk(r)+'</span></div>'});}
  if(top[1]&&top[1].score>=0.6*win.score){
    const a=win.p.name,b=top[1].p.name;
    const restEdge=(G.edges||[]).some(e=>e.kind==='rest'&&((e.from===a&&e.to===b)||(e.from===b&&e.to===a)));
    const shared=Object.values(topics).find(t=>(t.producers.includes(a)&&t.consumers.includes(b))||(t.producers.includes(b)&&t.consumers.includes(a)));
    h+='<div class="note">Close call with <b>'+escapeH(b)+'</b> — the feature may span both. Existing channel: '+
      (shared?('topic ⚡'+escapeH(shared.name)):restEdge?'REST (Feign)':'none — you would need a new one')+'.</div>';}
  h+='<button class="ghost" onclick="copyBrief()">copy agent brief</button>';
  d.querySelector('#planout').innerHTML=h;
  window._lastPlan={q,tokens,ranked:top,fp};
}
function copyBrief(){
  const pl=window._lastPlan;if(!pl)return;
  const w=pl.ranked[0];
  let out='FEATURE: '+pl.q+'\nOWNING SERVICE: '+w.p.name+' ('+(w.p.path||'')+')\nEVIDENCE: '+w.ev.slice(0,8).join(', ')+
    '\n\nFILES TO CREATE (follow neighbors\' conventions):\n';
  pl.fp.rows.forEach(r=>{out+='- ['+r.role+'] '+r.path+'   (pattern: '+r.near+')\n'});
  out+='\nCONVENTIONS: constructor injection, layer flow Controller -> Service -> Repository.'+
    '\nCHECK FIRST: _atlas/services/'+w.p.name.toLowerCase().replace(/[^a-z0-9-]+/g,'-')+'.md and _atlas/graph.json\n';
  if(pl.ranked[1])out+='RUNNER-UP: '+pl.ranked[1].p.name+' (score '+pl.ranked[1].score+' vs '+w.score+')\n';
  copyTxt(out);
}

/* ---------- drawer cards ---------- */
function escapeH(s){return String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')}
function esq(s){return String(s).replace(/\\/g,'\\\\').replace(/'/g,"\\'")}
function overviewCard(){
  const d=document.getElementById('drawer');
  const nEp=services.reduce((a,s)=>a+(s.endpoints||[]).length,0);
  const hubs=[...services].sort((a,b)=>((b.endpoints||[]).length+(b.consumes||[]).length)-((a.endpoints||[]).length+(a.consumes||[]).length)).slice(0,5);
  let h='<h3>System</h3><div class="sub">'+escapeH((G.root||'').split('/').pop()||'workspace')+' · generated '+escapeH(G.generated||'')+'</div>';
  h+='<div class="chips"><span class="chip amber">'+services.length+' services</span><span class="chip">'+libs.length+' libs</span>'+
    '<span class="chip blue">'+Object.keys(topics).length+' topics</span><span class="chip green">'+
    (G.externals||[]).filter(x=>x.kind==='db').length+' dbs</span><span class="chip">'+nEp+' endpoints</span></div>';
  h+='<h4>Busiest services</h4>';
  hubs.forEach(p=>{h+='<div class="row" onclick="nodeClick(\''+esq(p.name)+'\')">'+escapeH(p.name)+
    '<span class="dim">'+(p.endpoints||[]).length+' api · '+(p.consumes||[]).length+' sub</span></div>'});
  h+='<h4>Libraries</h4><div class="chips">'+libs.map(l=>'<span class="chip" style="cursor:pointer" onclick="nodeClick(\''+esq(l.name)+'\')">'+escapeH(l.name)+'</span>').join('')+'</div>';
  h+='<div class="note">Click any node. Tabs: TRACE follows a request end to end (REST hops + Kafka fan-out). IMPACT shows blast radius. PLAN answers “where does this feature go”.</div>';
  d.innerHTML=h;
}
function svcCard(p){
  const d=document.getElementById('drawer');
  let h='<h3>'+escapeH(p.name)+'</h3><div class="sub">'+p.kind+' · '+(p.build||'')+(p.port?' · :'+p.port:'')+
    (p.path?' · '+escapeH(p.path):'')+'</div>';
  h+='<div class="chips">'+
    '<span class="chip" style="cursor:pointer" onclick="setMode(\'impact\');runImpact(\''+esq(p.name)+'\')">impact ⌁</span></div>';
  if((p.endpoints||[]).length){h+='<h4>API — click to trace</h4>';
    p.endpoints.forEach(e=>{h+='<div class="row" data-tr="'+esq(p.name)+'|'+esq(e.http)+'|'+esq(e.path)+'">'+
      '<span class="m">'+e.http+'</span><span>'+escapeH(e.path)+'</span><span class="dim">'+escapeH(e.handler)+'</span></div>'});}
  if((p.consumes||[]).length||(p.produces||[]).length){h+='<h4>Events</h4>';
    (p.consumes||[]).forEach(c=>{h+='<div class="row" data-tp="'+esq(c.topic)+'"><span class="m">⇠</span><span>'+escapeH(c.topic)+'</span><span class="dim">'+escapeH(c.handler)+'</span></div>'});
    (p.produces||[]).forEach(pr=>{h+='<div class="row" data-tp="'+esq(pr.topic)+'"><span class="m">⇢</span><span>'+escapeH(pr.topic)+'</span></div>'});}
  if((p.clients||[]).length){h+='<h4>Calls out</h4>';
    p.clients.forEach(c=>{h+='<div class="row"><span>'+escapeH(c.class)+'</span><span class="dim">→ '+escapeH(c.name||c.url||'')+'</span></div>'});}
  if((p.entities||[]).length){h+='<h4>Entities</h4><div class="chips">'+
    p.entities.map(e=>'<span class="chip green">'+escapeH(e.class)+' ⌁ '+escapeH(e.table)+'</span>').join('')+'</div>';}
  if((p.internal_deps||[]).length){h+='<h4>Uses</h4><div class="chips">'+
    p.internal_deps.map(x=>'<span class="chip" style="cursor:pointer" onclick="nodeClick(\''+esq(x)+'\')">'+escapeH(x)+'</span>').join('')+'</div>';}
  const roles={};(p.classes||[]).forEach(c=>roles[c.role]=(roles[c.role]||0)+1);
  h+='<h4>Classes</h4><div class="chips">'+Object.entries(roles).map(([r,n])=>'<span class="chip">'+r+' × '+n+'</span>').join('')+'</div>';
  h+='<div class="note">Full detail: _atlas/services/'+escapeH(p.name.toLowerCase().replace(/[^a-z0-9-]+/g,'-'))+'.md</div>';
  d.innerHTML=h;
  d.querySelectorAll('[data-tr]').forEach(r=>r.onclick=()=>{const[s,m,pt]=r.getAttribute('data-tr').split('|');
    setMode('trace');traceEndpointByKey(s,m,pt)});
  d.querySelectorAll('[data-tp]').forEach(r=>r.onclick=()=>{setMode('trace');
    const t=r.getAttribute('data-tp');showTrace(traceTopic(t),'⚡ '+t)});
}
function libCard(p){
  setMode('impact');runImpact(p.name);
}
function topicCard(t){
  showTrace(traceTopic(t),'⚡ '+t);
}
function nodeClick(id){
  if(MODE==='impact'){select=id;runImpact(id);hotSelect(id);return}
  if(id.startsWith('topic:')){select=id;hotSelect(id);setMode('trace');topicCard(id.slice(6));return}
  const p=byName[id];
  if(p&&p.kind==='lib'){libCard(p);return}
  if(externals[id]){setMode('impact');runImpact(id);return}
  if(p){select=id;hotSelect(id);if(MODE==='trace'){svcCard(p)}else{setMode('map',true);svcCard(p)}}
}
function hotSelect(id){
  const nc={};nc[id]='sel';
  const ek={};
  EDGES.forEach(e=>{if(e.f===id||e.t===id){ek[e.key]=1;nc[e.f]=nc[e.f]||'hot';nc[e.t]=nc[e.t]||'hot'}});
  nc[id]='sel';
  if(NODES[id])setHot(nc,ek,true);
}

/* ---------- modes & tabs ---------- */
let MODE='map',select=null;
function setMode(m,quiet){
  MODE=m;
  document.querySelectorAll('#tabs button').forEach(b=>b.classList.toggle('on',b.getAttribute('data-m')===m));
  document.getElementById('stage').style.display=m==='dia'?'none':'';
  document.getElementById('dia').style.display=m==='dia'?'block':'none';
  const d=document.getElementById('drawer');
  if(quiet)return;
  if(m==='map'){clearHot();overviewCard()}
  if(m==='trace'){clearHot();
    let h='<h3>Trace a flow</h3><div class="sub">end to end: REST hops + Kafka fan-out, with files</div><h4>Entry points</h4>';
    services.forEach(s=>(s.endpoints||[]).forEach(e=>{
      h+='<div class="row" data-tr="'+esq(s.name)+'|'+esq(e.http)+'|'+esq(e.path)+'">'+
      '<span class="m">'+e.http+'</span><span>'+escapeH(e.path)+'</span><span class="dim">'+escapeH(s.name)+'</span></div>'}));
    h+='<h4>Topics</h4>';
    Object.keys(topics).sort().forEach(t=>{h+='<div class="row" data-tp="'+esq(t)+'"><span class="m">⚡</span><span>'+escapeH(t)+'</span>'+
      '<span class="dim">'+topics[t].producers.length+'→'+topics[t].consumers.length+'</span></div>'});
    d.innerHTML=h;
    d.querySelectorAll('[data-tr]').forEach(r=>r.onclick=()=>{const[s,mm,pt]=r.getAttribute('data-tr').split('|');traceEndpointByKey(s,mm,pt)});
    d.querySelectorAll('[data-tp]').forEach(r=>r.onclick=()=>{const t=r.getAttribute('data-tp');showTrace(traceTopic(t),'⚡ '+t)});}
  if(m==='impact'){clearHot();
    d.innerHTML='<h3>Impact</h3><div class="sub">click any node on the map — service, topic, database, or a library chip below — to see everything that could break</div>'+
    '<h4>Libraries</h4><div class="chips">'+libs.map(l=>'<span class="chip" style="cursor:pointer" onclick="runImpact(\''+esq(l.name)+'\')">'+escapeH(l.name)+'</span>').join('')+'</div>';}
  if(m==='plan'){clearHot();
    d.innerHTML='<h3>Where does this feature go?</h3><div class="sub">describe it in domain words — entities, actions, channels</div>'+
    '<textarea id="planq" placeholder="e.g. customer transaction limit alerts email"></textarea>'+
    '<button class="act" onclick="runPlan(document.getElementById(\'planq\').value)">locate</button>'+
    '<div id="planout" style="margin-top:12px"></div>';
    setTimeout(()=>{const q=document.getElementById('planq');q.focus();
      q.addEventListener('keydown',ev=>{if(ev.key==='Enter'&&!ev.shiftKey){ev.preventDefault();runPlan(q.value)}})},50);}
  if(m==='dia')buildDia();
}
function traceEndpointByKey(svc,http,path){
  const p=byName[svc];if(!p)return;
  const ep=(p.endpoints||[]).find(e=>e.http===http&&e.path===path);
  if(ep)showTrace(stitch(svc,ep),http+' '+path+' · '+svc);
}

/* ---------- search ---------- */
const searchIx=[];
services.forEach(s=>{searchIx.push({k:'service',t:s.name,go:()=>nodeClick(s.name)});
  (s.endpoints||[]).forEach(e=>searchIx.push({k:'endpoint',t:e.http+' '+e.path+' · '+s.name,go:()=>{setMode('trace');traceEndpointByKey(s.name,e.http,e.path)}}));
  (s.entities||[]).forEach(en=>searchIx.push({k:'entity',t:en.class+' ⌁ '+en.table+' · '+s.name,go:()=>nodeClick(s.name)}));
  (s.classes||[]).forEach(c=>{if(c.role!=='model')searchIx.push({k:c.role,t:c.name+' · '+s.name,go:()=>nodeClick(s.name)})});});
libs.forEach(l=>searchIx.push({k:'lib',t:l.name,go:()=>nodeClick(l.name)}));
Object.keys(topics).forEach(t=>searchIx.push({k:'topic',t:t,go:()=>{setMode('trace');showTrace(traceTopic(t),'⚡ '+t)}}));
const sIn=document.getElementById('search'),sRes=document.getElementById('sres');
sIn.addEventListener('input',()=>{
  const q=sIn.value.toLowerCase().trim();
  if(!q){sRes.style.display='none';return}
  const hits=searchIx.filter(x=>x.t.toLowerCase().includes(q)).slice(0,20);
  sRes.innerHTML=hits.map((h,i)=>'<div data-i="'+i+'"><span class="k">'+h.k+'</span><span>'+escapeH(h.t)+'</span></div>').join('')||'<div><span class="k">–</span>no match</div>';
  sRes.style.display='block';
  sRes.querySelectorAll('[data-i]').forEach(r=>r.onclick=()=>{hits[+r.getAttribute('data-i')].go();sRes.style.display='none';sIn.value=''});});
document.addEventListener('click',ev=>{if(!document.getElementById('sbox').contains(ev.target))sRes.style.display='none'});
document.addEventListener('keydown',ev=>{
  if(ev.key==='/'&&document.activeElement.tagName!=='INPUT'&&document.activeElement.tagName!=='TEXTAREA'){ev.preventDefault();sIn.focus()}
  if(ev.key==='Escape'){select=null;clearHot();if(MODE==='map')overviewCard();sRes.style.display='none'}});

/* ---------- diagrams tab (mermaid, CDN best-effort) ---------- */
let mermaidOK=false;
function buildDia(){
  const d=document.getElementById('dia');
  if(!DIA.length){d.innerHTML='<div class="note">No prerendered diagrams embedded. The .md files in _atlas/ carry them all.</div>';return}
  let h='<select id="diasel">'+DIA.map((x,i)=>'<option value="'+i+'">'+escapeH(x.g+' — '+x.t)+'</option>').join('')+'</select><div id="diaview"></div>';
  d.innerHTML=h;
  const sel=d.querySelector('#diasel');
  sel.onchange=()=>showDia(+sel.value);
  showDia(0);
}
async function showDia(i){
  const v=document.getElementById('diaview');const x=DIA[i];
  if(mermaidOK){try{const r=await mermaid.render('dm'+i+'_'+Date.now(),x.c);v.innerHTML=r.svg;return}catch(e){}}
  v.innerHTML='<pre class="fallback"></pre>';v.firstChild.textContent=x.c;
}
const ms=document.createElement('script');
ms.src='https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js';
ms.onload=()=>{mermaid.initialize({startOnLoad:false,theme:'dark',maxTextSize:200000});mermaidOK=true};
document.head.appendChild(ms);

/* ---------- boot ---------- */
document.querySelectorAll('#tabs button').forEach(b=>b.onclick=()=>setMode(b.getAttribute('data-m')));
document.getElementById('meta').textContent=(G.root||'').split('/').slice(-1)[0]||'';
document.getElementById('hud').innerHTML='<b>'+services.length+'</b> services · <b>'+libs.length+'</b> libs · <b>'+
Object.keys(topics).length+'</b> topics — drag to pan, wheel to zoom';
const dims=computeLayout();
drawMap();
{const r=svg.getBoundingClientRect();
const fit=Math.min(1,(r.width-48)/dims.w,(r.height-48)/dims.h);
const s=Math.max(fit,0.35);
vt={s:s,x:Math.max(24,(r.width-dims.w*s)/2),y:Math.max(16,(r.height-dims.h*s)/2)};applyView();}
overviewCard();
</script></body></html>
"""
    html = html.replace("@@GRAPH@@", gdata).replace("@@DIAGRAMS@@", data)
    write(out / "index.html", html)


# ---------------------------------------------------------------- plan

PLAN_STOPWORDS = {"a", "an", "the", "for", "to", "of", "in", "on", "new", "add",
                  "feature", "support", "with", "and", "or", "api", "service"}

PLAN_LAYERS = (("api_pkg", "controller"), ("svc_pkg", "service"),
               ("repo_pkg", "repository"), ("dom_pkg", "entity"))


def score_services(projects, query):
    tokens = [t for t in re.findall(r'[a-z0-9]+', query.lower())
              if t not in PLAN_STOPWORDS]
    scored = []
    for p in projects:
        if p.kind != "service":
            continue
        score, evidence = 0, []
        for t in tokens:
            matched = [en["class"] for en in p.entities
                       if t in en["class"].lower() or t in en["table"].lower()]
            if matched:
                score += 30
                evidence.append(f"entity:{matched[0]}")
            gained = 0
            for e in p.endpoints:
                if gained >= 40:
                    break
                if t in e["path"].lower() or t in e["handler"].lower():
                    gained += 20
                    evidence.append(f'endpoint:{e["http"]} {e["path"]}')
            score += gained
            if any(t in x["topic"].lower() for x in p.produces + p.consumes):
                score += 20
                evidence.append(f"topic:{t}")
            if t in p.name.lower():
                score += 25
            gained = 0
            for c in p.classes:
                if gained >= 16:
                    break
                if t in c["name"].lower():
                    gained += 8
                    evidence.append(f'class:{c["name"]}')
            score += gained
            if any(t == seg for c in p.classes
                   for seg in c["package"].lower().split(".")):
                score += 10
        scored.append((score, p, evidence))
    scored.sort(key=lambda s: (-s[0], s[1].name))
    return tokens, scored


def file_plan(p, root, tokens):
    base = "".join(t.capitalize() for t in tokens[:2]) or "NewFeature"
    ppath = str(p.path.relative_to(root) if p.path != root else ".")
    plan = {"service": p.name, "api_pkg": None, "svc_pkg": None,
            "repo_pkg": None, "dom_pkg": None, "files": []}
    for key, role in PLAN_LAYERS:
        members = [c for c in p.classes if c["role"] == role]
        if not members:
            continue
        pkg = Counter(c["package"] for c in members).most_common(1)[0][0]
        suffixes = []
        for c in members:
            humps = re.findall(r'[A-Z][a-z0-9]*', c["name"])
            suffixes.append(humps[-1] if len(humps) > 1 else "")
        suffix = Counter(suffixes).most_common(1)[0][0]
        plan[key] = pkg
        parts = [ppath, "src/main/java"]
        if pkg:
            parts.append(pkg.replace(".", "/"))
        parts.append(f"{base}{suffix}.java")
        plan["files"].append({"layer": role, "package": pkg, "suffix": suffix,
                              "path": "/".join(parts)})
    return plan


def plan_feature(projects, root, query, as_json):
    tokens, scored = score_services(projects, query)
    top = scored[:3]
    result = {"query": query, "tokens": tokens,
              "ranking": [{"service": p.name, "score": s, "evidence": ev}
                          for s, p, ev in top],
              "plan": file_plan(top[0][1], root, tokens) if top else None}
    if as_json:
        print(json.dumps(result, indent=1))
        return
    print(f'SCHEMATIC plan · "{query}"')
    print(f'  tokens : {", ".join(tokens) or "(none)"}')
    if not top:
        print("  no services found")
        return
    for i, (s, p, ev) in enumerate(top, 1):
        print(f'  {i}. {p.name} · score {s}')
        for e in ev:
            print(f'       {e}')
    plan = result["plan"]
    print(f'\nFile plan · {plan["service"]}')
    for key, _ in PLAN_LAYERS:
        print(f'  {key} : {plan[key] or "—"}')
    for f in plan["files"]:
        print(f'  + {f["path"]}')


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description="Generate an architecture atlas from a workspace.")
    ap.add_argument("root", nargs="?", default=".", help="workspace root to scan")
    ap.add_argument("--out", default=None, help="output dir (default <root>/_atlas)")
    ap.add_argument("--exclude", action="append", default=[],
                    help="extra directory names to skip (repeatable)")
    ap.add_argument("--plan", default=None, metavar="TEXT",
                    help="score services against a feature description and print a plan instead of the atlas")
    ap.add_argument("--json", action="store_true",
                    help="with --plan, print the plan as JSON")
    args = ap.parse_args()

    root = Path(args.root).resolve()
    if not root.is_dir():
        sys.exit(f"not a directory: {root}")
    out = Path(args.out).resolve() if args.out else root / "_atlas"

    projects, files_parsed = analyze(root, set(args.exclude))
    if not projects:
        sys.exit("no projects found (looked for pom.xml / build.gradle / package.json)")
    if args.plan:
        plan_feature(projects, root, args.plan, args.json)
        return
    edges, externals = build_edges(projects)
    emit(root, out, projects, edges, externals, files_parsed)

    services = sum(1 for p in projects if p.kind == "service")
    libs = sum(1 for p in projects if p.kind == "lib")
    nodes = sum(1 for p in projects if p.kind == "node")
    print(f"SCHEMATIC · {root}")
    print(f"  projects : {len(projects)} ({services} services, {libs} libs, {nodes} node)")
    print(f"  parsed   : {files_parsed} Java files")
    print(f"  edges    : {len(edges)}  externals: {len(externals)}")
    print(f"  output   : {out}")
    print(f"  open     : {out / 'index.html'}  (or the .md files in VS Code)")


if __name__ == "__main__":
    main()
