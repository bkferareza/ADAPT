"""Fixed-artifact, actual-handle reads. This is not an OS sandbox."""

import contextlib
import ctypes
import json
import os
from pathlib import Path
import re
import stat
from dataclasses import dataclass

MAX_INPUT = 2 * 1024 * 1024
MAX_CONFIG = 8192
ARTIFACT = ("02_DIRECTOR_LANE", "PROJECT_CONTROL_PLANE.md")


class AccessError(ValueError):
    """An intentionally non-sensitive access/configuration error."""


class MissingArtifact(AccessError):
    """Genuine absence, distinguished internally from unsafe/unavailable reads."""


@dataclass(frozen=True)
class RootBinding:
    path: Path
    device: int
    inode: int

    def validate(self):
        canonical_path(str(self.path))
        info = self.path.stat()
        if (info.st_dev, info.st_ino) != (self.device, self.inode):
            raise AccessError("Approved root changed since launch")


def canonical_path(value):
    if not isinstance(value, str) or not value or "\x00" in value:
        raise AccessError("Invalid configured path")
    normalized = value.replace("\\", "/")
    if (normalized.startswith("//") or normalized.startswith("/") and os.name == "nt"
            or "://" in normalized or "//" in normalized or "~" in normalized
            or any(p in {".", ".."} or p.lower() == ".git" or p.endswith((" ", "."))
                   for p in normalized.split("/") if p)):
        raise AccessError("Unsupported configured path")
    if os.name == "nt":
        if not re.fullmatch(r"[A-Za-z]:/[^:]*", normalized) or normalized.endswith("/"):
            raise AccessError("Expected an explicit local absolute path")
    elif not normalized.startswith("/") or ":" in normalized or "\\" in value:
        raise AccessError("Expected an explicit local absolute path")
    path = Path(value)
    # Lexical equality is checked as well as containment: aliases are not approval.
    try:
        resolved = path.resolve(strict=True)
    except (OSError, ValueError, RuntimeError):
        raise AccessError("Configured path is unavailable") from None
    if os.path.normcase(str(path)) != os.path.normcase(str(resolved)):
        raise AccessError("Configured path must be canonical")
    reject_links(path)
    return path


def reject_links(path, missing_ok=False):
    for item in (path, *path.parents):
        try:
            info = item.lstat()
        except FileNotFoundError:
            if missing_ok:
                continue
            raise MissingArtifact("Artifact is unavailable") from None
        except OSError:
            raise AccessError("Artifact is unavailable") from None
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise AccessError("Links and reparse points are unsupported")


def verify_root_identity(info, binding):
    if (info.st_dev, info.st_ino) != (binding.device, binding.inode):
        raise AccessError("Opened root does not match launch approval")


@contextlib.contextmanager
def windows_handles(path, binding=None):
    """Hold every directory against rename; open final object without following links."""
    import msvcrt
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                       ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    create.restype = wintypes.HANDLE
    close = kernel.CloseHandle
    close.argtypes = [wintypes.HANDLE]
    close.restype = wintypes.BOOL
    final_path = kernel.GetFinalPathNameByHandleW
    final_path.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD]
    final_path.restype = wintypes.DWORD
    get_info = kernel.GetFileInformationByHandleEx
    get_info.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    get_info.restype = wintypes.BOOL
    duplicate = kernel.DuplicateHandle
    duplicate.argtypes = [wintypes.HANDLE, wintypes.HANDLE, wintypes.HANDLE,
                          ctypes.POINTER(wintypes.HANDLE), wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    duplicate.restype = wintypes.BOOL
    kernel.GetCurrentProcess.restype = wintypes.HANDLE

    class AttributeTag(ctypes.Structure):
        _fields_ = [("attributes", wintypes.DWORD), ("tag", wintypes.DWORD)]

    handles = []
    fd = None
    try:
        for item in reversed((path, *path.parents)):
            is_file = item == path
            # Directories: share read/write, never delete/rename. Final file: share read only.
            handle = create(str(item), 0x80000000 if is_file else 0x80,
                            1 if is_file else 3, None, 3, 0x02200000, None)
            if handle == ctypes.c_void_p(-1).value:
                if ctypes.get_last_error() in {2, 3}:
                    raise MissingArtifact("Artifact is unavailable")
                raise AccessError("Artifact is unavailable")
            handles.append(handle)
            tag = AttributeTag()
            if not get_info(handle, 9, ctypes.byref(tag), ctypes.sizeof(tag)):
                raise AccessError("Artifact validation failed")
            if tag.attributes & 0x400 or bool(tag.attributes & 0x10) == is_file:
                raise AccessError("Unsupported artifact type")
            buffer = ctypes.create_unicode_buffer(32768)
            length = final_path(handle, buffer, len(buffer), 0)
            if not length or length >= len(buffer):
                raise AccessError("Artifact validation failed")
            actual = buffer.value
            if actual.startswith("\\\\?\\"):
                actual = actual[4:]
            if os.path.normcase(actual.rstrip("\\")) != os.path.normcase(str(item).rstrip("\\")):
                raise AccessError("Artifact escaped its approved path")
            if binding is not None and item == binding.path:
                copy = wintypes.HANDLE()
                current_process = kernel.GetCurrentProcess()
                if not duplicate(current_process, handle, current_process, ctypes.byref(copy), 0, False, 2):
                    raise AccessError("Approved root validation failed")
                try:
                    root_fd = msvcrt.open_osfhandle(copy.value, os.O_RDONLY | os.O_BINARY)
                except BaseException:
                    close(copy)
                    raise
                try:
                    verify_root_identity(os.fstat(root_fd), binding)
                finally:
                    os.close(root_fd)
        handle = handles.pop()
        try:
            fd = msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY)
        except BaseException:
            close(handle)
            raise
        yield fd
    finally:
        if fd is not None:
            os.close(fd)
        for handle in reversed(handles):
            close(handle)


