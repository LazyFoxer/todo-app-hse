"""Separate optional categories and derive completion from actual duration."""

import sqlalchemy as sa

from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade():
    # Refuse inconsistent legacy data instead of silently changing its status.
    invalid = op.get_bind().scalar(
        sa.text(
            "SELECT count(*) FROM tasks WHERE completed != "
            "(duration_minutes IS NOT NULL)"
        )
    )
    if invalid:
        raise ValueError("Check task durations before migrating")
    op.execute(
        "CREATE TEMP TABLE links AS SELECT id, category_id FROM tasks "
        "WHERE category_id IS NOT NULL"
    )
    with op.batch_alter_table(
        "tasks",
        recreate="always",
        table_args=(
            sa.CheckConstraint("priority BETWEEN 1 AND 3"),
            sa.CheckConstraint("duration_minutes > 0"),
        ),
    ) as batch:
        batch.drop_index("ix_tasks_category_id")
        batch.drop_column("category_id")
        batch.drop_column("completed")
    op.create_table(
        "task_categories",
        sa.Column(
            "task_id",
            sa.Integer,
            sa.ForeignKey("tasks.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "category_id",
            sa.Integer,
            sa.ForeignKey("categories.id", ondelete="CASCADE"),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_task_categories_category_id", "task_categories", ["category_id"]
    )
    op.execute("INSERT INTO task_categories SELECT id, category_id FROM links")
    op.execute("DROP TABLE temp.links")


def downgrade():
    op.execute(
        "ALTER TABLE tasks ADD COLUMN completed BOOLEAN NOT NULL DEFAULT 0"
    )
    op.execute(
        "ALTER TABLE tasks ADD COLUMN category_id INTEGER "
        "REFERENCES categories(id) ON DELETE SET NULL"
    )
    op.execute(
        "UPDATE tasks SET completed = (duration_minutes IS NOT NULL), "
        "category_id = (SELECT category_id FROM task_categories "
        "WHERE task_id = tasks.id)"
    )
    op.create_index("ix_tasks_category_id", "tasks", ["category_id"])
    op.drop_table("task_categories")
