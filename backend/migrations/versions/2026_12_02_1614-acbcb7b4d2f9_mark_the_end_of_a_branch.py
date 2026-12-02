"""mark the end of a branch

Revision ID: acbcb7b4d2f9
Revises: 4ae2683e93d1
Create Date: 2026-12-02 16:14:06.546475

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'acbcb7b4d2f9'
down_revision: Union[str, Sequence[str], None] = '4ae2683e93d1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('sentences', sa.Column('ended_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('sentences', sa.Column('ended_by_id', sa.BigInteger(), nullable=True))
    op.create_foreign_key(
        op.f('fk_sentences_ended_by_id_users'), 'sentences', 'users', ['ended_by_id'], ['id']
    )
    op.create_check_constraint(
        'ending_pair', 'sentences', '(ended_at IS NULL) = (ended_by_id IS NULL)'
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(op.f('ck_sentences_ending_pair'), 'sentences', type_='check')
    op.drop_constraint(op.f('fk_sentences_ended_by_id_users'), 'sentences', type_='foreignkey')
    op.drop_column('sentences', 'ended_by_id')
    op.drop_column('sentences', 'ended_at')
