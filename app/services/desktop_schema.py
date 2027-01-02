"""
app/services/desktop_schema.py
==============================
Adds the columns of the "one computer" rules to an existing desktop_device table (called from db_migrations.py).
New tables are made by create_all().
"""
from sqlalchemy import text

COLUMNS = {
    'kind': "VARCHAR(10) NOT NULL DEFAULT 'pc'",
    'hw_hash': 'VARCHAR(64) NULL',
    'moved_in': 'BOOLEAN NOT NULL DEFAULT FALSE',
    'blocked_at': 'TIMESTAMP NULL',
    'seen_after_block_at': 'TIMESTAMP NULL',
    'renew_secret': 'VARCHAR(64) NULL',
}


def migrate_desktop_device(app, db, inspector):
    if 'desktop_device' not in inspector.get_table_names():
        return
    have = {c['name'] for c in inspector.get_columns('desktop_device')}
    with db.engine.connect() as conn:
        for name, sql in COLUMNS.items():
            if name in have:
                continue
            try:
                conn.execute(text(f'ALTER TABLE desktop_device ADD COLUMN {name} {sql}'))
                conn.commit()
            except Exception:
                conn.rollback()
                app.logger.exception('desktop_device column migration failed: %s', name)
