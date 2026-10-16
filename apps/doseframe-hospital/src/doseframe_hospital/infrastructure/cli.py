"""Command line: run the server, load the fictitious seed data, create an account."""

from __future__ import annotations

import argparse
import getpass
import os
import sys

from doseframe_hospital.adapters.persistence.users import AccountError, parse_roles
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

        settings = Settings.from_env()
        if settings.seed_on_start:
            # once, in this process, before uvicorn starts a worker or the reloader
            from doseframe_hospital.infrastructure.seeding import ensure_seed  # noqa: PLC0415

            seeded = DoseframeContainer.build(settings)
            print(ensure_seed(seeded, settings))
            seeded.engine.dispose()

        uvicorn.run(
            "doseframe_hospital.infrastructure.app:create_app",
            factory=True,
            host=args.host,
            port=args.port,
            reload=args.reload,
            access_log=False,  # the app logs method, path and status itself
        )
        return 0

    settings = Settings.from_env()
    container = DoseframeContainer.build(settings)
    if args.command == "seed":
        from doseframe_hospital.seed.loader import load_seed  # noqa: PLC0415

        print(load_seed(container, dev_accounts=settings.seed_dev_accounts))
        return 0

    password = os.environ.get("DOSEFRAME_NEW_PASSWORD") or getpass.getpass("Password: ")
    try:
        roles = parse_roles(args.roles.split(","))
        account = container.users.create(
            username=args.username, display_name=args.display_name, password=password, roles=roles
        )
    except AccountError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"created {account.username} with roles {sorted(r.value for r in roles)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
