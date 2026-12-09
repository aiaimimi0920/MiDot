"""Build, verify and deliver the current local MiDot runtime to Release/MiDot."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

from release_artifacts import binary_platform, deliver, digest, plain_path, seal

REPOSITORY = Path(__file__).resolve().parents[2]


def defaults():
    if os.name == "nt":
        public = Path(os.environ.get("PUBLIC", "C:/Users/Public"))
        return public / "Project/Release/MiDot", public / "BuildStaging/MiDot"
    return Path.home() / "Project/Release/MiDot", Path.home() / ".cache/MiDot/build-staging"


def output(command, cwd=None):
    return subprocess.check_output(command, cwd=cwd, text=True, encoding="utf-8", errors="strict").strip()


def run(command, cwd, log, env=None, timeout=None, reject_errors=False):
    with log.open("w", encoding="utf-8") as stream:
        subprocess.run(command, cwd=cwd, env=env, stdout=stream, stderr=subprocess.STDOUT,
                       check=True, timeout=timeout)
    text = log.read_text(encoding="utf-8")
    if reject_errors and re.search(r"(?m)^(?:SCRIPT |SHADER )?ERROR:", text):
        raise RuntimeError(f"Runtime check reported errors: {log}")
    return text


def main():
    default_destination, default_staging = defaults()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, default=REPOSITORY / "engine")
    parser.add_argument("--destination", type=Path, default=default_destination)
    parser.add_argument("--staging-root", type=Path, default=default_staging)
    parser.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1))
    parser.add_argument("--stage-only", action="store_true", help="Build and verify without delivery")
    parser.add_argument("--editor-only", action="store_true", help="Omit export templates explicitly")
    parser.add_argument("--skip-build", action="store_true", help="Reuse binaries only after commit/version/runtime checks")
    args = parser.parse_args()
    if args.jobs < 1 or platform.machine().lower() not in ("amd64", "x86_64") or sys.platform not in ("win32", "linux"):
        parser.error("Requires native Windows/Linux x64 and positive --jobs")
    engine = plain_path(args.engine)
    destination, staging_root = map(plain_path, (args.destination, args.staging_root))
    # Neither intermediate files nor archives may appear anywhere under Release.
    if any(part.lower() == "release" for part in staging_root.parts):
        raise ValueError("Staging must be outside Release")
    if destination == staging_root or staging_root in destination.parents or destination in staging_root.parents:
        raise ValueError("Staging and delivery must be separate trees")
    lock_path = REPOSITORY / "customizations/stack.lock.json"
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    lock_hash = digest(lock_path)
    config = json.loads((REPOSITORY / "customizations/release-build.json").read_text(encoding="utf-8"))
    head = output(["git", "rev-parse", "HEAD"], engine)
    if head != lock["integration"]["commit"] or config["upstream_commit"] != lock["upstream"]["commit"]:
        raise RuntimeError("Build identities differ from lock/release configuration")
    if output(["git", "status", "--porcelain"], engine):
        raise RuntimeError("Refusing to build a modified engine")
    if output(["git", "branch", "--show-current"], engine) != lock["integration"]["branch"]:
        raise RuntimeError("Expected the locked personal branch")
    staging_root.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=head[:9] + "-", dir=staging_root))
    print(f"Staging: {stage}", flush=True)
    (stage / "midot-stage.json").write_text(json.dumps({"schema": 1, "status": "building"}), encoding="utf-8")
    package = stage / "package"
    package.mkdir()
    windows = os.name == "nt"
    target_platform = "windows-x64" if windows else "linux-x64"
    scons_platform = "windows" if windows else "linuxbsd"
    extension = ".exe" if windows else ""
    targets = ["editor"] if args.editor_only else ["editor", "template_debug", "template_release"]
    flags = [f"platform={scons_platform}", "arch=x86_64", "dev_build=no", "tests=no",
             "debug_symbols=no", "accesskit=no", "module_color_scheme_enabled=yes"]
    flags += ["d3d12=no", "angle=no"] if windows else ["wayland=no", "x11=yes"]
    environment = os.environ.copy()
    environment["GODOT_VERSION_STATUS"] = config["version_status"]
    local_modules = [REPOSITORY / ".tools/scons-4.8.1", REPOSITORY / ".tools/godot-beta3-python"]
    python_paths = [environment["PYTHONPATH"]] if environment.get("PYTHONPATH") else []
    python_paths.extend(str(path) for path in local_modules if path.is_dir())
    if python_paths:
        environment["PYTHONPATH"] = os.pathsep.join(python_paths)
    if not args.skip_build:
        run([sys.executable, "-c", "import SCons, zstandard; "
             "assert tuple(map(int, SCons.__version__.split('.')[:3])) >= (4, 8, 1), 'SCons 4.8.1+ required'; "
             "print('SCons', SCons.__version__); print('zstandard', zstandard.__version__)"],
            engine, stage / "toolchain-check.log", environment)
    versions, binaries = {}, {}
    for target in targets:
        if not args.skip_build:
            run([sys.executable, "-m", "SCons", *flags, f"target={target}", f"-j{args.jobs}"],
                engine, stage / f"build-{target}.log", environment)
        binary = engine / "bin" / f"godot.{scons_platform}.{target}.x86_64{extension}"
        if binary_platform(binary) != target_platform:
            raise RuntimeError(f"Wrong platform: {binary}")
        versions[target] = output([str(binary), "--version"])
        if head[:9] not in versions[target] or f".{config['version_status']}." not in versions[target]:
            raise RuntimeError(f"Stale/mismatched binary: {binary}: {versions[target]}")
        binaries[target] = binary
    if len(set(versions.values())) != 1:
        raise RuntimeError("Editor and templates report different versions")
    entrypoint = "MiDot.exe" if windows else "MiDot"
    shutil.copy2(binaries["editor"], package / entrypoint)
    if windows:
        # This module dynamically loads its native runtime; do not omit it.
        dll = engine / "bin/SpoutLibrary.dll"
        if binary_platform(dll) != target_platform:
            raise RuntimeError("Missing or wrong-architecture SpoutLibrary.dll")
        shutil.copy2(dll, package / dll.name)
    else:
        dependencies = run(["ldd", str(package / entrypoint)], stage, stage / "ldd.log")
        if "not found" in dependencies:
            raise RuntimeError("Linux runtime dependencies are missing")
    for name in ("LICENSE.txt", "COPYRIGHT.txt"):
        shutil.copy2(engine / name, package / name)
    # Include vendored module licensing without shipping source or audit workspaces.
    licenses = package / "licenses"
    for folder in (engine / "modules/spine_godot", engine / "thirdparty/spout-library", engine / "thirdparty/material-color-utilities"):
        if folder.exists():
            for source in folder.rglob("*"):
                if source.is_file() and source.name.lower().startswith(("license", "copying", "copyright")):
                    target = licenses / source.relative_to(engine)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, target)
    if not args.editor_only:
        template_version = versions["editor"].split(".custom_build")[0]
        with zipfile.ZipFile(package / "MiDot-export-templates.tpz", "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("templates/version.txt", template_version + "\n")
            for target, suffix in (("template_debug", "debug"), ("template_release", "release")):
                filename = f"windows_{suffix}_x86_64.exe" if windows else f"linux_{suffix}.x86_64"
                archive.write(binaries[target], "templates/" + filename)
            if windows:
                archive.write(package / "SpoutLibrary.dll", "templates/SpoutLibrary.dll")
    probe = stage / "probe"
    probe.mkdir()
    (probe / "project.godot").write_text('config_version=5\n[application]\nconfig/name="MiDot release check"\nrun/main_scene="res://main.tscn"\n', encoding="utf-8")
    (probe / "main.gd").write_text('extends Node\nfunc _ready():\n\tprint("MIDOT_TEMPLATE_OK")\n\tget_tree().quit()\n', encoding="utf-8")
    (probe / "main.tscn").write_text('[gd_scene load_steps=2 format=3]\n[ext_resource type="Script" path="res://main.gd" id="1"]\n[node name="Main" type="Node"]\nscript = ExtResource("1")\n', encoding="utf-8")
    shutil.copy2(REPOSITORY / "customizations/scripts/probe-linux-editor.gd", probe / "probe.gd")
    before = {p.relative_to(package).as_posix(): digest(p) for p in package.rglob("*") if p.is_file()}
    check = run([str(package / entrypoint), "--headless", "--path", str(probe), "--script", "res://probe.gd"],
                stage, stage / "api-check.log", timeout=60, reject_errors=True)
    reports = [json.loads(line) for line in check.splitlines() if line.startswith('{"')]
    if len(reports) != 1 or reports[0].get("probe") != "npr_engine_api" or reports[0].get("missing") != []:
        raise RuntimeError("API check did not report completion")
    # Ensure the copied editor works without writing to its immutable package.
    run([str(package / entrypoint), "--headless", "--path", str(probe), "--editor", "--import"],
        stage, stage / "import-check.log", timeout=120, reject_errors=True)
    after = {p.relative_to(package).as_posix(): digest(p) for p in package.rglob("*") if p.is_file()}
    if before != after:
        raise RuntimeError("Editor wrote to its runtime package")
    if not args.editor_only:
        export_platform = "Windows Desktop" if windows else "Linux"
        (probe / "export_presets.cfg").write_text(
            '[preset.0]\nname="Smoke"\nplatform="' + export_platform + '"\nrunnable=true\n'
            'export_filter="all_resources"\ninclude_filter=""\nexclude_filter=""\n'
            '[preset.0.options]\nbinary_format/architecture="x86_64"\n', encoding="utf-8")
        pack = stage / "smoke.pck"
        run([str(package / entrypoint), "--headless", "--path", str(probe), "--export-pack", "Smoke", str(pack)],
            stage, stage / "export-check.log", timeout=120, reject_errors=True)
        if not pack.is_file() or pack.stat().st_size == 0:
            raise RuntimeError("Export check did not create a nonempty PCK")
        for target in targets[1:]:
            # Current templates disable path overrides. Exercise the shipped
            # archive using the normal exported-program/sibling-PCK layout.
            runtime = stage / f"run-{target}"
            runtime.mkdir()
            executable = runtime / f"smoke{extension}"
            suffix = "debug" if target == "template_debug" else "release"
            member = f"windows_{suffix}_x86_64.exe" if windows else f"linux_{suffix}.x86_64"
            with zipfile.ZipFile(package / "MiDot-export-templates.tpz") as archive:
                with archive.open("templates/" + member) as source, executable.open("wb") as destination_file:
                    shutil.copyfileobj(source, destination_file)
                if windows:
                    (runtime / "SpoutLibrary.dll").write_bytes(archive.read("templates/SpoutLibrary.dll"))
            executable.chmod(binaries[target].stat().st_mode)
            shutil.copy2(pack, runtime / "smoke.pck")
            text = run([str(executable), "--headless"],
                       runtime, stage / f"run-{target}.log", timeout=60, reject_errors=True)
            if "MIDOT_TEMPLATE_OK" not in text:
                raise RuntimeError(f"Template check did not complete: {target}")
    after = {p.relative_to(package).as_posix(): digest(p) for p in package.rglob("*") if p.is_file()}
    if before != after:
        raise RuntimeError("Runtime/export checks wrote to the immutable package")
    (package / "BUILD-INFO.txt").write_text(
        "MiDot local runtime package\n"
        "Install MiDot-export-templates.tpz using the editor's export template manager, if included.\n"
        "Windows exports using Spout require SpoutLibrary.dll beside the exported executable.\n"
        "Keep projects, logs, saves and caches outside this immutable runtime directory.\n"
        "Headless checks passed; GUI/GPU and other-machine compatibility are separate acceptance checks.\n",
        encoding="utf-8")
    if (output(["git", "rev-parse", "HEAD"], engine) != head
            or output(["git", "status", "--porcelain"], engine) or digest(lock_path) != lock_hash):
        raise RuntimeError("Source changed during build")
    seal(package, {"platform": target_platform, "entrypoint": entrypoint, "engine_commit": head,
                   "upstream_commit": lock["upstream"]["commit"], "stack_lock_sha256": lock_hash,
                   "engine_version": versions["editor"], "templates": not args.editor_only,
                   "build_flags": flags if not args.skip_build else None,
                   "build_host": platform.node() if not args.skip_build else None,
                   "build_system": platform.platform() if not args.skip_build else None,
                   "reused_binaries": args.skip_build, "headless_checks": "passed", "gui_verified": False,
                   "created_at_utc": datetime.now(timezone.utc).isoformat()})
    backup = None
    (stage / "midot-stage.json").write_text(json.dumps({"schema": 1, "status": "ready",
        "completed": datetime.now(timezone.utc).timestamp()}), encoding="utf-8")
    if not args.stage_only:
        backup = deliver(package, destination, staging_root / "delivery-backups")
    print(json.dumps({"package": str(package), "delivered_to": None if args.stage_only else str(destination),
                      "previous_payload_backup": str(backup) if backup else None}, ensure_ascii=False))


if __name__ == "__main__":
    main()
