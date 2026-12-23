"""Host-only account provisioning and administration commands."""

import argparse
import sys
import warnings
from getpass import GetPassWarning, getpass
from uuid import UUID, uuid4

from sqlalchemy.exc import SQLAlchemyError

from backend.app.core.settings import SettingsError, get_settings
from backend.app.db.auth import prune_login_buckets
from backend.app.db.session import create_database_engine, create_session_factory
from backend.app.domain.accounts import administer_account, provision_user
from backend.app.domain.auth import AuthError

_ACTIONS = {
    "disable-user": "disable",
    "enable-user": "enable",
    "revoke-sessions": "revoke_sessions",
}


def _password(prompt: str) -> str:
    if not sys.stdin.isatty():
        raise ValueError("Password input requires an interactive terminal.")
    with warnings.catch_warnings():
        warnings.simplefilter("error", GetPassWarning)
        return getpass(prompt)


def _new_password() -> str:
    first = _password("New account password: ")
    if first != _password("Confirm new account password: "):
        raise ValueError("Passwords do not match.")
    return first


def _arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("bootstrap-admin", "create-user", *_ACTIONS):
        sub = commands.add_parser(command)
        sub.add_argument("--workspace-id", type=UUID, required=True)
        if command != "bootstrap-admin":
            sub.add_argument("--admin-login", required=True)
        if command in {"bootstrap-admin", "create-user"}:
            sub.add_argument("--login-name", required=True)
        else:
            sub.add_argument("--user-id", type=UUID, required=True)

    commands.add_parser("prune-login-buckets")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _arguments(argv)
    try:
        engine = create_database_engine(get_settings())
        try:
            with create_session_factory(engine)() as session:
                if args.command == "prune-login-buckets":
                    with session.begin():
                        count = prune_login_buckets(session)
                    print(f"Expired login buckets removed: {count}")
                    return 0

                request_id = str(uuid4())
                admin = None
                if args.command != "bootstrap-admin":
                    admin = (args.admin_login, _password("Administrator password: "))
                if args.command in {"bootstrap-admin", "create-user"}:
                    user_id = provision_user(
                        session,
                        args.workspace_id,
                        args.login_name,
                        _new_password(),
                        host_admin=admin,
                        request_id=request_id,
                    )
                    print(f"Created user {user_id}. Request ID: {request_id}")
                else:
                    administer_account(
                        session,
                        args.workspace_id,
                        args.user_id,
                        _ACTIONS[args.command],
                        host_admin=admin,
                        request_id=request_id,
                    )
                    print(f"Account operation completed. Request ID: {request_id}")
        finally:
            engine.dispose()
    except AuthError as error:
        print(f"Account operation rejected: {error.code}", file=sys.stderr)
        return 1
    except (GetPassWarning, ValueError, EOFError):
        print(
            "Invalid account or password input. An interactive terminal is required.",
            file=sys.stderr,
        )
        return 1
    except (SettingsError, SQLAlchemyError):
        print(
            "Account operation failed. Check application configuration and schema.", file=sys.stderr
        )
        return 1
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
