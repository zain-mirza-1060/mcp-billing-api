import time

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.database.base import Base
from app.models import *
from environments.config import settings

DB_USER = settings.DB_USER
DB_PASSWORD = settings.DB_PASSWORD
DB_HOST = settings.DB_HOST
DB_PORT = str(settings.DB_PORT)
DB_NAME = settings.DB_NAME

DATABASE_URL = f"postgresql://{DB_USER}:<DATABASE_PASSWORD>@{DB_HOST}:{DB_PORT}/{DB_NAME}"

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def wait_for_db():
    max_retries = 30
    retry_count = 0
    while retry_count < max_retries:
        try:
            db = SessionLocal()
            db.execute(text("SELECT 1"))
            db.close()
            return True
        except Exception:
            retry_count += 1
            time.sleep(2)
    raise Exception("Could not connect to database after maximum retries")


def init_db():
    wait_for_db()
    Base.metadata.create_all(bind=engine)
