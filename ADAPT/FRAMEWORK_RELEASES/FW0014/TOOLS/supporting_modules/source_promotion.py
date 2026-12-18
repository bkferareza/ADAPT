"""Typed source-promotion planning using the shared recoverable write protocol.

Semantic extraction/review remains a supplied governed input. The mechanical
checks prove exact source identity, explicit line coverage, references and write
integrity; they are not a natural-language completeness or Human-identity oracle.
"""
from datetime import datetime
import json
import re
from pathlib import Path

try:
    from . import guarded_operations as tx
    from . import operator as op
except ImportError:
    import guarded_operations as tx
    import operator as op

ST = "01_SOURCE_TRUTH/"
DL = "02_DIRECTOR_LANE/"
TABLES = {
    "requirements": (ST + "REQUIREMENTS_INDEX.md", "Requirements", ["REQ-ID", "Section", "Description", "Priority", "Source Document", "Source Version", "Status", "Notes"], "REQ-ID"),
    "businessItems": (ST + "BUSINESS_ITEMS.md", "Business Items", ["BI-ID", "Title", "Description", "Linked REQ-IDs", "Domain", "Priority", "Status", "Notes"], "BI-ID"),
    "acceptanceCriteria": (ST + "ACCEPTANCE_CRITERIA.md", "Acceptance Criteria", ["AC-ID", "REQ-ID", "Criterion", "Test Type", "Status", "Verified By", "Notes"], "AC-ID"),
    "mappings": (ST + "REQUIREMENT_SECTION_MAP.md", "Section Map", ["REQ-ID", "Document", "Section", "Page/Line", "Section Title", "Summary", "Notes"], "REQ-ID"),
    "questions": (ST + "OPEN_QUESTIONS.md", "Open Questions", ["OQ-ID", "Question", "Raised By Role", "Priority", "Source Reference", "Resolution", "Status", "Resolved By", "Resolved Date"], "OQ-ID"),
    "versions": (ST + "SOURCE_TRUTH_VERSION_LOG.md", "Version Log", ["Version", "Document Name", "Document Type", "Promoted By", "Approval Date", "Key Changes", "Supersedes", "Status"], "Version"),
    "decisions": (DL + "DECISION_LOG.md", "Decisions", ["DEC-ID", "Decision", "Rationale", "Made By", "Date", "Affects", "Alternatives Considered", "Status", "Notes"], "DEC-ID"),
    "intake": (DL + "INTAKE_REGISTER.md", "Intake Items", ["INT-ID", "Received Date", "Source", "Request Summary", "Classification", "Routed To", "Status", "Notes"], "INT-ID"),
}
GOVERNING = ["00_FRAMEWORK/GOVERNANCE_RULES.md", "00_FRAMEWORK/SOURCE_AUTHORITY_POLICY.md",
             "15_COMMANDS_AND_DRIVERS/CONTROL_PLANE_SCHEMA.md", "15_COMMANDS_AND_DRIVERS/MUTATION_PERMISSION_MATRIX.md",
             "15_COMMANDS_AND_DRIVERS/HUMAN_APPROVAL_GATES.md", "15_COMMANDS_AND_DRIVERS/ACTION_PROMPT_DIRECTOR.md",
             "10_CONTEXT_ECONOMY/CONTEXT_RULES.md", DL + "DIRECTOR_IDENTITY.md"]
PRIORITIES = {"HIGH", "MEDIUM", "LOW", "MUST_HAVE", "SHOULD_HAVE", "COULD_HAVE"}
TEST_TYPES = {"Functional", "Security", "Performance", "Accessibility", "Integration", "Regression", "Edge Case"}


def exact(value, keys, message):
    tx.require(isinstance(value, dict) and set(value) == set(keys), message)


def string(value, maximum=4096):
    tx.require(isinstance(value, str) and bool(value.strip()) and 0 < len(value.encode("utf-8")) <= maximum and not any(x in value for x in ["\r", "\n", "\x00", "{{", "}}"]),
               "A bounded resolved single-line string is required")
    return value


def identity(value, prefix):
    tx.require(isinstance(value, str) and re.fullmatch(re.escape(prefix) + r"-\d{3,6}", value), "Invalid canonical record identity")
    return value


def document(root, reference):
    data = tx.read(root, reference)
    tx.require(data is not None, "Required canonical artifact is missing")
    try:
        return data.decode("utf-8")
    except UnicodeError:
        raise tx.OperationError("Canonical artifact is not UTF-8") from None


def rows(root, key, descriptor=None):
    reference, heading, fields, id_field = descriptor if descriptor is not None else TABLES[key]
    text = document(root, reference)
    body = re.sub(r"<!--.*?-->", "", op.section(text, heading), flags=re.S)
    header = next((line for line in body.splitlines() if line.lstrip().startswith("|")), "")
    tx.require(op.split_row(header) == fields, "Canonical table schema does not match the supported contract")
    result = op.table(text, heading, fields)
    tx.require(len({row[id_field] for row in result}) == len(result), "Duplicate existing canonical identifiers")
    return result


