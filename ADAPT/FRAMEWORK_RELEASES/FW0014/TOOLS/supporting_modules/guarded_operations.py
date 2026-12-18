"""One local recoverable multi-artifact commit protocol, not multi-file atomicity.

The durable OWNER is never removed on failure. A separate OS-held mutex prevents
recovery racing a live writer. Exact scoped approval remains a trusted declaration;
these tools do not authenticate a person or confer governance authority.
"""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import uuid

try:
    from . import operation_guard as guard
except ImportError:
    import operation_guard as guard

MAX_ARTIFACT = 2 * 1024 * 1024
MAX_MANIFEST = 512 * 1024
CP = "02_DIRECTOR_LANE/PROJECT_CONTROL_PLANE.md"
META = guard.META_DIR


class OperationError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise OperationError(message)


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def digest(value):
    return hashlib.sha256(value).hexdigest()


def fingerprint(value):
    return digest(encoded(value))


def resolved_declaration(value):
    return (isinstance(value, str) and value == value.strip() and 0 < len(value.encode("utf-8")) <= 256
            and value.casefold() not in {"none", "n/a", "not_applicable", "pending", "unknown", "unavailable"}
            and "{{" not in value and "}}" not in value and not any(char in value for char in ["\r", "\n", "\x00"]))


def root_path(value):
    guard.safe_path(value, CP)
    return Path(value).absolute()


def read(root, reference, maximum=MAX_ARTIFACT):
    if reference == '15_COMMANDS_AND_DRIVERS/HUMAN_APPROVAL_GATES.md':
        record = json.loads((Path(root) / '.adapt-framework.json').read_text(encoding='utf-8'))
        if record.get('resolutionMode') == 'SHARED_RUNTIME':
            from adapt_mcp.shared_instance import read_contract
            data = read_contract(root, reference)
            require(len(data) <= maximum, 'Governing input exceeds limit')
            return data
    try:
        return guard.read_optional(root, reference, maximum)
    except (guard.GuardError, OSError):
        raise OperationError("Governed artifact is unavailable or unsafe") from None


def observed(root, reference):
    value = read(root, reference)
    return digest(value) if value is not None else None


def _sync_directory(path):
    if os.name != "nt":
        descriptor = os.open(path, os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)


def _new(path, data):
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    _sync_directory(path.parent)


def _allowed(path, kind):
    if path in {CP, "02_DIRECTOR_LANE/DECISION_LOG.md", "02_DIRECTOR_LANE/INTAKE_REGISTER.md"}:
        return True
    if kind == "SOURCE_PROMOTION" and (path in {
        "01_SOURCE_TRUTH/REQUIREMENTS_INDEX.md", "01_SOURCE_TRUTH/BUSINESS_ITEMS.md",
        "01_SOURCE_TRUTH/ACCEPTANCE_CRITERIA.md", "01_SOURCE_TRUTH/REQUIREMENT_SECTION_MAP.md",
        "01_SOURCE_TRUTH/OPEN_QUESTIONS.md", "01_SOURCE_TRUTH/SOURCE_TRUTH_VERSION_LOG.md"}
            or re.fullmatch(r"01_SOURCE_TRUTH/SOURCE_TRUTH_V\d+(?:\.\d+)*/[A-Za-z0-9_-]+\.(?:md|txt)", path)):
        return True
    if kind == "INTAKE_TRANSITION" and path == "02_DIRECTOR_LANE/GAP_REGISTER.md":
        return True
    return bool(re.fullmatch(r"(?:02_DIRECTOR_LANE/EVIDENCE/ER-\d+|10_CONTEXT_ECONOMY/CONTEXT_DELTAS/CD-\d+|06_HANDOFFS/ACTIVE/HO-\d+)\.md", path))


