"""Command line: run the server, load the fictitious seed data, create an account."""

from __future__ import annotations

import argparse
import getpass
import os
import sys

from doseframe import UserRole
from doseframe_hospital.infrastructure.container import DoseframeContainer
from doseframe_hospital.infrastructure.settings import Settings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="doseframe-hospital")
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="run the API server")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument("--reload", action="store_true")
    commands.add_parser("seed", help="load fictitious protocols and development accounts")
    user = commands.add_parser("create-user", help="create an account")
    user.add_argument("--username", required=True)
    user.add_argument("--display-name", required=True)
    user.add_argument("--roles", required=True, help="comma-separated: editor,approver,admin")
    args = parser.parse_args(argv)

    if args.command == "serve":
        import uvicorn  # noqa: PLC0415

        uvicorn.run(
            "doseframe_hospital.infrastructure.app:create_app",
            factory=True,
            host=args.host,
            port=args.port,
            reload=args.reload,
        )
        return 0

    container = DoseframeContainer.build(Settings.from_env())
    if args.command == "seed":
        from doseframe_hospital.seed.loader import load_seed  # noqa: PLC0415

        print(load_seed(container.services()))
        return 0

    password = os.environ.get("DOSEFRAME_NEW_PASSWORD") or getpass.getpass("Password: ")
    roles = frozenset(UserRole(r.strip()) for r in args.roles.split(",") if r.strip())
    account = container.users.create(
        username=args.username, display_name=args.display_name, password=password, roles=roles
    )
    print(f"created {account.username} with roles {sorted(r.value for r in roles)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
