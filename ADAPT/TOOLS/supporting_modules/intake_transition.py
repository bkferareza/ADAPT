"""Bounded gap-routing intake using the source-promotion recovery engine.

This adapter declares the whole transition before writing. It cannot reconstruct
unknown legacy obligations or turn context preparation into execution authority.
"""
from datetime import datetime
import json
import re

try:
    from . import guarded_operations as tx
    from . import source_promotion as source
except ImportError:
    import guarded_operations as tx
    import source_promotion as source

GAP_TABLE = ("02_DIRECTOR_LANE/GAP_REGISTER.md", "Gap Register",
             ["GAP-ID", "Type", "Severity", "Title", "Description", "Raised By", "Raised Date",
              "Blocking Item", "Routed To", "Routed Date", "Status", "Resolution", "Resolved Date"], "GAP-ID")
GAP_TYPES = {10: "GAP-T10 Decision Gap", 11: "GAP-T11 Context Gap", 12: "GAP-T12 Evidence Gap",
             13: "GAP-T13 Authority Gap", 14: "GAP-T14 Framework Gap"}
ROUTES = {"Context Steward", "Director Lane", "Human Owner", "Framework Maintainer"}


def plan_transition(root, request):
    """Plan one Director gap intake, with explicit gaps and two scoped handoffs."""
    root = tx.root_path(root)
    source.exact(request, ["schemaVersion", "operationId", "timestamp", "approvalReference", "sourceVersion",
                           "sourceSha256", "contextRef", "intake", "decision", "evidence", "delta", "gaps",
                           "handoffs", "nextExpectedAction"], "Invalid intake-transition request fields")
    tx.require(type(request["schemaVersion"]) is int and request["schemaVersion"] == 1, "Unsupported intake request schema")
    for key in ["timestamp", "approvalReference", "sourceVersion", "sourceSha256", "contextRef", "nextExpectedAction"]:
        source.string(request[key])
    tx.require(tx.resolved_declaration(request["approvalReference"]), "Explicit scoped Director approval reference is required")
    try:
        datetime.fromisoformat(request["timestamp"])
    except ValueError:
        raise tx.OperationError("Intake timestamp must be valid ISO8601") from None
    state = source.director_state(root)
    tx.require(state["SourceTruthVersion"] == request["sourceVersion"] != "NONE",
               "Intake requires the current registered source")
    identity = source.op.headers(source.document(root, source.DL + "DIRECTOR_IDENTITY.md").replace("\r\n", "\n"),
                                 ["HUMAN_OWNER", "ROLE", "WORKCELL_TYPE"])
    tx.require(identity["ROLE"] == "Director" and identity["WORKCELL_TYPE"] == "Director Lane"
               and tx.resolved_declaration(identity["HUMAN_OWNER"]), "Director identity is not initialized")
    versions = source.rows(root, "versions")
    active = [row for row in versions if row["Status"] == "ACTIVE"]
    tx.require(len(active) == 1 and active[0]["Version"] == request["sourceVersion"], "Current source registration is inconsistent")
    current = active[0]
    registered_hashes = re.findall(r"\bSHA256=([a-f0-9]{64})\b", current["Key Changes"])
    source_path = current["Document Name"]
    tx.require(source_path.startswith(source.ST + request["sourceVersion"] + "/")
               and registered_hashes == [request["sourceSha256"]]
               and tx.observed(root, source_path) == request["sourceSha256"], "Current approved source identity changed")
    freshness = source.op.verify_context_freshness(root, request["contextRef"],
                                                  [source.ST + "SOURCE_TRUTH_VERSION_LOG.md", source_path])
    watches = set(source.GOVERNING) | set(freshness["verified_paths"]) | {
        source.ST + "SOURCE_TRUTH_VERSION_LOG.md", source_path, request["contextRef"]}

    for key, fields, prefix in [("intake", ["id", "source", "summary"], "INT"),
                                ("decision", ["id", "summary", "rationale"], "DEC"),
                                ("evidence", ["id", "summary"], "ER"), ("delta", ["id", "summary"], "CD")]:
        source.exact(request[key], fields, "Invalid declared intake record")
        source.identity(request[key]["id"], prefix)
        for value in request[key].values():
            source.string(value)
    tx.require(isinstance(request["gaps"], list) and 1 <= len(request["gaps"]) <= 100,
               "One to one hundred explicit mandatory gaps are required")
    gaps, gap_ids = [], set()
    for gap in request["gaps"]:
        source.exact(gap, ["id", "type", "severity", "title", "description", "blockingItem", "routedTo"], "Invalid mandatory gap record")
        tx.require(type(gap["type"]) is int and gap["type"] in GAP_TYPES
                   and isinstance(gap["id"], str) and re.fullmatch(r"GAP-T" + str(gap["type"]) + r"-\d{3,6}", gap["id"])
                   and gap["id"] not in gap_ids, "Invalid, duplicate or mismatched gap identity")
        for key in set(gap) - {"type"}:
            source.string(gap[key])
        tx.require(gap["severity"] in {"BLOCKING", "HIGH", "MEDIUM", "LOW"} and gap["routedTo"] in ROUTES
                   and tx.resolved_declaration(gap["blockingItem"]), "Gap severity, route or named blocking item is invalid")
        tx.require(gap["type"] != 14 or gap["routedTo"] == "Framework Maintainer", "Framework gaps require Framework Maintainer escalation")
        gap_ids.add(gap["id"])
        gaps.append({"GAP-ID": gap["id"], "Type": GAP_TYPES[gap["type"]], "Severity": gap["severity"],
                     "Title": gap["title"], "Description": gap["description"], "Raised By": "Director Lane",
                     "Raised Date": request["timestamp"], "Blocking Item": gap["blockingItem"], "Routed To": gap["routedTo"],
                     "Routed Date": request["timestamp"], "Status": "OPEN", "Resolution": "NONE", "Resolved Date": "NONE"})
    prior_gaps = source.rows(root, "gaps", GAP_TABLE)
    expected_before_gaps = sorted(row["GAP-ID"] for row in prior_gaps if row["Status"] == "OPEN" and row["Blocking Item"] not in {"", "NONE"})
    recorded_gaps = [] if state["ActiveGaps"] == "NONE" else [value.strip() for value in state["ActiveGaps"].split(",")]
    tx.require(len(recorded_gaps) == len(set(recorded_gaps)) and sorted(recorded_gaps) == expected_before_gaps,
               "Current gap register and Control Plane disagree; a new intake may not hide missing prior records")
    tx.require(not gap_ids & {row["GAP-ID"] for row in prior_gaps}, "Gap identity already exists; no implicit extension or overwrite")
    for key, record in [("decisions", request["decision"]), ("intake", request["intake"])]:
        tx.require(record["id"] not in {row[source.TABLES[key][3]] for row in source.rows(root, key)}, "Intake or decision identity already exists")

    tx.require(isinstance(request["handoffs"], list) and len(request["handoffs"]) == 2, "Two explicit completion handoffs are mandatory")
    handoff_ids, handoffs = set(), {}
    for handoff in request["handoffs"]:
        source.exact(handoff, ["id", "toLane", "summary"], "Invalid declared handoff")
        source.identity(handoff["id"], "HO")
        for value in handoff.values():
            source.string(value)
        tx.require(handoff["id"] not in handoff_ids and handoff["toLane"] in ROUTES - {"Director Lane"},
                   "Duplicate, self-addressed or unsupported handoff route")
        handoff_ids.add(handoff["id"])
        for folder in ["ACTIVE", "CONSUMED", "ARCHIVE"]:
            directory = tx.guard.safe_path(root, "06_HANDOFFS/" + folder)
            tx.require(directory.is_dir(), "Handoff lifecycle history is unavailable")
            for file in directory.glob("*.md"):
                if file.name != "README.md":
                    body = source.document(root, file.relative_to(root).as_posix())
                    tx.require(not re.search(r"^HANDOFF_ID:\s*" + re.escape(handoff["id"]) + r"\s*$", body, re.M),
                               "Handoff identity is already active or terminal")
        reference = "06_HANDOFFS/ACTIVE/" + handoff["id"] + ".md"
        tx.require(tx.observed(root, reference) is None, "Handoff destination already exists")
        handoffs[reference] = handoff
    tx.require(sum(row["toLane"] == "Context Steward" for row in request["handoffs"]) == 1,
               "Exactly one handoff must request fresh context; neither handoff authorizes downstream execution")
    er = source.DL + "EVIDENCE/" + request["evidence"]["id"] + ".md"
    cd = "10_CONTEXT_ECONOMY/CONTEXT_DELTAS/" + request["delta"]["id"] + ".md"
    tx.require(all(tx.observed(root, reference) is None for reference in [er, cd]), "Evidence or delta identity already exists")
    operation = request["operationId"]
    approval = request["approvalReference"]
    writes = {
        source.TABLES["decisions"][0]: source.append_rows(root, "decisions", [{
            "DEC-ID": request["decision"]["id"], "Decision": request["decision"]["summary"],
            "Rationale": request["decision"]["rationale"], "Made By": identity["HUMAN_OWNER"] + " / Director Lane",
            "Date": request["timestamp"], "Affects": operation + "; " + ", ".join(sorted(gap_ids)),
            "Alternatives Considered": "No unapproved mutation", "Status": "ACTIVE",
            "Notes": "Scoped declaration: " + approval + "; completion requires matching operation commit"}]),
        source.TABLES["intake"][0]: source.append_rows(root, "intake", [{
            "INT-ID": request["intake"]["id"], "Received Date": request["timestamp"], "Source": request["intake"]["source"],
            "Request Summary": request["intake"]["summary"], "Classification": "Gap Routing", "Routed To": "Director Lane",
            "Status": "COMPLETE", "Notes": operation + "; " + er + "; valid only when operation is COMMITTED"}]),
        GAP_TABLE[0]: source.append_rows(root, "gaps", gaps, GAP_TABLE)}
    obligation_ids = [request[key]["id"] for key in ["decision", "intake", "evidence", "delta"]] + sorted(gap_ids) + sorted(handoff_ids)
    writes[er] = (f"# Gap-routing evidence\nEVIDENCE_ID: {request['evidence']['id']}\nOPERATION_ID: {operation}\n"
                  f"SOURCE_TRUTH_VERSION: {request['sourceVersion']}\nSOURCE_SHA256: {request['sourceSha256']}\n"
                  f"APPROVAL_REFERENCE: {approval}\n\n{request['evidence']['summary']}\n\n"
                  f"Mandatory records: {', '.join(obligation_ids)}\n"
                  "Completion is valid only when the matching operation commit and HEAD verify.\n"
                  "This is an intake and routing record; it grants no product, governance, QA or gap-resolution authority.\n").encode("utf-8")
    writes[cd] = (f"# Context delta\nCONTEXT_DELTA_ID: {request['delta']['id']}\nOPERATION_ID: {operation}\n"
                  f"SOURCE_TRUTH_VERSION: {request['sourceVersion']}\nEVIDENCE_REFERENCE: {er}\n\n{request['delta']['summary']}\n"
                  "Prepare fresh ordinary context after the committed transition.\n").encode("utf-8")
    for reference, handoff in handoffs.items():
        writes[reference] = (f"# HANDOFF\nSTATUS: ACTIVE\nHANDOFF_ID: {handoff['id']}\nFROM_WORKCELL: Director Lane\n"
                             f"TO_WORKCELL / TO_LANE: {handoff['toLane']}\nSOURCE_TRUTH_VERSION: {request['sourceVersion']}\n"
                             f"CONTEXT_PACK_REFERENCE: {request['contextRef']}\nDATE_EMITTED: {request['timestamp']}\n\n"
                             "## Work Completed\nIntake routing is complete only when the matching operation commit verifies.\n\n"
                             f"## Evidence Attached\n{er}\n\n## Contracts Impacted\nNo contract changes authorized.\n\n"
                             f"## Open Items\n{handoff['summary']}\n\n## Risks\nPrepared records alone are not completion.\n\n"
                             "## Blockers\nNamed gaps remain open; no resolution is asserted.\n\n"
                             f"## Next Action Suggested\n{handoff['summary']}\n\n## Context Delta Reference\nCONTEXT_DELTA_ID: {request['delta']['id']}\n"
                             "\nThis handoff requests context preparation or supervised escalation only; downstream execution needs its own current authority.\n").encode("utf-8")
    writes[tx.CP] = source.update_control_plane(root, {
        "ActiveGaps": ", ".join(sorted(set(expected_before_gaps) | gap_ids)), "ExecutionReadiness": "NEEDS_CONTEXT",
        "CurrentAuthority": "Context Steward", "LastAction": "Route intake " + request["intake"]["id"] + " [" + operation + "]",
        "LastContextDelta": request["delta"]["id"], "NextExpectedAction": request["nextExpectedAction"]})
    facts = {"request": json.loads(tx.encoded(request)), "requestSha256": tx.fingerprint(request),
             "approvalReference": approval, "initialControlPlane": state, "sourceSha256": request["sourceSha256"],
             "contextRef": request["contextRef"], "requiredRecordIds": obligation_ids, "requiredGapIds": sorted(gap_ids),
             "preparationAuthorizesExecution": False}
    return tx.make_plan(root, operation, "INTAKE_TRANSITION", writes, watches, facts, list(writes),
                        ["06_HANDOFFS/ACTIVE", "06_HANDOFFS/CONSUMED", "06_HANDOFFS/ARCHIVE"])
