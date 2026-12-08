"""Read-only observation of the shared recoverable-operation protocol.

Only fixed OWNER/HEAD metadata is read. This is an integrity guard for cooperating
local operations, not an authority token or certification of arbitrary old state.
"""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat

META_DIR = ".adapt-operations"
OWNER_PATH = META_DIR + "/OWNER.json"
HEAD_PATH = META_DIR + "/HEAD.json"
MAX_METADATA_BYTES = 8192
OPERATION_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
SHA256 = re.compile(r"[a-f0-9]{64}\Z")


class GuardError(ValueError):
    pass


def strict_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise GuardError("Duplicate operation metadata field")
        result[key] = value
    return result


def decode(data, maximum=MAX_METADATA_BYTES):
    if not isinstance(data, bytes) or len(data) > maximum:
        raise GuardError("Operation metadata exceeds its bound")
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=strict_object)
    except (UnicodeError, ValueError, TypeError):
        raise GuardError("Invalid operation metadata") from None


def safe_path(root, reference):
    raw_root = os.fspath(root)
    if not Path(root).is_absolute() or (os.name == "nt" and not re.fullmatch(r"[A-Za-z]:[\\/][^:]*", raw_root)):
        raise GuardError("Operation root must use an explicit local absolute path")
    root = Path(root).absolute()
    if root.resolve() != root or not root.is_dir():
        raise GuardError("Operation root must be an existing canonical directory")
    if not isinstance(reference, str) or not reference or "\\" in reference or ":" in reference:
        raise GuardError("Invalid root-local operation path")
    relative = PurePosixPath(reference)
    if relative.is_absolute() or relative.as_posix() != reference or any(
            part in {".", ".."} or part.casefold() == ".git" or part.endswith((" ", "."))
            for part in relative.parts):
        raise GuardError("Invalid root-local operation path")
    path = root.joinpath(*relative.parts)
    for entry in (root, *root.parents, *[root.joinpath(*relative.parts[:n]) for n in range(1, len(relative.parts) + 1)]):
        try:
            info = entry.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise GuardError("Operation links and reparse points are unsupported")
        if stat.S_ISREG(info.st_mode) and info.st_nlink != 1:
            raise GuardError("Operation hard links are unsupported")
    return path


def read_optional(root, reference, maximum=MAX_METADATA_BYTES):
    path = safe_path(root, reference)
    try:
        with path.open("rb") as stream:
            data = stream.read(maximum + 1)
    except FileNotFoundError:
        return None
    except OSError:
        raise GuardError("Operation metadata is unavailable") from None
    safe_path(root, reference)
    if len(data) > maximum:
        raise GuardError("Operation metadata exceeds its bound")
    return data


def validate_owner(value):
    if (not isinstance(value, dict) or set(value) != {"schemaVersion", "operationId", "manifestSha256", "kind"}
            or type(value["schemaVersion"]) is not int or value["schemaVersion"] != 1
            or not isinstance(value["operationId"], str) or not OPERATION_ID.fullmatch(value["operationId"])
            or not isinstance(value["manifestSha256"], str) or not SHA256.fullmatch(value["manifestSha256"])
            or not isinstance(value["kind"], str) or value["kind"] not in {"SOURCE_PROMOTION", "INTAKE_TRANSITION"}):
        raise GuardError("Invalid operation owner")
    return value


def validate_head(value):
    if (not isinstance(value, dict) or set(value) != {"schemaVersion", "operationId", "manifestSha256", "commitSha256", "sequence"}
            or type(value["schemaVersion"]) is not int or value["schemaVersion"] != 1
            or not isinstance(value["operationId"], str) or not OPERATION_ID.fullmatch(value["operationId"])
            or type(value["sequence"]) is not int or value["sequence"] < 1
            or any(not isinstance(value[key], str) or not SHA256.fullmatch(value[key]) for key in ["manifestSha256", "commitSha256"])):
        raise GuardError("Invalid completed-operation epoch")
    return value


def check(instance, read_optional=None):
    """Return an epoch observation; the callback returns None only for absence."""
    reader = read_optional or (lambda reference: globals()["read_optional"](instance, reference))
    owner = reader(OWNER_PATH)
    if owner is not None:
        validate_owner(decode(owner))
        raise GuardError("Incomplete governed operation; ordinary consumption is blocked")
    head = reader(HEAD_PATH)
    if head is not None:
        validate_head(decode(head))
    owner = reader(OWNER_PATH)
    if owner is not None:
        validate_owner(decode(owner))
        raise GuardError("Incomplete governed operation; ordinary consumption is blocked")
    return hashlib.sha256(head).hexdigest() if head is not None else "UNMANAGED"


def ensure_unchanged(instance, token, read_optional=None):
    if check(instance, read_optional) != token:
        raise GuardError("Governed state changed during the read; obtain fresh state")
