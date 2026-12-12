"""
tests/test_users/test_bootstrap_admin.py

AUDIT-002: initial administrator bootstrap (service + CLI script).
"""
import asyncio
import io
import sys
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.database import Base
from app.core.exceptions import AdminBootstrapError
from app.core.security import hash_password, verify_password
from app.models.user import User, UserRole
from app.repositories.user_repository import UserRepository
from app.services.user_service import BootstrapOutcome, UserService

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import create_admin  # noqa: E402

STRONG = "Adm1nStrongPass"


def _service(db: AsyncSession) -> UserService:
    return UserService(UserRepository(db))


async def _count_admins(db: AsyncSession) -> int:
    return (await db.execute(select(func.count()).select_from(User).where(User.role == UserRole.ADMIN))).scalar_one()


# ── Service-level behaviour ───────────────────────────────────────────────────

async def test_bootstrap_creates_first_admin(test_db: AsyncSession) -> None:
    result = await _service(test_db).bootstrap_admin(email="Root@Example.com", full_name="Root", password=STRONG)
    await test_db.commit()
    assert result.outcome is BootstrapOutcome.CREATED
    assert result.user.role == UserRole.ADMIN
    assert result.user.email == "root@example.com"
    assert result.user.hashed_password != STRONG
    assert verify_password(STRONG, result.user.hashed_password)


async def test_bootstrap_is_idempotent_for_same_admin(test_db: AsyncSession) -> None:
    service = _service(test_db)
    await service.bootstrap_admin(email="root@example.com", full_name="Root", password=STRONG)
    await test_db.commit()
    again = await service.bootstrap_admin(email="root@example.com", full_name="Root", password="Different1x")
    assert again.outcome is BootstrapOutcome.ALREADY_ADMIN
    assert await _count_admins(test_db) == 1
    # The existing credentials are not overwritten.
    assert verify_password(STRONG, again.user.hashed_password)


async def test_bootstrap_refuses_second_admin(test_db: AsyncSession, admin_user) -> None:
    with pytest.raises(AdminBootstrapError):
        await _service(test_db).bootstrap_admin(email="other@example.com", full_name="Other", password=STRONG)
    assert await _count_admins(test_db) == 1


async def test_bootstrap_refuses_existing_email_without_explicit_promotion(
    test_db: AsyncSession, public_user
) -> None:
    with pytest.raises(AdminBootstrapError):
        await _service(test_db).bootstrap_admin(email="testuser@example.com", full_name="X", password="TestPass1")
    await test_db.refresh(public_user)
    assert public_user.role == UserRole.PUBLIC_USER


async def test_bootstrap_promotion_requires_account_password(test_db: AsyncSession, public_user) -> None:
    with pytest.raises(AdminBootstrapError):
        await _service(test_db).bootstrap_admin(
            email="testuser@example.com", full_name="X", password="WrongPass1", promote_existing=True
        )
    await test_db.refresh(public_user)
    assert public_user.role == UserRole.PUBLIC_USER


async def test_bootstrap_explicit_promotion_with_password(test_db: AsyncSession, public_user) -> None:
    result = await _service(test_db).bootstrap_admin(
        email="testuser@example.com", full_name="X", password="TestPass1", promote_existing=True
    )
    assert result.outcome is BootstrapOutcome.PROMOTED
    assert result.user.role == UserRole.ADMIN and result.user.is_active


async def test_bootstrap_promotion_refused_once_an_admin_exists(
    test_db: AsyncSession, admin_user, public_user
) -> None:
    with pytest.raises(AdminBootstrapError):
        await _service(test_db).bootstrap_admin(
            email="testuser@example.com", full_name="X", password="TestPass1", promote_existing=True
        )


async def test_bootstrap_allowed_when_only_inactive_admins_exist(test_db: AsyncSession) -> None:
    test_db.add(
        User(
            full_name="Dormant",
            email="dormant@example.com",
            hashed_password=hash_password("Dormant123"),
            role=UserRole.ADMIN,
            is_active=False,
        )
    )
    await test_db.commit()
    result = await _service(test_db).bootstrap_admin(email="fresh@example.com", full_name="Fresh", password=STRONG)
    assert result.outcome is BootstrapOutcome.CREATED


# ── CLI script ────────────────────────────────────────────────────────────────

class _FakeTTY(io.StringIO):
    def isatty(self) -> bool:  # noqa: D401
        return True