def cell(value):
    value = str(value)
    tx.require(not any(char in value for char in ["\r", "\n", "\x00"]), "Markdown cell injection is forbidden")
    result, slashes = [], 0
    for char in value:
        if char == "|" and slashes % 2 == 0:
            result.append("\\")
        result.append(char)
        slashes = slashes + 1 if char == "\\" else 0
    return "".join(result)


def append_rows(root, key, additions, descriptor=None):
    reference, heading, fields, id_field = descriptor if descriptor is not None else TABLES[key]
    text = document(root, reference)
    current = rows(root, key, descriptor)
    indexed = {row[id_field]: row for row in current}
    new = []
    for row in additions:
        exact(row, fields, "New row does not match the established schema")
        escaped = {name: cell(row[name]) for name in fields}
        if row[id_field] in indexed:
            tx.require(indexed[row[id_field]] == escaped and row.get("Status") == "DRAFT", "Existing record identity conflicts; no silent overwrite")
            continue
        indexed[row[id_field]] = escaped
        new.append("| " + " | ".join(escaped[name] for name in fields) + " |")
    if not new:
        return text.encode("utf-8")
    section = op.section(text, heading)
    lines = section.splitlines(keepends=True)
    in_comment = False
    final_row = None
    for index, line in enumerate(lines):
        if "<!--" in line:
            in_comment = True
        if not in_comment and line.lstrip().startswith("|"):
            final_row = index
        if "-->" in line:
            in_comment = False
    tx.require(final_row is not None, "Canonical table has no insertion boundary")
    newline = "\r\n" if "\r\n" in text else "\n"
    lines.insert(final_row + 1, newline.join(new) + newline)
    return text.replace(section, "".join(lines), 1).encode("utf-8")


def update_control_plane(root, changes):
    text = document(root, tx.CP)
    values = op.reader.parse_state(text)
    section = op.section(text, "Control Plane State")
    updated = []
    for line in section.splitlines(keepends=True):
        if line.strip().startswith("|"):
            field, value = op.reader.cells(line)
            if field in changes:
                newline = "\r\n" if line.endswith("\r\n") else "\n" if line.endswith("\n") else ""
                line = f"| {field} | {cell(changes[field])} |" + newline
        updated.append(line)
    result = text.replace(section, "".join(updated), 1)
    after = op.reader.parse_state(result)
    tx.require(after == {**values, **changes}, "Control Plane replacement changed unrelated values")
    return result.encode("utf-8")


def director_state(root):
    """Admit a resolved, consistent unassigned Director state, never grant it."""
    state = op.state(root)
    tx.require(all(op.resolved(value) for value in state.values())
               and all(state[field] in allowed for field, allowed in op.ENUMS.items()),
               "Control Plane contains unresolved or unsupported values")
    tx.require(state["CurrentAuthority"] == "Director Lane" and state["Blocked"] == "NO"
               and state["ActiveBlockers"] == "NONE" and state["ExecutionReadiness"] != "BLOCKED"
               and state["CurrentPhase"] not in {"BLOCKED", "EXECUTION"}
               and all(state[name] == "NONE" for name in ["ActiveWorkcell", "ActiveHandoff", "ActiveMilestone", "ActiveCycle"]),
               "Applicable unblocked and unassigned Director authority is required")
    # CP-C03 requires a named milestone for READY. These bounded lane operations
    # do not run an active milestone, so READY here would be contradictory.
    tx.require(state["ExecutionReadiness"] != "READY", "READY requires an active milestone; inconsistent state is refused")
    return state


def source_header(data, version, previous_version):
    text = data.decode("utf-8")
    matches = list(re.finditer(r"(?m)^SOURCE_TRUTH_VERSION:[ \t]*([^\r\n]*)", text))
    tx.require(len(matches) == 1 and matches[0][1].strip() in {"{{SOURCE_TRUTH_VERSION}}", "NONE", previous_version},
               "Source register header conflicts with current provenance")
    item = matches[0]
    return (text[:item.start(1)] + version + text[item.end(1):]).encode("utf-8")


def _review(record, source, question_ids):
    quote = string(record["quote"])
    tx.require(quote in source, "Verbatim source quote is not present in approved bytes")
    disposition = record["disposition"]
    tx.require(disposition == "MATCH" or disposition in question_ids, "Every source row needs a match or existing declared discrepancy question")
    return f"Source quote: {quote}; review: {disposition}"