@contextmanager
def _mutex(root):
    directory = guard.safe_path(root, META)
    directory.mkdir(exist_ok=True)
    path = guard.safe_path(root, META + "/.mutex")
    descriptor = os.open(path, os.O_CREAT | os.O_RDWR | getattr(os, "O_BINARY", 0), 0o600)
    acquired = False
    try:
        if os.fstat(descriptor).st_size == 0:
            os.write(descriptor, b"0")
            os.fsync(descriptor)
        os.lseek(descriptor, 0, os.SEEK_SET)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            acquired = True
        except OSError:
            raise OperationError("A live governed writer or recovery owns this root") from None
        yield
    finally:
        if acquired:
            os.lseek(descriptor, 0, os.SEEK_SET)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(descriptor, msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(descriptor, fcntl.LOCK_UN)
        os.close(descriptor)


def _operation_ref(operation_id, suffix):
    require(isinstance(operation_id, str) and guard.OPERATION_ID.fullmatch(operation_id), "Invalid operation identity")
    return f"{META}/operations/{operation_id}/{suffix}"


def _namespace(root, reference, excluded):
    require(re.fullmatch(r"06_HANDOFFS/(?:ACTIVE|CONSUMED|ARCHIVE)", reference), "Unsupported operation namespace watch")
    directory = guard.safe_path(root, reference)
    require(directory.is_dir(), "Required handoff namespace is unavailable")
    result = {}
    entries = list(directory.iterdir())
    require(len(entries) <= 1000, "Handoff namespace exceeds its bounded inventory")
    for path in sorted(entries):
        name = path.relative_to(root).as_posix()
        guard.safe_path(root, name)
        require(path.is_file(), "Unsupported artifact in handoff namespace")
        if name not in excluded:
            result[name] = observed(root, name)
    return fingerprint(result)


def make_plan(root, operation_id, kind, writes, watches, facts, required_paths, namespace_roots=()):
    root = root_path(root)
    require(kind in {"SOURCE_PROMOTION", "INTAKE_TRANSITION"}, "Unsupported governed operation")
    _operation_ref(operation_id, "manifest.json")
    require(set(writes) == set(required_paths) and len(required_paths) == len(set(required_paths)) and CP in writes,
            "Required governed write set is incomplete or duplicated")
    require(len({name.casefold() for name in writes}) == len(writes), "Conflicting path aliases")
    common = {CP, "02_DIRECTOR_LANE/DECISION_LOG.md", "02_DIRECTOR_LANE/INTAKE_REGISTER.md"}
    if kind == "SOURCE_PROMOTION":
        common |= {"01_SOURCE_TRUTH/" + name + ".md" for name in ["REQUIREMENTS_INDEX", "BUSINESS_ITEMS", "ACCEPTANCE_CRITERIA", "REQUIREMENT_SECTION_MAP", "OPEN_QUESTIONS", "SOURCE_TRUTH_VERSION_LOG"]}
    else:
        common.add("02_DIRECTOR_LANE/GAP_REGISTER.md")
    require(common <= set(writes), "Typed operation omits a mandatory canonical artifact")
    require(sum(name.startswith("02_DIRECTOR_LANE/EVIDENCE/") for name in writes) == 1
            and sum(name.startswith("10_CONTEXT_ECONOMY/CONTEXT_DELTAS/") for name in writes) == 1
            and sum(name.startswith("06_HANDOFFS/ACTIVE/") for name in writes) == (1 if kind == "SOURCE_PROMOTION" else 2),
            "Typed operation omits mandatory completion evidence, delta or handoff")
    if kind == "SOURCE_PROMOTION":
        require(sum(bool(re.fullmatch(r"01_SOURCE_TRUTH/SOURCE_TRUTH_V\d+(?:\.\d+)*/[A-Za-z0-9_-]+\.(?:md|txt)", name)) for name in writes) == 1,
                "Source promotion requires exactly one immutable source copy")
    token = guard.check(root)
    rows = []
    def order(name):
        # Durable Director reservation precedes every other canonical write.
        return (0 if name == "02_DIRECTOR_LANE/DECISION_LOG.md" else 99 if name == CP else 1, name)
    for name in sorted(writes, key=order):
        guard.safe_path(root, name)
        require(_allowed(name, kind), "Write is outside the typed governance scope")
        content = writes[name]
        require(isinstance(content, bytes) and len(content) <= MAX_ARTIFACT, "Invalid or oversized afterimage")
        rows.append({"path": name, "before": observed(root, name), "after": digest(content)})
    guarded_inputs = {name: observed(root, name) for name in sorted(set(watches) - set(writes))}
    require(all(value is not None for value in guarded_inputs.values()), "Required input is unavailable")
    head_bytes = read(root, guard.HEAD_PATH, guard.MAX_METADATA_BYTES)
    head = guard.validate_head(guard.decode(head_bytes)) if head_bytes is not None else None
    payload = {"schemaVersion": 1, "operationId": operation_id, "kind": kind, "root": str(root),
               "rootIdentity": [root.stat().st_dev, root.stat().st_ino], "initialHeadToken": token,
               "previousSequence": head["sequence"] if head is not None else 0,
               "writes": rows, "watches": guarded_inputs, "namespaceWatches": {name: _namespace(root, name, set(writes)) for name in namespace_roots},
               "requiredPaths": sorted(required_paths), "facts": facts}
    require(len(encoded(payload)) <= MAX_MANIFEST, "Prepared manifest exceeds its bound")
    return {"payload": payload, "afterimages": writes, "planSha256": fingerprint(payload)}


def _approval(plan, approval):
    require(isinstance(approval, dict) and set(approval) == {
        "schemaVersion", "action", "operationId", "root", "planSha256", "allowedPaths", "role", "approvedBy", "approvalReference", "gate"},
        "Exact scoped approval declaration is required")
    payload = plan["payload"]
    require(type(approval["schemaVersion"]) is int and approval["schemaVersion"] == 1 and approval["action"] == "EXECUTE"
            and approval["operationId"] == payload["operationId"] and approval["root"] == payload["root"]
            and approval["planSha256"] == plan["planSha256"] and approval["role"] == "Director Lane"
            and approval["gate"] == ("GATE_1" if payload["kind"] == "SOURCE_PROMOTION" else "DIRECTOR_SCOPE")
            and approval["approvalReference"] == payload["facts"].get("approvalReference")
            and isinstance(approval["allowedPaths"], list) and sorted(approval["allowedPaths"]) == payload["requiredPaths"]
            and all(resolved_declaration(approval[key]) for key in ["approvedBy", "approvalReference"]),
            "Approval does not bind the exact operation, root, plan, role and scope")


def _plan_inputs(root, payload):
    require([root.stat().st_dev, root.stat().st_ino] == payload["rootIdentity"], "Approved operation root changed")
    for name, expected in payload["watches"].items():
        require(observed(root, name) == expected, "A sealed source, context or approval input changed")
    for name, expected in payload["namespaceWatches"].items():
        require(_namespace(root, name, set(payload["requiredPaths"])) == expected, "A required handoff namespace changed")


def prepare(root, plan, approval, *, resume=None):
    root = root_path(root)
    require(fingerprint(plan["payload"]) == plan["planSha256"], "Plan identity changed")
    _approval(plan, approval)
    payload = plan["payload"]
    require(str(root) == payload["root"], "Plan belongs to another root")
    require(set(plan["afterimages"]) == set(payload["requiredPaths"]), "Prepared afterimages are incomplete")
    with _mutex(root):
        require(guard.check(root) == payload["initialHeadToken"], "Completed-state revision changed")
        # Public callers cannot bypass the domain contract by shrinking both
        # requiredPaths and writes or constructing an arbitrary low-level Plan.
        request = payload["facts"].get("request")
        require(isinstance(request, dict), "Typed operation lacks its reviewed request obligations")
        if payload["kind"] == "SOURCE_PROMOTION":
            try:
                from .source_promotion import plan_promotion
            except ImportError:
                from source_promotion import plan_promotion
            rebuilt = plan_promotion(root, request)
        else:
            try:
                from .intake_transition import plan_transition
            except ImportError:
                from intake_transition import plan_transition
            rebuilt = plan_transition(root, request)
        require(rebuilt["planSha256"] == plan["planSha256"], "Typed operation no longer matches its complete domain obligations")
        _plan_inputs(root, payload)
        for row in payload["writes"]:
            require(observed(root, row["path"]) == row["before"], "Expected before-state changed")
            require(digest(plan["afterimages"][row["path"]]) == row["after"] and _allowed(row["path"], payload["kind"]),
                    "Prepared afterimage identity or scope changed")
        directory = guard.safe_path(root, _operation_ref(payload["operationId"], "manifest.json")).parent
        directory.parent.mkdir(exist_ok=True)
        manifest = {"schemaVersion": 1, "plan": payload, "planSha256": plan["planSha256"], "approvalSha256": fingerprint(approval)}
        data = encoded(manifest)
        stages = [(f"after/{index:04d}.bin", plan["afterimages"][row["path"]])
                  for index, row in enumerate(payload["writes"])]
        stages.extend([("manifest.json", data), ("approval.json", encoded(approval))])
        prefix = 0
        if resume is None:
            directory.mkdir()
            (directory / "after").mkdir()
        else:
            # A pre-owner attempt may only complete its exact recorded staging prefix.
            require(payload["kind"] == "SOURCE_PROMOTION" and directory.is_dir()
                    and (directory / "after").is_dir(), "No retained promotion staging")
            guard.safe_path(root, _operation_ref(payload["operationId"], "after"))
            names = {x.name for x in directory.iterdir() if x.name != "after"}
            names.update("after/" + x.name for x in (directory / "after").iterdir())
            prefix = len(names)
            require(0 < prefix <= len(stages) and names == {k for k, _ in stages[:prefix]},
                    "Staging must be a nonempty contiguous prefix")
            for k, original in stages[:prefix]:
                require(read(root, _operation_ref(payload["operationId"], k)) == original, "Unverified staging prefix")
            required = {"action": "COMPLETE_STAGING", "operationId": payload["operationId"], "root": str(root),
                        "planSha256": plan["planSha256"], "approvalSha256": fingerprint(approval),
                        "prefixSha256": fingerprint([(k, digest(b)) for k, b in stages[:prefix]])}
            require(isinstance(resume, dict) and set(resume) == set(required) | {"approvedBy", "reference"}
                    and all(resume[k] == val for k, val in required.items())
                    and resolved_declaration(resume["approvedBy"]) and resolved_declaration(resume["reference"])
                    and resume["reference"] != approval["approvalReference"], "Fresh staging completion authority required")
            claim = guard.safe_path(root, META + "/staging-" + fingerprint(resume) + ".json")
            require(not claim.exists(), "Staging completion authority consumed")
            _new(claim, encoded(resume))
        for name, content in stages[prefix:]:
            _new(directory / name, content)
        owner = {"schemaVersion": 1, "operationId": payload["operationId"], "manifestSha256": digest(data), "kind": payload["kind"]}
        _new(guard.safe_path(root, guard.OWNER_PATH), encoded(owner))
    return {**owner, "planSha256": plan["planSha256"], "status": "PREPARED"}


def _load(root, operation_id, manifest_sha256):
    data = read(root, _operation_ref(operation_id, "manifest.json"), MAX_MANIFEST)
    require(data is not None and digest(data) == manifest_sha256, "Prepared manifest identity changed")
    manifest = guard.decode(data, MAX_MANIFEST)
    require(isinstance(manifest, dict) and set(manifest) == {"schemaVersion", "plan", "planSha256", "approvalSha256"}
            and type(manifest["schemaVersion"]) is int and manifest["schemaVersion"] == 1
            and isinstance(manifest["approvalSha256"], str) and guard.SHA256.fullmatch(manifest["approvalSha256"])
            and fingerprint(manifest["plan"]) == manifest["planSha256"], "Invalid prepared manifest")
    payload = manifest["plan"]
    require(isinstance(payload, dict) and set(payload) == {"schemaVersion", "operationId", "kind", "root", "rootIdentity", "initialHeadToken", "previousSequence", "writes", "watches", "namespaceWatches", "requiredPaths", "facts"},
            "Unsupported prepared plan schema")
    require(type(payload["schemaVersion"]) is int and payload["schemaVersion"] == 1
            and isinstance(payload["kind"], str) and payload["kind"] in {"SOURCE_PROMOTION", "INTAKE_TRANSITION"}
            and isinstance(payload["writes"], list) and isinstance(payload["requiredPaths"], list)
            and isinstance(payload["watches"], dict) and isinstance(payload["namespaceWatches"], dict) and isinstance(payload["facts"], dict)
            and isinstance(payload["rootIdentity"], list) and len(payload["rootIdentity"]) == 2 and all(type(v) is int for v in payload["rootIdentity"])
            and type(payload["previousSequence"]) is int and payload["previousSequence"] >= 0,
            "Invalid prepared plan field types")
    require(all(isinstance(row, dict) and set(row) == {"path", "before", "after"}
                and isinstance(row["path"], str) and isinstance(row["after"], str) and guard.SHA256.fullmatch(row["after"])
                and (row["before"] is None or isinstance(row["before"], str) and guard.SHA256.fullmatch(row["before"]))
                for row in payload["writes"]), "Invalid prepared write identity")
    require(payload["writes"] and all(isinstance(name, str) for name in payload["requiredPaths"]), "Invalid required-path identities")
    require(payload["operationId"] == operation_id and payload["root"] == str(root)
            and set(payload["requiredPaths"]) == {row["path"] for row in payload["writes"]}
            and len(payload["writes"]) == len(set(payload["requiredPaths"]))
            and len({row["path"].casefold() for row in payload["writes"]}) == len(payload["writes"])
            and payload["writes"][-1]["path"] == CP, "Prepared obligations changed")
    for row in payload["writes"]:
        require(_allowed(row["path"], payload["kind"]), "Prepared path is outside governance scope")
    return manifest


def _owner(root):
    value = read(root, guard.OWNER_PATH, guard.MAX_METADATA_BYTES)
    return guard.validate_owner(guard.decode(value)) if value is not None else None


def inspect(root, operation_id, manifest_sha256):
    root = root_path(root)
    manifest = _load(root, operation_id, manifest_sha256)
    payload = manifest["plan"]
    actual = {row["path"]: observed(root, row["path"]) for row in payload["writes"]}
    conflicts = [row["path"] for row in payload["writes"] if actual[row["path"]] not in {row["before"], row["after"]}]
    missing = [row["path"] for row in payload["writes"] if actual[row["path"]] != row["after"]]
    changed = [row["path"] for row in payload["writes"] if row["before"] != row["after"] and actual[row["path"]] == row["after"]]
    owner = _owner(root)
    commit = read(root, _operation_ref(operation_id, "commit.json"), guard.MAX_METADATA_BYTES)
    if commit is not None:
        require(commit == _commit_bytes(manifest, manifest_sha256), "Completed operation evidence is corrupt")
    owned = owner is not None and owner["operationId"] == operation_id
    if commit is not None and owner is None:
        head_bytes = read(root, guard.HEAD_PATH, guard.MAX_METADATA_BYTES)
        require(head_bytes is not None, "Completed operation epoch is missing")
        head = guard.validate_head(guard.decode(head_bytes))
        require(head["sequence"] >= payload["previousSequence"] + 1, "Completed operation epoch predates its commit")
        if head["operationId"] == operation_id:
            require(head["commitSha256"] == digest(commit) and head["manifestSha256"] == manifest_sha256, "Completed operation epoch identity conflicts")
    classification = ("COMMITTED" if commit is not None and not owned else "CONFLICT" if conflicts else
        "COMMITTED_PENDING_RELEASE" if commit is not None and owned else
        "UNPUBLISHED_COMPLETE" if not missing else "PARTIAL" if changed else "UNCOMMITTED")
    return {"classification": classification, "operationId": operation_id, "manifestSha256": manifest_sha256,
            "observed": actual, "observedSha256": fingerprint(actual), "missingPaths": missing, "conflictingPaths": conflicts,
            "completedPaths": [name for name in actual if name not in missing], "owner": owner}


def _checkpoint(event, reference=None):
    """Internal test seam; no CLI fault mode or authority bypass."""


@contextmanager
def _held_directory(root, reference, expected_identity):
    """Hold validated actual parent directories during replacement.

    Cooperating local writers are serialized separately. POSIX uses dirfds;
    Windows holds every ancestor without delete sharing and checks actual paths.
    This is not protection from a hostile kernel/administrator or storage host.
    """
    directory = guard.safe_path(root, reference)
    if os.name != "nt":
        descriptors = []
        try:
            current = os.open(directory.anchor, os.O_RDONLY | os.O_DIRECTORY)
            descriptors.append(current)
            walked = Path(directory.anchor)
            if walked == root:
                opened = os.fstat(current)
                require([opened.st_dev, opened.st_ino] == expected_identity, "Opened operation root changed")
            for part in directory.parts[1:]:
                try:
                    following = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=current)
                except FileNotFoundError:
                    next_path = walked / part
                    require(next_path != root and next_path.is_relative_to(root), "Approved existing ancestor disappeared")
                    os.mkdir(part, dir_fd=current)
                    following = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=current)
                descriptors.append(following); current = following; walked = walked / part
                if walked == root:
                    info = os.fstat(current)
                    require([info.st_dev, info.st_ino] == expected_identity, "Opened operation root changed")
            yield directory, current
        finally:
            for descriptor in reversed(descriptors):os.close(descriptor)
        return
    import ctypes
    import msvcrt
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    create.restype = wintypes.HANDLE
    close = kernel.CloseHandle; close.argtypes = [wintypes.HANDLE]
    final = kernel.GetFinalPathNameByHandleW
    final.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD]; final.restype = wintypes.DWORD
    info = kernel.GetFileInformationByHandleEx
    info.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    duplicate = kernel.DuplicateHandle
    duplicate.argtypes = [wintypes.HANDLE, wintypes.HANDLE, wintypes.HANDLE, ctypes.POINTER(wintypes.HANDLE), wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    duplicate.restype = wintypes.BOOL
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    class Tag(ctypes.Structure):_fields_ = [("attributes", wintypes.DWORD), ("tag", wintypes.DWORD)]
    handles = []
    try:
        for item in reversed((directory, *directory.parents)):
            if not item.exists():
                require(item != root and item.is_relative_to(root), "Approved existing ancestor disappeared")
                try:item.mkdir()
                except FileExistsError:pass
            handle = create(str(item), 0x80, 3, None, 3, 0x02200000, None)
            require(handle != ctypes.c_void_p(-1).value, "Operation directory is unavailable")
            handles.append(handle)
            tag = Tag()
            require(info(handle, 9, ctypes.byref(tag), ctypes.sizeof(tag)) and tag.attributes & 0x10 and not tag.attributes & 0x400,
                    "Operation parent is not a plain directory")
            buffer = ctypes.create_unicode_buffer(32768)
            size = final(handle, buffer, len(buffer), 0)
            actual = buffer.value[4:] if buffer.value.startswith("\\\\?\\") else buffer.value
            require(size and size < len(buffer) and os.path.normcase(actual.rstrip("\\")) == os.path.normcase(str(item).rstrip("\\")), "Operation parent escaped its approved path")
            if item == root:
                copy = wintypes.HANDLE(); process = kernel.GetCurrentProcess()
                require(duplicate(process, handle, process, ctypes.byref(copy), 0, False, 2), "Operation root handle cannot be verified")
                try:descriptor = msvcrt.open_osfhandle(copy.value, os.O_RDONLY | os.O_BINARY)
                except BaseException:
                    close(copy)
                    raise
                try:
                    opened = os.fstat(descriptor)
                    require([opened.st_dev, opened.st_ino] == expected_identity, "Opened operation root changed")
                finally:os.close(descriptor)
        yield directory, None
    finally:
        for handle in reversed(handles):close(handle)


def _replace(root, operation_id, reference, data, expected_identity=None):
    path = guard.safe_path(root, reference)
    expected_identity = expected_identity or [root.stat().st_dev, root.stat().st_ino]
    parent_ref = path.parent.relative_to(root).as_posix()
    stage_ref = _operation_ref(operation_id, "manifest.json").rsplit("/", 1)[0]
    with _held_directory(root, parent_ref, expected_identity) as (parent, parent_fd), _held_directory(root, stage_ref, expected_identity) as (stage, stage_fd):
        temporary_name = "tmp-" + uuid.uuid4().hex
        if os.name == "nt":
            temporary = stage / temporary_name
            _new(temporary, data)
            guard.safe_path(root, reference)
            os.replace(temporary, path)
        else:
            descriptor = os.open(temporary_name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=stage_fd)
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(data); stream.flush(); os.fsync(stream.fileno())
            os.replace(temporary_name, path.name, src_dir_fd=stage_fd, dst_dir_fd=parent_fd)
        _sync_directory(parent)
    require(observed(root, reference) == digest(data), "Persisted afterimage verification failed")


def _commit_bytes(manifest, manifest_sha256):
    payload = manifest["plan"]
    return encoded({"schemaVersion": 1, "operationId": payload["operationId"], "manifestSha256": manifest_sha256,
                    "verifiedWriteSetSha256": fingerprint({row["path"]: row["after"] for row in payload["writes"]}),
                    "previousHeadToken": payload["initialHeadToken"]})


def _finish(root, manifest, manifest_sha256):
    payload = manifest["plan"]
    operation_id = payload["operationId"]
    _plan_inputs(root, payload)
    require(all(observed(root, row["path"]) == row["after"] for row in payload["writes"]), "Required supporting records are incomplete")
    _checkpoint("before_commit")
    commit_data = _commit_bytes(manifest, manifest_sha256)
    commit_ref = _operation_ref(operation_id, "commit.json")
    existing = read(root, commit_ref, guard.MAX_METADATA_BYTES)
    require(existing is None or existing == commit_data, "Conflicting commit evidence")
    if existing is None:
        _new(guard.safe_path(root, commit_ref), commit_data)
    _checkpoint("after_commit_record")
    head = {"schemaVersion": 1, "operationId": operation_id, "manifestSha256": manifest_sha256,
            "commitSha256": digest(commit_data), "sequence": payload["previousSequence"] + 1}
    previous = read(root, guard.HEAD_PATH, guard.MAX_METADATA_BYTES)
    current_token = digest(previous) if previous is not None else "UNMANAGED"
    require(current_token == payload["initialHeadToken"] or previous == encoded(head), "Completed-state epoch conflicts with operation")
    if previous != encoded(head):
        _replace(root, operation_id, guard.HEAD_PATH, encoded(head), payload["rootIdentity"])
    _checkpoint("after_head")
    _checkpoint("before_owner_release")
    owner = _owner(root)
    require(owner is not None and owner["operationId"] == operation_id and owner["manifestSha256"] == manifest_sha256,
            "Operation ownership changed")
    guard.safe_path(root, guard.OWNER_PATH).unlink()
    _sync_directory(guard.safe_path(root, META))
    _checkpoint("after_owner_release")
    return {"status": "COMMITTED", "operationId": operation_id, "manifestSha256": manifest_sha256}


def _apply(root, manifest, manifest_sha256):
    payload = manifest["plan"]
    operation_id = payload["operationId"]
    _checkpoint("before_first_write")
    for index, row in enumerate(payload["writes"]):
        _plan_inputs(root, payload)
        current = observed(root, row["path"])
        require(current in {row["before"], row["after"]}, "Expected before-state changed; unsafe repair refused")
        if row["path"] == CP:
            _checkpoint("before_control_plane")
        if current != row["after"]:
            data = read(root, _operation_ref(operation_id, f"after/{index:04d}.bin"))
            require(data is not None and digest(data) == row["after"], "Staged afterimage is missing or changed")
            _replace(root, operation_id, row["path"], data, payload["rootIdentity"])
        _checkpoint("after_write", row["path"])
        if row["path"] == CP:
            _checkpoint("after_control_plane")
    return _finish(root, manifest, manifest_sha256)


def commit(root, operation_id, manifest_sha256, approval):
    root = root_path(root)
    with _mutex(root):
        owner = _owner(root)
        require(owner is not None and owner["operationId"] == operation_id and owner["manifestSha256"] == manifest_sha256,
                "No matching prepared owner; completed authority cannot be replayed")
        manifest = _load(root, operation_id, manifest_sha256)
        require(fingerprint(approval) == manifest["approvalSha256"], "Prepared approval declaration changed")
        _plan_inputs(root, manifest["plan"])
        require(all(observed(root, row["path"]) == row["before"] for row in manifest["plan"]["writes"]), "Fresh execution requires the exact prepared before-state")
        claim = guard.safe_path(root, _operation_ref(operation_id, "execution-claim.json"))
        require(not claim.exists(), "Execution authority already used; explicit bounded recovery is required")
        _new(claim, encoded({"approvalSha256": manifest["approvalSha256"], "manifestSha256": manifest_sha256}))
        return _apply(root, manifest, manifest_sha256)


def recover(root, operation_id, manifest_sha256, authority):
    root = root_path(root)
    with _mutex(root):
        owner = _owner(root)
        manifest = _load(root, operation_id, manifest_sha256)
        if owner is None:
            require(inspect(root, operation_id, manifest_sha256)["classification"] == "COMMITTED",
                    "Unclaimed staging cannot be resumed as a governed recovery")
            return {"status": "ALREADY_COMMITTED", "operationId": operation_id, "canonicalWrites": 0}
        require(owner["operationId"] == operation_id and owner["manifestSha256"] == manifest_sha256, "A different incomplete operation owns this root")
        status = inspect(root, operation_id, manifest_sha256)
        require(not status["conflictingPaths"], "Observed state conflicts with the prepared before/after images")
        require(isinstance(authority, dict) and set(authority) == {"schemaVersion", "action", "operationId", "root", "manifestSha256", "observedSha256", "role", "approvedBy", "approvalReference"}
                and type(authority["schemaVersion"]) is int and authority["schemaVersion"] == 1
                and authority["action"] == "RECOVER" and authority["operationId"] == operation_id
                and authority["root"] == str(root) and authority["manifestSha256"] == manifest_sha256
                and authority["observedSha256"] == status["observedSha256"] and authority["role"] == "Director Lane"
                and all(resolved_declaration(authority[key]) for key in ["approvedBy", "approvalReference"]),
                "Recovery requires a current exact bounded authority declaration")
        _plan_inputs(root, manifest["plan"])
        claim = guard.safe_path(root, _operation_ref(operation_id, "recovery-" + fingerprint(authority) + ".json"))
        require(not claim.exists(), "This recovery instruction was already used; obtain a fresh exact instruction")
        _new(claim, encoded(authority))
        return _apply(root, manifest, manifest_sha256)