@pytest.fixture
def cli_db(tmp_path: Path):
    """File-backed SQLite DB usable across the script's own event loop."""
    url = f"sqlite+aiosqlite:///{tmp_path / 'bootstrap.db'}"
    engine = create_async_engine(url, poolclass=NullPool)

    async def _create() -> None:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(_create())
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    yield factory
    asyncio.run(engine.dispose())


def _run_cli(args: list[str], stdin: io.StringIO, factory, prompt=None):
    out, err = io.StringIO(), io.StringIO()
    kwargs = {"stdin": stdin, "stdout": out, "stderr": err, "session_factory": factory}
    if prompt is not None:
        kwargs["prompt"] = prompt
    code = create_admin.main(args, **kwargs)
    return code, out.getvalue(), err.getvalue()


def _admins_in(factory) -> list[User]:
    async def _q():
        async with factory() as s:
            return list((await s.execute(select(User).where(User.role == UserRole.ADMIN))).scalars())

    return asyncio.run(_q())


def test_cli_has_no_password_argument() -> None:
    parser = create_admin.build_parser()
    options = {opt for action in parser._actions for opt in action.option_strings}
    assert not any("password" in opt and opt != "--password-stdin" for opt in options)
    with pytest.raises(SystemExit):
        parser.parse_args(["--email", "a@example.com", "--password", STRONG])


def test_cli_creates_admin_from_stdin_without_printing_secrets(cli_db) -> None:
    code, out, err = _run_cli(
        ["--email", "ops@example.com", "--full-name", "Ops Admin", "--password-stdin"],
        io.StringIO(STRONG + "\n"),
        cli_db,
    )
    assert code == create_admin.EXIT_OK, err
    assert "Created initial ADMIN account" in out
    assert STRONG not in out + err
    admins = _admins_in(cli_db)
    assert [a.email for a in admins] == ["ops@example.com"]
    assert admins[0].hashed_password not in out + err


def test_cli_rerun_is_idempotent(cli_db) -> None:
    args = ["--email", "ops@example.com", "--password-stdin"]
    assert _run_cli(args, io.StringIO(STRONG + "\n"), cli_db)[0] == 0
    code, out, _ = _run_cli(args, io.StringIO(STRONG + "\n"), cli_db)
    assert code == create_admin.EXIT_OK
    assert "already an active ADMIN" in out
    assert len(_admins_in(cli_db)) == 1


def test_cli_refuses_additional_admin(cli_db) -> None:
    assert _run_cli(["--email", "ops@example.com", "--password-stdin"], io.StringIO(STRONG + "\n"), cli_db)[0] == 0
    code, _, err = _run_cli(["--email", "second@example.com", "--password-stdin"], io.StringIO(STRONG + "\n"), cli_db)
    assert code == create_admin.EXIT_REFUSED
    assert "already exists" in err
    assert len(_admins_in(cli_db)) == 1


@pytest.mark.parametrize(
    "email,password",
    [("not-an-email", STRONG), ("ops@example.com", "short1"), ("ops@example.com", "onlyletterspassword")],
)
def test_cli_validates_input_without_echoing_it(cli_db, email: str, password: str) -> None:
    code, out, err = _run_cli(["--email", email, "--password-stdin"], io.StringIO(password + "\n"), cli_db)
    assert code == create_admin.EXIT_INVALID
    assert password not in out + err
    assert _admins_in(cli_db) == []


def test_cli_rejects_empty_stdin_password(cli_db) -> None:
    code, _, err = _run_cli(["--email", "ops@example.com", "--password-stdin"], io.StringIO(""), cli_db)
    assert code == create_admin.EXIT_INVALID
    assert "No password" in err


def test_cli_requires_tty_or_stdin_flag(cli_db) -> None:
    code, _, err = _run_cli(["--email", "ops@example.com"], io.StringIO(STRONG + "\n"), cli_db)
    assert code == create_admin.EXIT_INVALID
    assert "--password-stdin" in err


def test_cli_interactive_prompt_requires_matching_confirmation(cli_db) -> None:
    answers = iter([STRONG, STRONG + "x"])
    code, _, err = _run_cli(["--email", "ops@example.com"], _FakeTTY(), cli_db, prompt=lambda _: next(answers))
    assert code == create_admin.EXIT_INVALID
    assert "do not match" in err

    answers = iter([STRONG, STRONG])
    code, _, _ = _run_cli(["--email", "ops@example.com"], _FakeTTY(), cli_db, prompt=lambda _: next(answers))
    assert code == create_admin.EXIT_OK
