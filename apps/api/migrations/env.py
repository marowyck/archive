from __future__ import annotations

from alembic import context

from archive_api.db import get_engine
from archive_api.models import Base

with get_engine().connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
