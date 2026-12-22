"""Idempotent DDL for idempotent sends, template logs and template versions.

The same statements are used by Alembic revision 0026 and by the runtime
schema guard.  The guard exists because the production FastAPI service is
deployed on Vercel, where no separate migration job runs before traffic.
Every statement is safe to run repeatedly.
"""

from __future__ import annotations

SCHEMA_0026_STATEMENTS: tuple[str, ...] = (
    "ALTER TABLE templates ADD COLUMN IF NOT EXISTS published_version INTEGER",
    "ALTER TABLE email_logs ADD COLUMN IF NOT EXISTS template_id UUID",
    "ALTER TABLE email_logs ADD COLUMN IF NOT EXISTS template_alias VARCHAR(80)",
    "ALTER TABLE email_logs ADD COLUMN IF NOT EXISTS template_version INTEGER",
    "ALTER TABLE email_logs ADD COLUMN IF NOT EXISTS idempotency_scope VARCHAR(64)",
    "ALTER TABLE email_logs ADD COLUMN IF NOT EXISTS idempotency_key_hash VARCHAR(64)",
    "ALTER TABLE email_logs ADD COLUMN IF NOT EXISTS request_fingerprint VARCHAR(64)",
    "ALTER TABLE email_logs ADD COLUMN IF NOT EXISTS tags JSONB",
    """
    DO $$
    BEGIN
        IF NOT EXISTS (
            SELECT 1 FROM pg_constraint
            WHERE conname = 'fk_email_logs_template_id_templates'
        ) THEN
            ALTER TABLE email_logs
                ADD CONSTRAINT fk_email_logs_template_id_templates
                FOREIGN KEY (template_id) REFERENCES templates(id) ON DELETE SET NULL;
        END IF;
    END $$
    """,
    """
    CREATE TABLE IF NOT EXISTS template_versions (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        template_id UUID NOT NULL REFERENCES templates(id) ON DELETE CASCADE,
        user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        version INTEGER NOT NULL,
        name VARCHAR(160) NOT NULL,
        alias VARCHAR(80) NOT NULL,
        subject VARCHAR(998) NOT NULL DEFAULT '',
        html TEXT NOT NULL DEFAULT '',
        react_source TEXT NOT NULL DEFAULT '',
        body_text TEXT NOT NULL DEFAULT '',
        from_name VARCHAR(120) NOT NULL DEFAULT '',
        from_email VARCHAR(320) NOT NULL DEFAULT '',
        reply_to VARCHAR(320) NOT NULL DEFAULT '',
        preview_text VARCHAR(998) NOT NULL DEFAULT '',
        variables JSONB NOT NULL DEFAULT '[]'::jsonb,
        document JSONB,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        CONSTRAINT uq_template_versions_template_version UNIQUE (template_id, version)
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_template_versions_template_id ON template_versions (template_id)",
    "CREATE INDEX IF NOT EXISTS ix_template_versions_user_id ON template_versions (user_id)",
    "ALTER TABLE template_versions ENABLE ROW LEVEL SECURITY",
    "CREATE INDEX IF NOT EXISTS ix_email_logs_template_id ON email_logs (template_id)",
    "CREATE INDEX IF NOT EXISTS ix_email_logs_template_alias ON email_logs (template_alias)",
    """
    CREATE UNIQUE INDEX IF NOT EXISTS uq_email_logs_idempotency
        ON email_logs (user_id, idempotency_scope, idempotency_key_hash)
        WHERE idempotency_key_hash IS NOT NULL
    """,
    """
    DO $$
    BEGIN
        ALTER TABLE email_logs DROP CONSTRAINT IF EXISTS email_logs_kind_check;
        ALTER TABLE email_logs
            ADD CONSTRAINT email_logs_kind_check
            CHECK (kind IN ('api', 'invite', 'template_test'));
    EXCEPTION WHEN duplicate_object THEN
        NULL;
    END $$
    """,
    """
    INSERT INTO template_versions (
        template_id, user_id, version, name, alias, subject, html,
        react_source, body_text, from_name, from_email, reply_to,
        preview_text, variables, document
    )
    SELECT
        t.id, t.user_id, 1, t.name, t.alias, t.subject, t.html,
        t.react_source, t.body_text, t.from_name, t.from_email, t.reply_to,
        t.preview_text, t.variables, t.document
    FROM templates t
    WHERE t.status = 'published'
      AND NOT EXISTS (
          SELECT 1 FROM template_versions v WHERE v.template_id = t.id
      )
    ON CONFLICT (template_id, version) DO NOTHING
    """,
    """
    UPDATE templates t
    SET published_version = 1
    WHERE t.status = 'published'
      AND t.published_version IS NULL
      AND EXISTS (
          SELECT 1 FROM template_versions v
          WHERE v.template_id = t.id AND v.version = 1
      )
    """,
)

SCHEMA_0026_DOWNGRADE_STATEMENTS: tuple[str, ...] = (
    "DROP INDEX IF EXISTS uq_email_logs_idempotency",
    "DROP INDEX IF EXISTS ix_email_logs_template_alias",
    "DROP INDEX IF EXISTS ix_email_logs_template_id",
    "ALTER TABLE email_logs DROP CONSTRAINT IF EXISTS fk_email_logs_template_id_templates",
    "ALTER TABLE email_logs DROP COLUMN IF EXISTS tags",
    "ALTER TABLE email_logs DROP COLUMN IF EXISTS request_fingerprint",
    "ALTER TABLE email_logs DROP COLUMN IF EXISTS idempotency_key_hash",
    "ALTER TABLE email_logs DROP COLUMN IF EXISTS idempotency_scope",
    "ALTER TABLE email_logs DROP COLUMN IF EXISTS template_version",
    "ALTER TABLE email_logs DROP COLUMN IF EXISTS template_alias",
    "ALTER TABLE email_logs DROP COLUMN IF EXISTS template_id",
    "DROP TABLE IF EXISTS template_versions",
    "ALTER TABLE templates DROP COLUMN IF EXISTS published_version",
    "ALTER TABLE email_logs DROP CONSTRAINT IF EXISTS email_logs_kind_check",
    """
    ALTER TABLE email_logs
        ADD CONSTRAINT email_logs_kind_check CHECK (kind IN ('api', 'invite'))
    """,
)
