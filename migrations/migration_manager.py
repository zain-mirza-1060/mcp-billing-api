#!/usr/bin/env python3

import logging
import os
import sys
from typing import List

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# Add the project root to Python path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from environments.config import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class MigrationManager:
    def __init__(self):
        self.db_user = settings.DB_USER
        self.db_password = settings.DB_PASSWORD
        self.db_host = settings.DB_HOST
        self.db_port = str(settings.DB_PORT)
        self.db_name = settings.DB_NAME

        self.database_url = f"postgresql://{self.db_user}:<DATABASE_PASSWORD_4>@{self.db_host}:{self.db_port}/{self.db_name}"
        self.engine = create_engine(self.database_url)
        self.SessionLocal = sessionmaker(
            autocommit=False, autoflush=False, bind=self.engine
        )

        self._create_migrations_table()

    def _create_migrations_table(self):
        """Create migrations tracking table"""
        with self.engine.connect() as conn:
            conn.execute(
                text(
                    """
                CREATE TABLE IF NOT EXISTS migrations (
                    id SERIAL PRIMARY KEY,
                    migration_name VARCHAR(255) UNIQUE NOT NULL,
                    executed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    status VARCHAR(50) DEFAULT 'completed'
                );
            """
                )
            )
            conn.commit()

    def get_executed_migrations(self) -> List[str]:
        """Get list of executed migrations"""
        with self.engine.connect() as conn:
            result = conn.execute(
                text("SELECT migration_name FROM migrations ORDER BY executed_at")
            )
            return [row[0] for row in result]

    def mark_migration_executed(self, migration_name: str):
        """Mark a migration as executed"""
        with self.engine.connect() as conn:
            conn.execute(
                text(
                    """
                INSERT INTO migrations (migration_name, executed_at, status)
                VALUES (:name, CURRENT_TIMESTAMP, 'completed')
                ON CONFLICT (migration_name) DO NOTHING
            """
                ),
                {"name": migration_name},
            )
            conn.commit()

    def run_migration(self, migration_name: str, migration_func):
        """Run a migration if it hasn't been executed"""
        executed = self.get_executed_migrations()

        if migration_name in executed:
            logger.info(f"Migration '{migration_name}' already executed, skipping...")
            return

        logger.info(f"Running migration: {migration_name}")
        try:
            migration_func()
            self.mark_migration_executed(migration_name)
            logger.info(f" Migration '{migration_name}' completed successfully")
        except Exception as e:
            logger.error(f" Migration '{migration_name}' failed: {str(e)}")
            raise e

    def run_all_migrations(self):
        """Run all pending migrations"""
        logger.info("=" * 60)
        logger.info("RUNNING ALL MIGRATIONS")
        logger.info("=" * 60)

        from migrations.migration_000_create_tables import (
            run_migration_000_create_tables,
        )
        from migrations.migration_001_model_changes import (
            run_migration_001_model_changes,
        )
        from migrations.migration_002_lago_seeding import run_migration_002_lago_seeding
        from migrations.migration_003_db_seeding import run_migration_003_db_seeding
        from migrations.migration_004_update_plans import run_migration_004_update_plans
        from migrations.migration_005_update_plan_limits import (
            run_migration_005_update_plan_limits,
        )
        from migrations.migration_007_subscription_management import (
            run_migration_007_subscription_management,
        )
        from migrations.migration_008_fix_metadata_column import (
            run_migration_008_fix_metadata_column,
        )

        migrations = [
            ("000_create_tables", run_migration_000_create_tables),
            ("001_model_changes", run_migration_001_model_changes),
            ("002_lago_seeding", run_migration_002_lago_seeding),
            ("003_db_seeding", run_migration_003_db_seeding),
            ("004_update_plans", run_migration_004_update_plans),
            ("005_update_plan_limits", run_migration_005_update_plan_limits),
            ("007_subscription_management", run_migration_007_subscription_management),
            ("008_fix_metadata_column", run_migration_008_fix_metadata_column),
        ]

        for migration_name, migration_func in migrations:
            self.run_migration(migration_name, migration_func)

        logger.info("=" * 60)
        logger.info("ALL MIGRATIONS COMPLETED!")
        logger.info("=" * 60)


def main():
    """Main function to run migrations"""
    manager = MigrationManager()
    manager.run_all_migrations()


if __name__ == "__main__":
    main()
