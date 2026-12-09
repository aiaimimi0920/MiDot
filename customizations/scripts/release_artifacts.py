"""Local complete-package validation and delivery; no distribution-service API."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import struct
import tempfile
from contextlib import contextmanager

MANIFEST = "midot-artifacts.json"
RESERVED = {".received", ".current.json", ".release-state", "launch-latest.cmd",
            "open-latest.cmd", "launch-latest.sh", "open-latest.sh", ".git"}
INCOMPLETE = (".tmp", ".part", ".partial", ".lock", ".crdownload")


def digest(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def plain_path(path):
    """Reject links before resolving, including Windows junction ancestors."""
    path = Path(os.path.abspath(path))
    if os.name == "nt":
        import ctypes
        if path.drive.startswith("\\\\") or ctypes.windll.kernel32.GetDriveTypeW(str(path.anchor)) == 4:
            raise ValueError(f"Network paths are not local build/delivery locations: {path}")
    if "_remote" in (part.lower() for part in path.parts):
        raise ValueError(f"Build/delivery paths must be local: {path}")
    for entry in (path, *path.parents):
        if entry.is_symlink():
            raise ValueError(f"Linked path is not allowed: {entry}")
        try:
            info = entry.lstat()
        except FileNotFoundError:
            continue
        if getattr(info, "st_file_attributes", 0) & 0x400:
            raise ValueError(f"Reparse point is not allowed: {entry}")
    return path


def relative_name(name):
    path = PurePosixPath(name)
    if (not name or path.is_absolute() or "\\" in name or ":" in name
            or any(p in ("", ".", "..") for p in name.split("/"))
            or path.parts[0].lower() in RESERVED
            or any(p.lower().endswith(INCOMPLETE) for p in path.parts)):
        raise ValueError(f"Unsafe or reserved payload path: {name}")
    return name


def inventory(root, service_files=False):
    root = plain_path(root)
    files = {}
    seen = set()
    def unreadable(error):
        raise error
    for directory, dirs, names in os.walk(root, followlinks=False, onerror=unreadable):
        if Path(directory) == root and service_files:
            dirs[:] = [d for d in dirs if d.lower() not in RESERVED]
            names = [n for n in names if n.lower() not in RESERVED and n != "publish.lock"]
        for name in dirs + names:
            path = plain_path(Path(directory) / name)
            relative = path.relative_to(root).as_posix()
            relative_name(relative)
            if relative.lower() in seen:
                raise ValueError(f"Case-colliding path: {relative}")
            seen.add(relative.lower())
            if path.is_file():
                files[relative] = digest(path)
            elif not path.is_dir():
                raise ValueError(f"Non-regular payload: {path}")
    return files


def binary_platform(path):
    with Path(path).open("rb") as source:
        header = source.read(64)
        if header[:2] == b"MZ":
            if len(header) != 64:
                raise ValueError(f"Truncated PE: {path}")
            source.seek(struct.unpack_from("<I", header, 60)[0])
            pe = source.read(26)
            if len(pe) != 26 or pe[:4] != b"PE\0\0":
                raise ValueError(f"Invalid PE: {path}")
            if struct.unpack_from("<H", pe, 4)[0] != 0x8664 or struct.unpack_from("<H", pe, 24)[0] != 0x20B:
                raise ValueError(f"Only Windows x64 PE is supported: {path}")
            return "windows-x64"
        if header[:4] == b"\x7fELF":
            if len(header) < 20 or header[4:6] != b"\x02\x01" or struct.unpack_from("<H", header, 18)[0] != 62:
                raise ValueError(f"Only Linux x64 ELF is supported: {path}")
            return "linux-x64"
    return None


def seal(package, metadata):
    package = plain_path(package)
    if (package / MANIFEST).exists():
        raise ValueError("Package already sealed")
    files = inventory(package)
    manifest = dict(metadata, schema_version=1, files=files)
    (package / MANIFEST).write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    validate(package)


def validate(package, service_files=False):
    package = plain_path(package)
    manifest = json.loads((package / MANIFEST).read_text(encoding="utf-8"))
    if manifest.get("schema_version") != 1 or not isinstance(manifest.get("files"), dict):
        raise ValueError("Invalid MiDot artifact manifest")
    for name in manifest["files"]:
        relative_name(name)
        if name.lower() == MANIFEST:
            raise ValueError("Manifest must not list itself")
    current = inventory(package, service_files)
    current.pop(MANIFEST, None)
    if current != manifest["files"]:
        raise ValueError("Payload differs from its complete file/hash manifest")
    platforms = {binary_platform(package / name) for name in current} - {None}
    if platforms != {manifest.get("platform")}:
        raise ValueError(f"Mixed/missing/wrong binary platform: {platforms}")
    main = manifest.get("entrypoint", "")
    relative_name(main)
    if "/" in main or main not in current or binary_platform(package / main) != manifest["platform"]:
        raise ValueError("Entrypoint must be a native program at package root")
    candidates = [name for name in current if "/" not in name and
                  ((manifest["platform"] == "windows-x64" and name.lower().endswith(".exe")) or
                   (manifest["platform"] == "linux-x64" and binary_platform(package / name) == "linux-x64"))]
    if candidates != [main]:
        raise ValueError("Package root must contain exactly one launch candidate")
    return manifest


@contextmanager
def stage_guard(stage):
    """Cooperate with cleanup; interrupted operations deliberately retain the lock."""
    lock = plain_path(stage / ".stage-use")
    lock.mkdir()
    try:
        yield
    finally:
        if lock.exists():
            lock.rmdir()


def deliver(package, destination, backup_root):
    package = plain_path(package)
    marker = plain_path(package.parent / "midot-stage.json")
    if package.name != "package" or not marker.is_file():
        return _deliver(package, destination, backup_root)
    with stage_guard(package.parent):
        state = json.loads(marker.read_text(encoding="utf-8"))
        if not isinstance(state, dict) or state.get("schema") != 1 or state.get("status") not in ("ready", "delivered"):
            raise ValueError("Stage is unfinished or needs delivery recovery")
        state.update(status="pending", destination=str(plain_path(destination)))
        marker.write_text(json.dumps(state), encoding="utf-8")
        backup = _deliver(package, destination, backup_root)
        state["status"] = "delivered"
        marker.write_text(json.dumps(state), encoding="utf-8")
        return backup


def _deliver(package, destination, backup_root):
    """Update only manifest-owned files; any write failure leaves the barrier."""
    package, destination, backup_root = map(plain_path, (package, destination, backup_root))
    if any(p.lower() in ("release", ".received") for p in package.parts + backup_root.parts):
        raise ValueError("Staging/backup must be outside Release and downloaded versions")
    if package == destination or destination in package.parents or package in destination.parents:
        raise ValueError("Staging and delivery must be separate trees")
    if backup_root == destination or destination in backup_root.parents:
        raise ValueError("Backups must be outside the watched package")
    new = validate(package)
    expected = "windows-x64" if os.name == "nt" else "linux-x64"
    if new["platform"] != expected:
        raise ValueError("Cannot deliver another machine platform")
    destination.mkdir(parents=True, exist_ok=True)
    barrier = destination / "publish.lock"
    # Exclusive creation is the local writer mutex as well as the scanner barrier.
    with barrier.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps({"stage": str(package), "status": "validating"}) + "\n")
    backup = None
    try:
        old_files = inventory(destination, service_files=True)
        if old_files:
            if MANIFEST not in old_files:
                raise ValueError("Existing unowned payload: manual migration required")
            validate(destination, service_files=True)
        backup_root.mkdir(parents=True, exist_ok=True)
        backup = Path(tempfile.mkdtemp(prefix="previous-", dir=backup_root))
        for name in old_files:
            target = backup / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(destination / name, target)
        if inventory(backup) != old_files:
            raise ValueError("Backup verification failed")
        barrier.write_text(json.dumps({"stage": str(package), "backup": str(backup),
                                      "old_files": old_files, "new_files": inventory(package)}) + "\n", encoding="utf-8")
        for name in new["files"]:
            target = plain_path(destination / name)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(package / name, target)
        # Delete only previously owned, unchanged obsolete files, never directories.
        for name in old_files.keys() - new["files"].keys() - {MANIFEST}:
            target = plain_path(destination / name)
            if digest(target) != old_files[name]:
                raise ValueError(f"Old payload changed during delivery: {name}")
            target.unlink()
        shutil.copy2(package / MANIFEST, destination / MANIFEST)
        validate(destination, service_files=True)
        if inventory(package) != inventory(destination, service_files=True):
            raise ValueError("Source changed during delivery")
    except Exception as error:
        raise RuntimeError(f"Delivery stopped; retain {barrier}. Verified old payload backup: {backup}. {error}") from error
    barrier.unlink()
    return backup


def rollback(destination):
    """Explicit local recovery from the backup recorded before delivery writes."""
    destination = plain_path(destination)
    barrier = plain_path(destination / "publish.lock")
    state = json.loads(barrier.read_text(encoding="utf-8"))
    if not all(key in state for key in ("backup", "old_files", "new_files")):
        raise ValueError("Delivery never reached the write phase; inspect the validation error before removing the barrier")
    backup = plain_path(state["backup"])
    if backup == destination or destination in backup.parents:
        raise ValueError("Invalid recovery backup location")
    old, new = state["old_files"], state["new_files"]
    for name in old.keys() | new.keys():
        relative_name(name)
    if inventory(backup) != old:
        raise ValueError("Recovery backup has changed")
    current = inventory(destination, service_files=True)
    if current.keys() - old.keys() - new.keys():
        raise ValueError("Unowned files appeared during delivery; inspect before recovery")
    for name in old:
        target = plain_path(destination / name)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(backup / name, target)
    for name in current.keys() - old.keys():
        plain_path(destination / name).unlink()
    if inventory(destination, service_files=True) != old:
        raise ValueError("Recovery verification failed; barrier retained")
    barrier.unlink()
