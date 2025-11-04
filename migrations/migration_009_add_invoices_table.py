"""
Migration: Add invoices table
Date: 2025-01-10
Description: Create invoices table for monthly billing
"""

import os
import sys

from sqlalchemy import create_engine, text

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from environments.config import settings


def run_migration():
    """Add invoices table to database"""

    # Construct database URL
    database_url = f"postgresql://{settings.DB_USER}:<DATABASE_PASSWORD_3>@{settings.DB_HOST}:{settings.DB_PORT}/{settings.DB_NAME}"

    # Database connection
    engine = create_engine(database_url)

    with engine.connect() as conn:
        # Drop table if exists and recreate
        conn.execute(text("DROP TABLE IF EXISTS invoices CASCADE;"))

        # Create invoices table
        conn.execute(
            text(
                """
            CREATE TABLE invoices (
                id SERIAL PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id),
                subscription_id INTEGER NOT NULL REFERENCES subscriptions(id),
                invoice_number VARCHAR UNIQUE NOT NULL,
                invoice_date TIMESTAMP NOT NULL DEFAULT NOW(),
                due_date TIMESTAMP NOT NULL,
                status VARCHAR NOT NULL DEFAULT 'pending',
                total_amount_cents INTEGER NOT NULL,
                currency VARCHAR NOT NULL DEFAULT 'USD',
                billing_period_start TIMESTAMP NOT NULL,
                billing_period_end TIMESTAMP NOT NULL,
                sent_at TIMESTAMP NULL,
                viewed_at TIMESTAMP NULL,
                paid_at TIMESTAMP NULL,
                created_at TIMESTAMP NOT NULL DEFAULT NOW(),
                updated_at TIMESTAMP NOT NULL DEFAULT NOW()
            );
        """
            )
        )

        # Create indexes
        conn.execute(
            text(
                """
            CREATE INDEX IF NOT EXISTS idx_invoices_user_id ON invoices(user_id);
        """
            )
        )

        conn.execute(
            text(
                """
            CREATE INDEX IF NOT EXISTS idx_invoices_subscription_id ON invoices(subscription_id);
        """
            )
        )

        conn.execute(
            text(
                """
            CREATE INDEX IF NOT EXISTS idx_invoices_invoice_number ON invoices(invoice_number);
        """
            )
        )

        conn.execute(
            text(
                """
            CREATE INDEX IF NOT EXISTS idx_invoices_status ON invoices(status);
        """
            )
        )

        conn.execute(
            text(
                """
            CREATE INDEX IF NOT EXISTS idx_invoices_created_at ON invoices(created_at);
        """
            )
        )

        conn.commit()
        print("Invoices table created successfully")


if __name__ == "__main__":
    run_migration()
