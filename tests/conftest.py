import os
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config

from satori import db


@pytest.fixture
def database(monkeypatch):
    url = sa.make_url(os.environ["TEST_DATABASE_URL"])
    schema = "satori_test_" + uuid4().hex
    admin = sa.create_engine(url)
    with admin.begin() as conn:
        conn.execute(
            sa.text("CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public")
        )
        conn.execute(sa.schema.CreateSchema(schema))
    test_url = url.update_query_dict({"options": f"-csearch_path={schema},public"})
    monkeypatch.setenv("DATABASE_URL", test_url.render_as_string(hide_password=False))
    db.engine.cache_clear()
    try:
        command.upgrade(Config("alembic.ini"), "head")
        yield db.engine()
    finally:
        db.engine().dispose()
        db.engine.cache_clear()
        with admin.begin() as conn:
            conn.execute(sa.schema.DropSchema(schema, cascade=True))
        admin.dispose()