def validate_extraction(extraction, source):
    exact(extraction, ["requirements", "businessItems", "acceptanceCriteria", "mappings", "coverage", "questions", "reviewedExistingIds"], "Invalid extraction fields")
    tx.require(all(isinstance(extraction[key], list) for key in extraction), "Extraction collections must be explicit arrays")
    requirements, business, criteria = extraction["requirements"], extraction["businessItems"], extraction["acceptanceCriteria"]
    tx.require(requirements and business and criteria, "Requirements, business items and acceptance criteria are mandatory")
    question_ids = set()
    for row in extraction["questions"]:
        exact(row, ["id", "question", "priority", "sourceReference"], "Invalid open-question record")
        identity(row["id"], "OQ"); question_ids.add(row["id"])
        for value in row.values():string(value)
        tx.require(row["priority"] in PRIORITIES, "Invalid open-question priority")
    tx.require(len(question_ids) == len(extraction["questions"]), "Duplicate open-question IDs")
    reqs, bis, acs = {}, {}, {}
    for row in requirements:
        exact(row, ["id", "section", "description", "priority", "kind", "quote", "disposition"], "Invalid requirement extraction record")
        identity(row["id"], "REQ")
        for value in row.values():string(value)
        tx.require(row["priority"] in PRIORITIES, "Invalid requirement priority")
        tx.require(row["id"] not in reqs and row["kind"] in {"FUNCTIONAL", "NON_FUNCTIONAL", "CONSTRAINT", "ASSUMPTION"}, "Duplicate requirement or invalid requirement kind")
        _review(row, source, question_ids); reqs[row["id"]] = row
    for row in business:
        exact(row, ["id", "title", "description", "requirementIds", "domain", "priority", "quote", "disposition"], "Invalid business-item extraction record")
        identity(row["id"], "BI")
        for key in set(row) - {"requirementIds"}:string(row[key])
        tx.require(row["priority"] in PRIORITIES, "Invalid business-item priority")
        refs = row["requirementIds"]
        tx.require(row["id"] not in bis and isinstance(refs, list) and refs and len(set(refs)) == len(refs) and set(refs) <= set(reqs), "Duplicate business item or invalid/dangling requirement relationship")
        tx.require(row["quote"] in [reqs[ref]["quote"] for ref in refs], "Business item quote is unrelated to its requirements")
        _review(row, source, question_ids); bis[row["id"]] = row
    for row in criteria:
        exact(row, ["id", "requirementId", "businessItemIds", "criterion", "testType", "quote", "disposition"], "Invalid acceptance-criterion extraction record")
        identity(row["id"], "AC")
        for key in set(row) - {"businessItemIds"}:string(row[key])
        tx.require(row["testType"] in TEST_TYPES, "Invalid acceptance test type")
        refs, req_id = row["businessItemIds"], row["requirementId"]
        tx.require(row["id"] not in acs and req_id in reqs and isinstance(refs, list) and refs and len(set(refs)) == len(refs)
                   and set(refs) <= set(bis) and all(req_id in bis[ref]["requirementIds"] for ref in refs), "Duplicate criterion or invalid/dangling BI/REQ traceability")
        tx.require(row["quote"] == reqs[req_id]["quote"], "Acceptance quote is unrelated to its requirement")
        _review(row, source, question_ids); acs[row["id"]] = row
    tx.require(all(any(ref in row["requirementIds"] for row in business) for ref in reqs if reqs[ref]["kind"] == "FUNCTIONAL"), "Functional requirement lacks a required business item")
    tx.require(all(any(row["requirementId"] == ref for row in criteria) for ref in reqs), "Requirement lacks acceptance-criteria traceability")
    tx.require(all(any(ref in row["businessItemIds"] for row in criteria) for ref in bis), "Business item lacks acceptance criteria")
    mappings = {}
    for row in extraction["mappings"]:
        exact(row, ["requirementId", "section", "line", "title", "summary"], "Invalid requirement-section mapping")
        tx.require(row["requirementId"] in reqs and row["requirementId"] not in mappings and type(row["line"]) is int and row["line"] > 0,
                   "Duplicate or dangling section mapping")
        for key in ["section", "title", "summary"]:string(row[key])
        tx.require(row["section"] == reqs[row["requirementId"]]["section"], "Section mapping conflicts with its requirement")
        mappings[row["requirementId"]] = row
    tx.require(set(mappings) == set(reqs), "Requirement-section extraction is incomplete")
    lines = source.splitlines()
    covered, mapped = set(), set()
    for span in extraction["coverage"]:
        tx.require(isinstance(span, dict) and span.get("kind") in {"REQUIREMENT", "NON_REQUIREMENT"}, "Invalid source-coverage classification")
        exact(span, ["startLine", "endLine", "kind", "requirementIds"] if span["kind"] == "REQUIREMENT" else ["startLine", "endLine", "kind", "reason"], "Invalid source-coverage fields")
        a, b = span["startLine"], span["endLine"]
        tx.require(type(a) is int and type(b) is int and 1 <= a <= b <= len(lines), "Invalid source-coverage range")
        indices = set(range(a, b + 1)); tx.require(not indices & covered, "Overlapping source-coverage ranges"); covered |= indices
        if span["kind"] == "NON_REQUIREMENT":
            string(span["reason"])
        else:
            refs = span["requirementIds"]
            tx.require(isinstance(refs, list) and refs and len(set(refs)) == len(refs) and set(refs) <= set(reqs), "Source coverage names missing requirement extraction")
            body = "\n".join(lines[a - 1:b])
            for ref in refs:
                tx.require(ref not in mapped and reqs[ref]["quote"] in body and reqs[ref]["section"] in body
                           and a <= mappings[ref]["line"] <= b and reqs[ref]["quote"] in lines[mappings[ref]["line"] - 1], "Source quote/section/line coverage is inconsistent")
                mapped.add(ref)
    tx.require({index for index, line in enumerate(lines, 1) if line.strip()} <= covered and mapped == set(reqs), "Source line or requirement coverage is incomplete")
    return reqs, bis, acs


