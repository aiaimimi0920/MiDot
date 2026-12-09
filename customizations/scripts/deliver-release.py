"""Deliver a sealed local package, or explicitly restore a failed delivery."""
import argparse
import importlib.util
from pathlib import Path

from release_artifacts import deliver, rollback


def main():
    spec = importlib.util.spec_from_file_location("midot_build", Path(__file__).with_name("build-release.py"))
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    destination, staging = builder.defaults()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path, nargs="?")
    parser.add_argument("--destination", type=Path, default=destination)
    parser.add_argument("--backup-root", type=Path, default=staging / "delivery-backups")
    parser.add_argument("--rollback", action="store_true")
    args = parser.parse_args()
    if args.rollback:
        if args.package:
            parser.error("--rollback does not accept a package")
        rollback(args.destination)
        print(f"Previous local payload restored: {args.destination}")
    else:
        if not args.package:
            parser.error("A sealed package path is required")
        backup = deliver(args.package, args.destination, args.backup_root)
        print(f"Delivered to {args.destination}; old local payload backup: {backup}")


if __name__ == "__main__":
    main()
