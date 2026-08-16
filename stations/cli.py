"""Command line entry point: ``python -m stations``."""

from __future__ import annotations

import argparse
import logging
import sys

from .connection import BranchConnection, ConnectionError_
from .registry import BranchNotFoundError, Registry


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="stations", description="Station environment client.")
    parser.add_argument("--config", help="path to the station config (default: config/stations.json)")
    parser.add_argument("-v", "--verbose", action="store_true", help="log connection details")
    sub = parser.add_subparsers(dest="command", required=True)

    connect_cmd = sub.add_parser("connect", help="open a connection to a branch")
    connect_cmd.add_argument("branch", help="branch name or alias, e.g. midland_chambers_shy4")
    connect_cmd.add_argument(
        "--command",
        action="append",
        default=[],
        dest="commands",
        help="send a command once connected and print the reply (repeatable)",
    )
    connect_cmd.add_argument("--retries", type=int, default=2, help="connect retries (default: 2)")

    list_cmd = sub.add_parser("list", help="list known branches")
    list_cmd.add_argument("--environment", help="only show branches in this environment")
    list_cmd.add_argument("--station", help="only show branches at this station")

    return parser


def _cmd_connect(args: argparse.Namespace, registry: Registry) -> int:
    branch = registry.get(args.branch)
    conn = BranchConnection(branch).open(retries=args.retries)
    try:
        print(f"connected to {branch.name} ({branch.station}/{branch.environment}) at {branch.endpoint}")
        for command in args.commands:
            print(f"{command} -> {conn.query(command)}")
    finally:
        conn.close()
    return 0


def _cmd_list(args: argparse.Namespace, registry: Registry) -> int:
    branches = registry.filter(environment=args.environment, station=args.station)
    if not branches:
        print("no branches match", file=sys.stderr)
        return 1
    for branch in sorted(branches, key=lambda b: b.name):
        print(f"{branch.name:<28} {branch.environment:<12} {branch.endpoint:<48} {branch.description}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(levelname)s %(message)s",
    )

    try:
        registry = Registry.load(args.config)
        if args.command == "connect":
            return _cmd_connect(args, registry)
        return _cmd_list(args, registry)
    except (BranchNotFoundError, ConnectionError_, FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