QUALIFIED = ST + "PENDING/qualified/"
TITLE = "# Proposed qualified Source Truth"


def stage_input(root, name, data, authority):
    """Operator supplies already lawfully read bytes. Never dereference a document path."""
    root = tx.root_path(root)
    tx.require(isinstance(data, bytes) and 0 < len(data) <= tx.MAX_ARTIFACT, "Invalid custody bytes")
    tx.require(isinstance(name, str) and not re.fullmatch(r"(?i:con|nul|prn|aux|com[0-9]|lpt[0-9])[.].*", name)
               and re.fullmatch(r"[A-Za-z0-9_-]{1,64}[.](txt|md|json)", name), "Invalid staging name")
    exact(authority, ["action", "root", "name", "sha256", "origin", "approvedBy", "reference"], "Exact staging decision required")
    tx.require(authority["action"] == "STAGE_ONLY" and authority["root"] == str(root)
               and authority["name"] == name and authority["sha256"] == tx.digest(data)
               and all(tx.resolved_declaration(authority[k]) for k in ("origin", "approvedBy", "reference")),
               "Incorrect staging scope or provenance")
    reference = QUALIFIED + tx.fingerprint(authority) + "/" + name
    with tx._mutex(root):
        tx.guard.check(root)
        director_state(root)
        path = tx.guard.safe_path(root, reference)
        path.parent.mkdir(parents=True, exist_ok=True)
        tx.require(not path.exists(), "Stage already exists")
        tx._new(path, data)
        tx.require(tx.observed(root, reference) == authority["sha256"], "Custody verification failed")
    return reference


def synthesis(q):
    """Canonical UTF-8 proposal. The annex is evidence and exclusions, never implementation scope."""
    lines = [TITLE, "Only the listed scope may be promoted under the matching Gate 1 decision."]
    for item in q["scope"]:
        lines.append(item["id"] + ": " + item["statement"])
    lines.append("Review annex (non-normative): " + json.dumps(q, ensure_ascii=True, sort_keys=True, separators=(",", ":")))
    return ("\n".join(lines) + "\n").encode()


