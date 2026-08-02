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
from collections import defaultdict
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
                proj.clients.append({"class": cls["name"], "name": name, "url": url,
                                     "file": cls["file"]})
            if cls["role"] == "entity":
                tbl = re.search(r'@Table\s*\(\s*name\s*=\s*"([^"]*)"', cls["anno_blob"])
                proj.entities.append({"class": cls["name"],
                                      "table": tbl.group(1) if tbl else cls["name"].lower(),
                                      "file": cls["file"]})
            for m in cls["methods"]:
                for topic in kafka_topics_of(m["anno_blob"], resolve_value):
                    proj.consumes.append({"topic": topic,
                                          "handler": f'{cls["name"]}.{m["name"]}',
                                          "file": cls["file"]})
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
    lines = ["flowchart LR"]
    services = [p for p in projects if p.kind == "service"]
    libs = [p for p in projects if p.kind == "lib"]
    nodes = [p for p in projects if p.kind == "node"]
    lines.append("  subgraph services [Services]")
    for p in services:
        port = f'<br/>:{p.port}' if p.port else ""
        lines.append(f'    {mid(p.name)}["{esc(p.name)}{port}"]')
    lines.append("  end")
    if libs:
        lines.append("  subgraph libs [Shared libraries]")
        for p in libs:
            lines.append(f'    {mid(p.name)}[/"{esc(p.name)}"/]')
        lines.append("  end")
    if nodes:
        lines.append("  subgraph web [Node / frontend]")
        for p in nodes:
            lines.append(f'    {mid(p.name)}(["{esc(p.name)}"])')
        lines.append("  end")
    known = {p.name for p in projects}
    for e in edges:
        if e["from"] not in known or e["to"] not in known:
            continue
        if e["kind"] == "event":
            lines.append(f'  {mid(e["from"])} -.->|"{esc(e["label"])}"| {mid(e["to"])}')
        elif e["kind"] == "rest":
            lines.append(f'  {mid(e["from"])} -->|"{esc(e["label"])}"| {mid(e["to"])}')
        else:
            lines.append(f'  {mid(e["from"])} ---|uses| {mid(e["to"])}')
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
    diagrams.append(("System", "L0 · System context", ctx))
    diagrams.append(("System", "L1 · Containers", cont))

    md = [f"# Architecture Atlas", "",
          f"Generated {now} by SCHEMATIC from `{root}`. "
          f"{len(projects)} projects, {files_parsed} Java files parsed.",
          "", "Levels: **L0** system context → **L1** containers → "
          "**L2** components (per service page) → **L3** classes (per service page). "
          "Machine-readable twin: [graph.json](graph.json). "
          "Agents: read [AGENT_GUIDE.md](AGENT_GUIDE.md) first.", "",
          "## L0 · System context", "", "```mermaid", ctx, "```", "",
          "## L1 · Containers", "", "```mermaid", cont, "```", "",
          "## Projects", "",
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
        "schema": "schematic/1",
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

    emit_html(out, diagrams, now, root)


def rel_link(out, root, rel_file, line):
    try:
        up = os.path.relpath(root, out / "services")
    except ValueError:
        up = "../.."
    return f"{up}/{rel_file}#L{line}"


def emit_html(out, diagrams, now, root):
    data = json.dumps([{"g": g, "t": t, "c": c} for g, t, c in diagrams])
    html = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Architecture Atlas</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
:root{--bg:#111417;--panel:#181c21;--ink:#d7dde4;--dim:#7b8794;--acc:#e8a13c;--line:#262c33}
*{box-sizing:border-box;margin:0}
body{display:flex;height:100vh;font:14px/1.5 ui-monospace,Menlo,Consolas,monospace;background:var(--bg);color:var(--ink)}
nav{width:280px;min-width:280px;overflow-y:auto;border-right:1px solid var(--line);padding:16px}
nav h1{font-size:13px;letter-spacing:.18em;color:var(--acc);margin-bottom:2px}
nav .meta{font-size:11px;color:var(--dim);margin-bottom:14px;word-break:break-all}
nav .group{font-size:11px;color:var(--dim);text-transform:uppercase;letter-spacing:.1em;margin:14px 0 4px}
nav a{display:block;padding:4px 8px;color:var(--ink);text-decoration:none;border-radius:4px;font-size:12.5px}
nav a:hover,nav a.on{background:var(--panel);color:var(--acc)}
main{flex:1;overflow:auto;padding:24px}
main h2{font-size:15px;margin-bottom:14px;color:var(--acc)}
.card{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:18px;overflow:auto}
.card svg{max-width:none}
pre.fallback{white-space:pre-wrap;font-size:12px;color:var(--dim)}
.warn{margin-top:10px;font-size:12px;color:var(--dim)}
input{width:100%;padding:6px 8px;background:var(--panel);border:1px solid var(--line);border-radius:4px;color:var(--ink);font:inherit;margin-bottom:8px}
</style></head><body>
<nav><h1>SCHEMATIC</h1><div class="meta">__META__</div>
<input id="q" placeholder="filter…"><div id="list"></div></nav>
<main><h2 id="title"></h2><div class="card" id="view"></div>
<div class="warn" id="warn"></div></main>
<script>
const D=__DATA__;let mermaidOK=false;
const list=document.getElementById('list'),view=document.getElementById('view'),
title=document.getElementById('title'),warn=document.getElementById('warn');
function render(){const q=(document.getElementById('q').value||'').toLowerCase();
list.innerHTML='';let g0='';D.forEach((d,i)=>{if(q&&!(d.t.toLowerCase().includes(q)||d.g.toLowerCase().includes(q)))return;
if(d.g!==g0){g0=d.g;const h=document.createElement('div');h.className='group';h.textContent=d.g;list.appendChild(h);}
const a=document.createElement('a');a.textContent=d.t;a.href='#';a.dataset.i=i;
a.onclick=e=>{e.preventDefault();show(i)};list.appendChild(a);});}
async function show(i){const d=D[i];title.textContent=d.t;
[...list.children].forEach(a=>a.classList&&a.classList.toggle('on',a.dataset&&a.dataset.i==i));
if(mermaidOK){try{const{svg}=await mermaid.render('m'+i+'_'+Date.now(),d.c);view.innerHTML=svg;warn.textContent='';return}
catch(e){warn.textContent='Mermaid could not render this diagram: '+e.message;}}
view.innerHTML='<pre class="fallback"></pre>';view.firstChild.textContent=d.c;
if(!mermaidOK)warn.textContent='Offline mode: mermaid.js CDN unreachable, showing diagram source. The .md files render these natively in VS Code / GitHub.';}
const s=document.createElement('script');
s.src='https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js';
s.onload=()=>{mermaid.initialize({startOnLoad:false,theme:'dark'});mermaidOK=true;if(D.length)show(0)};
s.onerror=()=>{if(D.length)show(0)};document.head.appendChild(s);
document.getElementById('q').oninput=render;render();
</script></body></html>"""
    html = html.replace("__DATA__", data).replace("__META__", f"{now}<br>{root}")
    write(out / "index.html", html)


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description="Generate an architecture atlas from a workspace.")
    ap.add_argument("root", nargs="?", default=".", help="workspace root to scan")
    ap.add_argument("--out", default=None, help="output dir (default <root>/_atlas)")
    ap.add_argument("--exclude", action="append", default=[],
                    help="extra directory names to skip (repeatable)")
    args = ap.parse_args()

    root = Path(args.root).resolve()
    if not root.is_dir():
        sys.exit(f"not a directory: {root}")
    out = Path(args.out).resolve() if args.out else root / "_atlas"

    projects, files_parsed = analyze(root, set(args.exclude))
    if not projects:
        sys.exit("no projects found (looked for pom.xml / build.gradle / package.json)")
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
