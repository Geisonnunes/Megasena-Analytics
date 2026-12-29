import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError

from app.db import Base
from app.models import Contest, DrawnNumber, PrizeTier
from datetime import date


def _contest(n=1):
    return Contest(contest_number=n, draw_date=date(2000, 1, 1), accumulated=False, raw_response={})


def test_unique_number_per_contest(session):
    c = _contest()
    c.numbers = [DrawnNumber(number=7), DrawnNumber(number=7)]
    session.add(c)
    with pytest.raises(IntegrityError):
        session.commit()


@pytest.mark.parametrize("bad", [0, 61, -3])
def test_number_range_enforced_by_database(session, bad):
    c = _contest()
    c.numbers = [DrawnNumber(number=bad)]
    session.add(c)
    with pytest.raises(IntegrityError):
        session.commit()


def test_contest_number_unique(session):
    session.add_all([_contest(1), _contest(1)])
    with pytest.raises(IntegrityError):
        session.commit()


def test_negative_prize_rejected(session):
    c = _contest()
    c.prize_tiers = [PrizeTier(tier=1, winners=-1, prize_amount=0)]
    session.add(c)
    with pytest.raises(IntegrityError):
        session.commit()


def test_migrations_match_models(tmp_path):
    """`alembic upgrade head` deve produzir exatamente o schema dos modelos."""
    url = f"sqlite:///{tmp_path / 'm.db'}"
    cfg = Config("../alembic.ini")
    cfg.set_main_option("script_location", "../database/migrations")
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")
    engine = create_engine(url)
    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert diff == []
    command.downgrade(cfg, "base")