def qualified_inputs(root, request, source_bytes, reqs, acs):
    pin = request["candidateStage"]
    exact(pin, ["action", "root", "name", "sha256", "origin", "approvedBy", "reference"], "Missing candidate custody")
    tx.require(pin["action"] == "STAGE_ONLY" and pin["name"] == "candidate.md" and pin["root"] == str(root)
               and pin["sha256"] == request["sourceSha256"]
               and request["sourcePath"] == QUALIFIED + tx.fingerprint(pin) + "/candidate.md"
               and all(tx.resolved_declaration(pin[k]) for k in ("origin", "approvedBy", "reference")),
               "Candidate provenance mismatch")
    q = request["qualification"]
    exact(q, ["originals", "evidence", "coverage", "scope", "candidateId", "review"], "Incomplete qualification")
    tx.require(tx.resolved_declaration(q["review"]) and tx.resolved_declaration(q["candidateId"])
               and source_bytes == synthesis(q), "Unreviewed or changed synthesis")
    watches, material, evidence = set(), set(), set()
    for group in ("originals", "evidence"):
        tx.require(isinstance(q[group], list) and q[group], "Missing originals or discovery")
        for pin in q[group]:
            exact(pin, ["action", "root", "name", "sha256", "origin", "approvedBy", "reference"], "Invalid custody pin")
            tx.require(pin["action"] == "STAGE_ONLY" and pin["root"] == str(root)
                       and all(tx.resolved_declaration(pin[k]) for k in ("origin", "reference", "approvedBy"))
                       and re.fullmatch(r"[A-Za-z0-9_-]+[.](txt|md|json)", pin["name"]), "Invalid staging identity")
            path = QUALIFIED + tx.fingerprint(pin) + "/" + pin["name"]
            raw = tx.read(root, path)
            tx.require(raw and tx.digest(raw) == pin["sha256"] and path not in watches, "Missing or altered custody")
            watches.add(path)
            if group == "originals":
                lines = raw.decode("utf-8-sig").splitlines()
                material.update(path + "#" + str(i) for i, line in enumerate(lines, 1) if line.strip())
            else:
                evidence.add(path)
    approved = {item["id"] for item in q["scope"]}
    tx.require(approved == set(reqs) and len(approved) == len(q["scope"]), "Approved scope differs from extraction")
    links = {k: set() for k in approved}
    seen = set()
    for row in q["coverage"]:
        exact(row, ["origin", "targets", "status", "reason", "decision", "evidence", "compatibility", "feasibility"], "Invalid qualification row")
        origin = row["origin"]
        tx.require(origin in material and origin not in seen, "Unknown or repeated original locator")
        seen.add(origin)
        for key in ("reason", "decision", "compatibility", "feasibility"):
            string(row[key])
        tx.require(row["evidence"] and set(row["evidence"]) <= evidence, "Unbound investigation")
        status, targets = row["status"], row["targets"]
        tx.require(isinstance(targets, list) and len(targets) == len(set(targets)), "Invalid derived relationships")
        if status in ("RESOLVED", "DUPLICATE", "SPLIT", "MERGED"):
            tx.require(targets and set(targets) <= approved and tx.resolved_declaration(row["decision"])
                       and (status != "SPLIT" or len(targets) >= 2), "Unresolved or dangling approved mapping")
            for target in targets:
                links[target].add(origin)
        else:
            tx.require(status in ("CONFLICT", "AMBIGUOUS", "INFEASIBLE", "DEFERRED", "NON_MATERIAL")
                       and not targets, "Excluded input cannot authorize implementation")
    tx.require(material == seen and all(links.values()), "Incomplete original or reverse coverage")
    for row in q["coverage"]:
        if row["status"] in ("DUPLICATE", "MERGED"):
            tx.require(all(len(links[k]) > 1 for k in row["targets"]), "Uncorroborated merge or duplicate")
    for i, item in enumerate(q["scope"], 3):
        exact(item, ["id", "statement", "criteria", "dependencies", "constraints", "assumptions", "evidence", "origins"], "Incomplete approved scope")
        key = item["id"]
        for field in ("statement", "dependencies", "constraints", "assumptions"):
            string(item[field])
        tx.require(set(item["origins"]) == links[key] and item["evidence"] and set(item["evidence"]) <= evidence
                   and item["statement"] == reqs[key]["description"] == reqs[key]["quote"]
                   and item["criteria"] == [x["criterion"] for x in acs.values() if x["requirementId"] == key]
                   and any(m["requirementId"] == key and m["line"] == i for m in request["extraction"]["mappings"]),
                   "Scope and derived records disagree")
    watches.add("15_COMMANDS_AND_DRIVERS/COMMAND_REGISTRY.md")
    return watches



