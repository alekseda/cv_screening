"""remove embeddings and pgvector

Scoring has used AI-judged relevance instead of embedding similarity since
0010, and the remaining embedding data was only a last-resort scoring
fallback, a debug ranking endpoint and an unread per-job table. This drops
all of it, along with the pgvector extension.

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-21

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_index("ix_candidate_job_embeddings_candidate_id", table_name="candidate_job_embeddings")
    op.drop_table("candidate_job_embeddings")

    op.drop_column("candidates", "embedding")
    op.drop_column("candidates", "embedding_error")
    op.drop_column("vacancies", "embedding")
    op.drop_column("vacancies", "responsibilities_embedding")
    op.drop_column("vacancies", "embedding_error")

    # Older databases created the columns above with pgvector's `vector` type
    # (see 0001); nothing uses the extension once they're gone.
    op.execute("DROP EXTENSION IF EXISTS vector")


def downgrade() -> None:
    # Restores the schema shape only, as plain float arrays (see 0001): the
    # dropped embedding data is not recoverable, and pgvector is not
    # reinstalled.
    embedding_type = postgresql.ARRAY(sa.Float)

    op.add_column("vacancies", sa.Column("embedding_error", sa.Text(), nullable=True))
    op.add_column("vacancies", sa.Column("responsibilities_embedding", embedding_type, nullable=True))
    op.add_column("vacancies", sa.Column("embedding", embedding_type, nullable=True))
    op.add_column("candidates", sa.Column("embedding_error", sa.Text(), nullable=True))
    op.add_column("candidates", sa.Column("embedding", embedding_type, nullable=True))

    op.create_table(
        "candidate_job_embeddings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "candidate_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("candidates.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("job_index", sa.Integer(), nullable=False),
        sa.Column("job_title", sa.String(500), nullable=True),
        sa.Column("source_text", sa.Text(), nullable=False),
        sa.Column("embedding", embedding_type, nullable=True),
    )
    op.create_index("ix_candidate_job_embeddings_candidate_id", "candidate_job_embeddings", ["candidate_id"])
