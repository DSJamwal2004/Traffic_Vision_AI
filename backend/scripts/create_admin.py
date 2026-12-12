"""
scripts/create_admin.py

Initial-administrator bootstrap for TrafficVision AI (AUDIT-002).

Creates the FIRST active ADMIN account on a fresh database. It is idempotent
and deliberately refuses to mint further administrators once an active ADMIN
exists — additional roles are granted through the ADMIN-only API
(PATCH /api/v1/users/{user_id}/role).

Usage (from the backend/ directory, with DATABASE_URL / JWT_SECRET_KEY set):

    # Interactive: password prompted twice, never echoed
    python scripts/create_admin.py --email admin@example.com --full-name "Ops Admin"

    # Non-interactive (CI / container): password read from the first line of stdin
    printf '%s\n' "$ADMIN_PASSWORD" | python scripts/create_admin.py \
        --email admin@example.com --password-stdin

    # Explicitly promote an EXISTING account (requires that account's password)
    python scripts/create_admin.py --email someone@example.com --promote-existing

Passwords are never accepted as command-line arguments and are never printed,
nor are password hashes, JWT secrets or database URLs.

Exit codes:
    0  admin created, promoted, or already present (idempotent re-run)
    1  invalid input or unexpected error
    2  bootstrap refused (an active ADMIN already exists, email taken, ...)
"""
from __future__ import annotations

import argparse
import asyncio
import getpass
import sys
from collections.abc import Callable
from pathlib import Path
from typing import TextIO

# Allow `python scripts/create_admin.py` from backend/ without installation.
_BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from pydantic import ValidationError  # noqa: E402

from app.core.exceptions import AdminBootstrapError  # noqa: E402
from app.repositories.user_repository import UserRepository  # noqa: E402
from app.schemas.auth import RegisterRequest  # noqa: E402
from app.services.user_service import BootstrapOutcome, BootstrapResult, UserService  # noqa: E402

EXIT_OK = 0
EXIT_INVALID = 1
EXIT_REFUSED = 2


class PasswordInputError(Exception):
    """Raised when a password cannot be obtained safely."""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Create the initial TrafficVision AI administrator (idempotent).",
    )
    parser.add_argument("--email", required=True, help="Email address of the administrator.")
    parser.add_argument(
        "--full-name",
        default="Administrator",
        help="Display name for a newly created administrator (default: Administrator).",
    )
    parser.add_argument(
        "--password-stdin",
        action="store_true",
        help="Read the password from the first line of standard input instead of prompting.",
    )
    parser.add_argument(
        "--promote-existing",
        action="store_true",
        help=(
            "Promote an existing account with this email to ADMIN. Requires that "
            "account's current password. Only allowed while no active ADMIN exists."
        ),
    )
    return parser


def read_password(
    *,
    from_stdin: bool,
    confirm: bool,
    stdin: TextIO,
    prompt: Callable[[str], str] = getpass.getpass,
) -> str:
    """Obtain the password without ever taking it from argv."""
    if from_stdin:
        line = stdin.readline()
        password = line.rstrip("\r\n")
        if not password:
            raise PasswordInputError("No password received on standard input.")
        return password

    if not stdin.isatty():
        raise PasswordInputError(
            "No interactive terminal available. Use --password-stdin to pipe the password."
        )
    password = prompt("Password: ")
    if confirm and prompt("Confirm password: ") != password:
        raise PasswordInputError("Passwords do not match.")
    return password


def format_validation_error(exc: ValidationError) -> str:
    """Render validation errors WITHOUT echoing the submitted values."""
    lines = []
    for err in exc.errors():
        field = ".".join(str(part) for part in err.get("loc", ())) or "input"
        lines.append(f"  - {field}: {err.get('msg', 'invalid value')}")
    return "\n".join(lines)


async def run_bootstrap(
    session_factory: Callable,
    *,
    email: str,
    full_name: str,
    password: str,
    promote_existing: bool,
) -> BootstrapResult:
    """Run the bootstrap in a single transaction (committed only on success)."""
    async with session_factory() as session:
        try:
            service = UserService(UserRepository(session))
            result = await service.bootstrap_admin(
                email=email,
                full_name=full_name,
                password=password,
                promote_existing=promote_existing,
            )
            await session.commit()
            return result
        except Exception:
            await session.rollback()
            raise


def main(
    argv: list[str] | None = None,
    *,
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
    session_factory: Callable | None = None,
    prompt: Callable[[str], str] = getpass.getpass,
) -> int:
    stdin = stdin if stdin is not None else sys.stdin
    stdout = stdout if stdout is not None else sys.stdout
    stderr = stderr if stderr is not None else sys.stderr
    args = build_parser().parse_args(argv)

    try:
        password = read_password(
            from_stdin=args.password_stdin,
            confirm=not args.promote_existing,
            stdin=stdin,
            prompt=prompt,
        )
    except PasswordInputError as exc:
        print(f"Error: {exc}", file=stderr)
        return EXIT_INVALID

    try:
        # Reuse the public registration rules for email, name and password strength.
        validated = RegisterRequest(full_name=args.full_name, email=args.email, password=password)
    except ValidationError as exc:
        print("Error: invalid administrator details:\n" + format_validation_error(exc), file=stderr)
        return EXIT_INVALID

    owns_engine = session_factory is None
    if owns_engine:
        from app.core.database import AsyncSessionLocal  # noqa: PLC0415

        session_factory = AsyncSessionLocal

    async def _run() -> BootstrapResult:
        try:
            return await run_bootstrap(
                session_factory,
                email=str(validated.email),
                full_name=validated.full_name,
                password=validated.password,
                promote_existing=args.promote_existing,
            )
        finally:
            if owns_engine:
                from app.core.database import engine  # noqa: PLC0415

                await engine.dispose()

    try:
        result = asyncio.run(_run())
    except AdminBootstrapError as exc:
        print(f"Bootstrap refused: {exc.message}", file=stderr)
        return EXIT_REFUSED
    except Exception as exc:  # pragma: no cover - unexpected infrastructure errors
        print(f"Error: bootstrap failed ({type(exc).__name__}).", file=stderr)
        return EXIT_INVALID

    messages = {
        BootstrapOutcome.CREATED: "Created initial ADMIN account",
        BootstrapOutcome.PROMOTED: "Promoted existing account to ADMIN",
        BootstrapOutcome.ALREADY_ADMIN: "Account is already an active ADMIN; nothing changed",
    }
    print(f"{messages[result.outcome]}: {result.user.email} (id={result.user.id})", file=stdout)
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