def plan_promotion(root, request):
    root = tx.root_path(root)
    qualified = request.get("schemaVersion") == 2
    exact(request, (["qualification", "candidateStage"] if qualified else []) + ["schemaVersion", "operationId", "sourcePath", "sourceName", "sourceVersion", "sourceSha256", "documentType", "timestamp", "approvalReference", "ids", "contextRef", "supersedes", "extraction"], "Invalid promotion request fields")
    tx.require(type(request["schemaVersion"]) is int and request["schemaVersion"] in (1, 2), "Unsupported promotion request schema")
    tx.require(isinstance(request["sourcePath"], str) and request["sourcePath"].startswith(ST), "Approved source must be an explicit root-local source artifact")
    tx.require(isinstance(request["sourceName"], str) and re.fullmatch(r"[A-Za-z0-9_-]+\.(?:md|txt)", request["sourceName"]), "Unsupported immutable source filename")
    version = request["sourceVersion"]
    tx.require(isinstance(version, str) and re.fullmatch(r"SOURCE_TRUTH_V\d+(?:\.\d+)*", version), "Invalid source version")
    source_bytes = tx.read(root, request["sourcePath"])
    tx.require(source_bytes and tx.digest(source_bytes) == request["sourceSha256"], "Approved source identity changed")
    try:source = source_bytes.decode("utf-8-sig")
    except UnicodeError:raise tx.OperationError("Mechanical source verification supports UTF-8 text") from None
    tx.require(source.strip(), "Source is empty")
    if qualified:
        tx.require(request["sourcePath"].startswith(QUALIFIED) and request["sourcePath"].endswith("/candidate.md"),
                   "Expected staged qualified candidate")
    else:
        tx.require(not source.startswith(TITLE) and not request["sourcePath"].casefold().startswith(QUALIFIED.casefold()),
                   "Qualified sources require scoped review")
    string(request["documentType"]); string(request["timestamp"]); string(request["approvalReference"], 256)
    tx.require(tx.resolved_declaration(request["approvalReference"]), "The Gate 1 reference must be an explicit resolved declaration")
    tx.require(request["documentType"] in {"Requirements Document", "Design Specification", "Architecture Decision Record (ADR)", "API Contract", "Business Requirements Document (BRD)", "User Story Set"}, "Unsupported canonical source document type")
    try:datetime.fromisoformat(request["timestamp"])
    except ValueError:raise tx.OperationError("Promotion timestamp must be explicitly valid ISO8601") from None
    ids = request["ids"]
    exact(ids, ["decision", "intake", "evidence", "delta", "handoff"], "Promotion record identities must be explicit")
    for key, prefix in [("decision", "DEC"), ("intake", "INT"), ("evidence", "ER"), ("delta", "CD"), ("handoff", "HO")]:identity(ids[key], prefix)
    state = director_state(root)
    identity_headers = op.headers(document(root, DL + "DIRECTOR_IDENTITY.md").replace("\r\n", "\n"), ["HUMAN_OWNER", "ROLE", "WORKCELL_TYPE"])
    tx.require(identity_headers["ROLE"] == "Director" and identity_headers["WORKCELL_TYPE"] == "Director Lane" and identity_headers["HUMAN_OWNER"] != "NONE", "Director identity is not initialized")
    existing = {key: rows(root, key) for key in TABLES}
    tx.require(version not in {row["Version"] for row in existing["versions"]}, "Version is already registered; no new promotion or authority replay")
    watches = set(GOVERNING) | {request["sourcePath"], DL + "WORKCELL_REGISTRY.md", DL + "LANE_ASSIGNMENT_MATRIX.md"}
    if state["SourceTruthVersion"] == "NONE":
        tx.require(state["CurrentPhase"] == "INITIALIZED" and not existing["versions"] and request["contextRef"] is None and request["supersedes"] is None,
                   "First-promotion basis is exhausted or inapplicable")
        tx.require(not any(row["Classification"] == "Source Truth Promotion" for row in existing["intake"])
                   and not any(re.search(r"promot", row["Decision"], re.I) for row in existing["decisions"])
                   and not any(row["Status"] != "DRAFT" for key in ["requirements", "businessItems", "acceptanceCriteria"] for row in existing[key]),
                   "Recorded promotion/accepted work history excludes a fresh first-promotion basis")
        tx.require(not any(folder.is_dir() and re.fullmatch(r"SOURCE_TRUTH_V\d+(?:\.\d+)*", folder.name) for folder in (root / ST).iterdir()),
                   "Unexplained source-version history excludes bootstrap")
        tx.require(not op.registry(root) and not op.table(document(root, DL + "LANE_ASSIGNMENT_MATRIX.md"), "Assignment Matrix", ["BI-ID", "Status"]), "Initial basis cannot include existing assignments/workcells")
        for directory in ["ACTIVE", "CONSUMED", "ARCHIVE"]:
            folder = root / "06_HANDOFFS" / directory
            tx.require(folder.is_dir(), "Handoff history is unavailable")
            tx.require(not any("HANDOFF_ID:" in file.read_text('utf-8') for file in folder.glob('*.md') if file.name != 'README.md'), "Handoff history prevents a new first-promotion basis")
    else:
        current = state["SourceTruthVersion"]
        tx.require(request["supersedes"] == current and [row["Version"] for row in existing["versions"] if row["Status"] == "ACTIVE"] == [current], "Prior active source registration is inconsistent")
        prior = next(row for row in existing["versions"] if row["Version"] == current)
        prior_path = prior["Document Name"]
        expected = re.findall(r"\bSHA256=([a-f0-9]{64})\b", prior["Key Changes"])
        tx.require(prior_path.startswith(ST + current + "/") and len(expected) == 1 and tx.observed(root, prior_path) == expected[0],
                   "Current source identity is unverified; no new promotion may hide an incomplete prior source")
        tx.require(isinstance(request["contextRef"], str), "Later promotion requires ordinary current context")
        freshness = op.verify_context_freshness(root, request["contextRef"], [ST + "SOURCE_TRUTH_VERSION_LOG.md", prior_path])
        watches |= set(freshness["verified_paths"]) | {request["contextRef"], prior_path}
    reqs, bis, acs = validate_extraction(request["extraction"], source)
    if qualified:
        watches |= qualified_inputs(root, request, source_bytes, reqs, acs)
    prior_ids = [row[TABLES[key][3]] for key in ["requirements", "businessItems", "acceptanceCriteria"] for row in existing[key]]
    reviewed = request["extraction"]["reviewedExistingIds"]
    tx.require(len(reviewed) == len(set(reviewed)) and set(reviewed) == set(prior_ids), "Existing-record comparison inventory is incomplete")
    for key, candidates, text_key, old_key in [("requirements", reqs, "description", "Description"), ("businessItems", bis, "description", "Description"), ("acceptanceCriteria", acs, "criterion", "Criterion")]:
        id_key = TABLES[key][3]
        for candidate in candidates.values():
            for prior in existing[key]:
                duplicate = " ".join(prior[old_key].casefold().split()) == " ".join(candidate[text_key].casefold().split())
                tx.require(not duplicate or prior[id_key] == candidate["id"], "Existing behavior has a different identifier; explicit extension review is required")
    preserved = ST + version + "/" + request["sourceName"]
    tx.require(tx.observed(root, preserved) is None, "Immutable source destination already exists")
    for directory in ["ACTIVE", "CONSUMED", "ARCHIVE"]:
        for file in (root / "06_HANDOFFS" / directory).glob("*.md"):
            if file.name != 'README.md':
                tx.require(not re.search(r'^HANDOFF_ID:\s*'+re.escape(ids['handoff'])+r'\s*$', file.read_text('utf-8'), re.M), "Handoff identity already exists or is terminal")
    er = DL + "EVIDENCE/" + ids["evidence"] + ".md"
    cd = "10_CONTEXT_ECONOMY/CONTEXT_DELTAS/" + ids["delta"] + ".md"
    ho = "06_HANDOFFS/ACTIVE/" + ids["handoff"] + ".md"
    tx.require(all(tx.observed(root, reference) is None for reference in [er, cd, ho]), "Completion record identity already exists")
    question_ids = {row['id'] for row in request['extraction']['questions']}
    quotes = lambda row: _review(row, source, question_ids)
    writes = {preserved: source_bytes}
    writes[TABLES["requirements"][0]] = append_rows(root, "requirements", [{
        "REQ-ID": ref, "Section": row["section"], "Description": row["description"], "Priority": row["priority"],
        "Source Document": preserved, "Source Version": version, "Status": "DRAFT", "Notes": "Kind: " + row["kind"] + "; " + quotes(row)} for ref, row in reqs.items()])
    writes[TABLES["businessItems"][0]] = append_rows(root, "businessItems", [{
        "BI-ID": ref, "Title": row["title"], "Description": row["description"], "Linked REQ-IDs": ", ".join(row["requirementIds"]),
        "Domain": row["domain"], "Priority": row["priority"], "Status": "DRAFT", "Notes": version + "; " + quotes(row)} for ref, row in bis.items()])
    writes[TABLES["acceptanceCriteria"][0]] = append_rows(root, "acceptanceCriteria", [{
        "AC-ID": ref, "REQ-ID": row["requirementId"], "Criterion": row["criterion"], "Test Type": row["testType"],
        "Status": "DRAFT", "Verified By": "NONE", "Notes": "BI links: " + ", ".join(row["businessItemIds"]) + "; " + version + "; " + quotes(row)} for ref, row in acs.items()])
    writes[TABLES["mappings"][0]] = append_rows(root, "mappings", [{
        "REQ-ID": row["requirementId"], "Document": preserved, "Section": row["section"], "Page/Line": str(row["line"]),
        "Section Title": row["title"], "Summary": row["summary"], "Notes": version} for row in request["extraction"]["mappings"]])
    for key in ["requirements", "businessItems", "acceptanceCriteria", "mappings"]:
        reference = TABLES[key][0]
        writes[reference] = source_header(writes[reference], version, state["SourceTruthVersion"])
    writes[TABLES["questions"][0]] = append_rows(root, "questions", [{
        "OQ-ID": row["id"], "Question": row["question"], "Raised By Role": "Director Lane", "Priority": row["priority"],
        "Source Reference": row["sourceReference"], "Resolution": "NONE", "Status": "OPEN", "Resolved By": "NONE", "Resolved Date": "NONE"} for row in request["extraction"]["questions"]])
    writes[TABLES["decisions"][0]] = append_rows(root, "decisions", [{
        "DEC-ID": ids["decision"], "Decision": "Reserve exact source promotion " + version, "Rationale": "Existing Gate 1 scoped declaration is sealed in operation approval.json", "Made By": identity_headers["HUMAN_OWNER"] + " / Director Lane", "Date": request["timestamp"],
        "Affects": request["operationId"] + ", " + version, "Alternatives Considered": "No unapproved mutation", "Status": "ACTIVE", "Notes": "Gate 1 reference: " + request["approvalReference"] + "; completion is valid only through the matching durable operation commit"}])
    writes[TABLES["intake"][0]] = append_rows(root, "intake", [{
        "INT-ID": ids["intake"], "Received Date": request["timestamp"], "Source": identity_headers["HUMAN_OWNER"], "Request Summary": "Promote exact source " + version, "Classification": "Source Truth Promotion", "Routed To": "Context Steward", "Status": "ROUTED", "Notes": request["operationId"] + "; " + er + "; valid only when operation is COMMITTED"}])
    version_bytes = append_rows(root, "versions", [{
        "Version": version, "Document Name": preserved, "Document Type": request["documentType"], "Promoted By": "Director Lane", "Approval Date": request["timestamp"], "Key Changes": "SHA256=" + request["sourceSha256"] + "; approval=" + request["approvalReference"] + "; " + er + "; operation=" + request["operationId"], "Supersedes": request["supersedes"] or "NONE", "Status": "ACTIVE"}])
    if request["supersedes"]:
        text = version_bytes.decode("utf-8")
        count = 0; modified = []
        for line in text.splitlines(keepends=True):
            if line.lstrip().startswith("|") and op.split_row(line)[0] == request["supersedes"]:
                tx.require(op.split_row(line)[-1] == "ACTIVE", "Prior source status changed")
                line, found = re.subn(r"\bACTIVE(?=\s*\|\s*$)", "SUPERSEDED", line); count += found
            modified.append(line)
        tx.require(count == 1, "Prior version status transition is ambiguous")
        version_bytes = "".join(modified).encode("utf-8")
    writes[TABLES["versions"][0]] = version_bytes
    evidence = f"# Source promotion evidence\nEVIDENCE_ID: {ids['evidence']}\nOPERATION_ID: {request['operationId']}\nSOURCE_TRUTH_VERSION: {version}\nSOURCE_SHA256: {request['sourceSha256']}\nSOURCE_ARTIFACT: {preserved}\nGATE_1_REFERENCE: {request['approvalReference']}\n\nRequired records: {', '.join([*reqs, *bis, *acs])}\nCompared candidate/existing pairs: {(len(reqs)+len(bis)+len(acs))*len(prior_ids)}\nAll source-line coverage and quotes are structurally checked. Semantic review and Human identity are trusted inputs, not mechanically proven.\nThis prepared evidence is completion evidence only when the matching operation commit and HEAD verify. No QA, milestone or work authority is granted.\n"
    evidence += "\n## Initial state and governing inputs\n" + tx.encoded({"initialControlPlane": state, "governingHashes": {reference: tx.observed(root, reference) for reference in GOVERNING},
        "sourceVersionHistoryRows": len(existing["versions"]), "intakeHistoryRows": len(existing["intake"]),
        "decisionHistoryRows": len(existing["decisions"]), "firstPromotionBasis": state["SourceTruthVersion"] == "NONE"}).decode("utf-8")
    if qualified:
        evidence += "\n## Exact qualification and exclusions\n" + tx.encoded(request["qualification"]).decode()
    writes[er] = evidence.encode("utf-8")
    writes[cd] = f"# Context delta\nCONTEXT_DELTA_ID: {ids['delta']}\nOPERATION_ID: {request['operationId']}\nSOURCE_TRUTH_VERSION: {version}\nEVIDENCE_REFERENCE: {er}\n\nExact approved source registration and extraction change. Ordinary context must be refreshed after committed promotion.\n".encode("utf-8")
    writes[ho] = f"# HANDOFF\nSTATUS: ACTIVE\nHANDOFF_ID: {ids['handoff']}\nFROM_WORKCELL: Director Lane\nTO_WORKCELL / TO_LANE: Context Steward\nSOURCE_TRUTH_VERSION: {version}\nCONTEXT_PACK_REFERENCE: {request['contextRef'] or 'NONE'}\nDATE_EMITTED: {request['timestamp']}\n\n## Work Completed\nPromotion is complete only when matching operation commit verifies.\n\n## Evidence Attached\n{er}\n\n## Contracts Impacted\nNo contracts impacted.\n\n## Open Items\nPrepare fresh ordinary context only; do not execute product work.\n\n## Risks\nTrusted declarations and local filesystem limitations remain.\n\n## Blockers\nNo blockers asserted.\n\n## Next Action Suggested\nGenerate context pack for source promotion review.\n\n## Context Delta Reference\nCONTEXT_DELTA_ID: {ids['delta']}\n".encode("utf-8")
    writes[tx.CP] = update_control_plane(root, {"SourceTruthVersion": version, "CurrentPhase": "SOURCE_TRUTH_READY", "ExecutionReadiness": "NEEDS_CONTEXT", "CurrentAuthority": "Context Steward", "LastAction": "Promote " + version + " [" + request["operationId"] + "]", "LastContextDelta": ids["delta"], "NextExpectedAction": "Generate context pack for source promotion review"})
    facts = {"sourcePath": request["sourcePath"], "sourceSha256": request["sourceSha256"], "sourceVersion": version,
             "extractionSha256": tx.fingerprint(request["extraction"]), "requestSha256": tx.fingerprint(request),
             "expectedControlPlaneSha256": tx.observed(root, tx.CP), "contextRef": request["contextRef"], "ids": ids,
             "approvalReference": request["approvalReference"], "initialControlPlane": state,
             "candidateRequirementIds": sorted(reqs), "candidateBusinessItemIds": sorted(bis), "candidateAcceptanceIds": sorted(acs),
             "initialBasis": state["SourceTruthVersion"] == "NONE", "semanticCompleteness": "SUPPLIED_REVIEW_NOT_MACHINE_PROVEN",
             "request": json.loads(tx.encoded(request))}
    return tx.make_plan(root, request["operationId"], "SOURCE_PROMOTION", writes, watches, facts, list(writes),
                        ["06_HANDOFFS/ACTIVE", "06_HANDOFFS/CONSUMED", "06_HANDOFFS/ARCHIVE"])
