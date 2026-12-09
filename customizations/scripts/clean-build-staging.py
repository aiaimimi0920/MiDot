"""Preview or remove old completed MiDot stages; never remove recovery backups."""
import argparse
import importlib.util
import json
import math
import os
from pathlib import Path
import shutil
import time

from release_artifacts import plain_path, stage_guard, validate


def completed(stage):
    stage = plain_path(stage)
    marker = plain_path(stage / "midot-stage.json")
    state = json.loads(marker.read_text(encoding="utf-8"))
    if not isinstance(state, dict) or state.get("schema") != 1 or state.get("status") not in ("ready", "delivered"):
        raise ValueError("Unfinished build or delivery")
    stamp = state.get("completed")
    if not isinstance(stamp, (int, float)) or not math.isfinite(stamp) or stamp <= 0:
        raise ValueError("Invalid completion time")
    if state.get("destination"):
        destination = plain_path(state["destination"])
        if (destination / "publish.lock").exists():
            raise ValueError("Destination has an unresolved delivery")
    validate(stage / "package")
    # Check the whole stage, including logs/probes, before recursive deletion.
    def unreadable(error):
        raise error
    for directory, dirs, files in os.walk(stage, followlinks=False, onerror=unreadable):
        for name in dirs + files:
            item = plain_path(Path(directory) / name)
            if not item.is_file() and not item.is_dir():
                raise ValueError(f"Non-regular staging entry: {item}")
    return stamp


def clean(root, keep=2, days=7, apply=False):
    root = plain_path(root)
    if keep < 1 or days < 0 or not math.isfinite(days):
        raise ValueError("Keep at least one completed stage and use nonnegative finite days")
    if any(part.lower() in ("release", "engine", "export", ".received") for part in root.parts):
        raise ValueError("Refusing to clean a source, delivery or legacy output tree")
    candidates, results = [], []
    for stage in sorted(root.iterdir()):
        try:
            plain_path(stage)
            if not stage.is_dir() or stage.name == "delivery-backups":
                raise ValueError("Not a managed build stage")
            if not plain_path(stage / "midot-stage.json").is_file():
                raise ValueError("No MiDot stage ownership marker")
            with stage_guard(stage):
                stamp = completed(stage)
            candidates.append((stamp, stage))
        except (OSError, ValueError, TypeError) as error:
            results.append({"path": str(stage), "action": "preserve", "reason": str(error)})
    candidates.sort(reverse=True)
    cutoff = time.time() - days * 86400
    for index, (stamp, stage) in enumerate(candidates):
        action = "preserve" if index < keep or stamp > cutoff else "would-remove"
        if action == "would-remove" and apply:
            try:
                # Recheck ownership/state while holding the same mutex as delivery.
                with stage_guard(stage):
                    if completed(stage) != stamp or stage.parent != root:
                        raise ValueError("Stage changed since preview")
                    shutil.rmtree(stage)
                action = "removed"
            except (OSError, ValueError, TypeError) as error:
                results.append({"path": str(stage), "action": "preserve", "reason": str(error)})
                continue
        results.append({"path": str(stage), "action": action})
    return results


def main():
    spec = importlib.util.spec_from_file_location("midot_builder", Path(__file__).with_name("build-release.py"))
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging-root", type=Path, default=builder.defaults()[1])
    parser.add_argument("--keep", type=int, default=2)
    parser.add_argument("--days", type=float, default=7)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    print(json.dumps(clean(args.staging_root, args.keep, args.days, args.apply), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