@contextlib.contextmanager
def posix_handles(path, binding=None):
    """Walk using directory FDs and O_NOFOLLOW, never a second path-based open."""
    descriptors = []
    try:
        current = os.open(path.anchor, os.O_RDONLY | os.O_DIRECTORY)
        descriptors.append(current)
        walked = Path(path.anchor)
        if binding is not None and walked == binding.path:
            verify_root_identity(os.fstat(current), binding)
        for index, part in enumerate(path.parts[1:]):
            final = index == len(path.parts) - 2
            flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
            if not final:
                flags |= os.O_DIRECTORY
            current = os.open(part, flags, dir_fd=current)
            descriptors.append(current)
            walked = walked / part
            if binding is not None and walked == binding.path:
                verify_root_identity(os.fstat(current), binding)
        yield current
    finally:
        for descriptor in reversed(descriptors):
            os.close(descriptor)


def read_exact(path, ceiling, binding=None, missing_ok=False):
    reject_links(path, missing_ok=missing_ok)
    handles = windows_handles if os.name == "nt" else posix_handles
    opened = False
    try:
        with handles(path, binding) as fd:
            opened = True
            before = os.fstat(fd)
            if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
                raise AccessError("Unsupported artifact type")
            if before.st_size > ceiling:
                raise AccessError("Artifact exceeds input limit")
            data = bytearray()
            while len(data) <= ceiling:
                piece = os.read(fd, min(65536, ceiling + 1 - len(data)))
                if not piece:
                    break
                data.extend(piece)
            after = os.fstat(fd)
            if len(data) > ceiling:
                raise AccessError("Artifact exceeds input limit")
            if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
                    after.st_size, after.st_mtime_ns, after.st_ctime_ns):
                raise AccessError("Artifact changed during read")
            # Detect a moved POSIX ancestor. Reads were from the approved held inode.
            reject_links(path)
            now = path.stat()
            if (now.st_dev, now.st_ino) != (after.st_dev, after.st_ino):
                raise AccessError("Artifact changed during read")
            return bytes(data)
    except MissingArtifact:
        if opened:
            raise AccessError("Artifact changed during read") from None
        raise
    except AccessError:
        raise
    except FileNotFoundError:
        if opened:
            raise AccessError("Artifact changed during read") from None
        raise MissingArtifact("Artifact is unavailable") from None
    except (OSError, ValueError):
        raise AccessError("Artifact is unavailable") from None


def strict_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise AccessError("Duplicate configuration key")
        result[key] = value
    return result


def load_root(config_path):
    path = canonical_path(config_path)
    try:
        config = json.loads(read_exact(path, MAX_CONFIG).decode("utf-8"),
                            object_pairs_hook=strict_object)
    except (UnicodeError, ValueError, TypeError):
        raise AccessError("Invalid trusted launch configuration") from None
    if (not isinstance(config, dict) or set(config) != {"schemaVersion", "instanceRoot"}
            or type(config["schemaVersion"]) is not int or config["schemaVersion"] != 1):
        raise AccessError("Invalid trusted launch configuration")
    root = canonical_path(config["instanceRoot"])
    if not root.is_dir() or path.is_relative_to(root):
        raise AccessError("Trusted configuration must be outside the approved instance")
    info = root.stat()
    return RootBinding(root, info.st_dev, info.st_ino)


def read_control_plane(root):
    # The launch-approved root identity is checked on every call, not only at startup.
    root.validate()
    data = read_exact(root.path.joinpath(*ARTIFACT), MAX_INPUT, binding=root)
    root.validate()
    return data


def read_operation_metadata(root, reference):
    """Read only fixed guard metadata through the same actual-handle boundary."""
    if reference not in {".adapt-operations/OWNER.json", ".adapt-operations/HEAD.json"}:
        raise AccessError("Unsupported operation metadata")
    root.validate()
    try:
        return read_exact(root.path.joinpath(*reference.split("/")), 8192,
                          binding=root, missing_ok=True)
    except MissingArtifact:
        # Ancestors/root were checked and the attempted opened path was absent.
        # A permission, link, malformed type or other OS error never becomes None.
        root.validate()
        return None
