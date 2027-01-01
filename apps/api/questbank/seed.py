"""Create demo data. Running it twice changes nothing."""

from sqlalchemy.engine import make_url

from questbank.db import SessionLocal
from questbank.identity.repository import SessionRepository, UserRepository
from questbank.identity.service import IdentityService
from questbank.settings import get_settings

DEMO_EMAIL = "demo@example.com"


def main() -> None:
    if make_url(get_settings().database_url).host not in {"localhost", "db"}:
        raise SystemExit("Refusing to seed a database that isn't local")
    with SessionLocal() as db:
        users = UserRepository(db)
        if users.get_by_email(DEMO_EMAIL) is not None:
            print("Demo user already exists")
            return
        service = IdentityService(db, users, SessionRepository(db))
        service.register(DEMO_EMAIL, "demo-password-123", "Demo", "America/Los_Angeles")
        print(f"Created {DEMO_EMAIL}")


if __name__ == "__main__":
    main()
