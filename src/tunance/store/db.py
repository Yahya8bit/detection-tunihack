import os

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from .models import Base


def get_engine(url: str | None = None) -> Engine:
    url = url or os.environ.get("TUNANCE_DB", "sqlite:///tunance.db")  # Postgres = config switch
    eng = create_engine(url)
    Base.metadata.create_all(eng)
    return eng


def get_session(engine: Engine | None = None) -> Session:
    return sessionmaker(engine or get_engine(), expire_on_commit=False)()
