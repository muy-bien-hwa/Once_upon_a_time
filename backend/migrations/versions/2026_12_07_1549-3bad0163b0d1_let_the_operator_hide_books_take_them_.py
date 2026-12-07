"""let the operator hide books, take them back, and suspend a member

Revision ID: 3bad0163b0d1
Revises: 8f36c153d82d
Create Date: 2026-12-07 15:49:22.759275

D-19 (2026-12-07 PM 결정). 자동 생성이 못 잡아 **직접 적은 것 넷** (06-dev-guide 참고):
- reports의 "하나만 가리킴" CHECK를 넷으로 (이미 있는 CHECK 변경)
- users의 제재 CHECK 둘 (새 표가 아니라 이미 있는 표에 붙는 조건)
- books의 유일 색인을 **거둔 책을 뺀** 부분 색인으로 (거둔 갈래는 다시 펴낼 수 있어야 함)
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '3bad0163b0d1'
down_revision: Union[str, Sequence[str], None] = '8f36c153d82d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # ── 운영자가 책을 가리고 거둔다 ──
    op.add_column('books', sa.Column('hidden_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('books', sa.Column('removed_at', sa.DateTime(timezone=True), nullable=True))
    # 거둔 책은 유일 규칙에서 뺀다 → 거둔 갈래를 다시 펴낼 수 있다 (부결된 가지를 다시 올리는 것과 같게)
    op.drop_index('uq_books_sentence_id', table_name='books')
    op.create_index(
        'uq_books_sentence_id',
        'books',
        ['sentence_id'],
        unique=True,
        postgresql_where=sa.text('removed_at IS NULL'),
    )

    # ── 책도 신고할 수 있다 (자동 접힘은 없음 — 운영자가 보고 가린다) ──
    op.add_column('reports', sa.Column('book_id', sa.BigInteger(), nullable=True))
    op.create_foreign_key(op.f('fk_reports_book_id_books'), 'reports', 'books', ['book_id'], ['id'])
    op.create_unique_constraint(
        op.f('uq_reports_book_id_reporter_id'), 'reports', ['book_id', 'reporter_id']
    )
    op.drop_constraint(op.f('ck_reports_one_target'), 'reports', type_='check')
    op.create_check_constraint(
        'one_target', 'reports', 'num_nonnulls(sentence_id, post_id, comment_id, book_id) = 1'
    )

    # ── 이용 제한 (약관 제26조 ⑦) ──
    op.add_column('users', sa.Column('suspended_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('users', sa.Column('suspended_until', sa.DateTime(timezone=True), nullable=True))
    op.add_column('users', sa.Column('suspend_reason', sa.String(length=500), nullable=True))
    op.create_check_constraint(
        'suspend_pair', 'users', '(suspended_at IS NULL) = (suspend_reason IS NULL)'
    )
    op.create_check_constraint(
        'suspend_until_needs_start', 'users', 'suspended_until IS NULL OR suspended_at IS NOT NULL'
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(op.f('ck_users_suspend_until_needs_start'), 'users', type_='check')
    op.drop_constraint(op.f('ck_users_suspend_pair'), 'users', type_='check')
    op.drop_column('users', 'suspend_reason')
    op.drop_column('users', 'suspended_until')
    op.drop_column('users', 'suspended_at')

    op.drop_constraint(op.f('ck_reports_one_target'), 'reports', type_='check')
    op.create_check_constraint(
        'one_target', 'reports', 'num_nonnulls(sentence_id, post_id, comment_id) = 1'
    )
    op.drop_constraint(op.f('uq_reports_book_id_reporter_id'), 'reports', type_='unique')
    op.drop_constraint(op.f('fk_reports_book_id_books'), 'reports', type_='foreignkey')
    op.drop_column('reports', 'book_id')

    # 되돌릴 때는 거둔 책이 있으면 유일 규칙에 걸릴 수 있다 → 그 줄을 먼저 치워야 한다
    op.drop_index('uq_books_sentence_id', table_name='books', postgresql_where=sa.text('removed_at IS NULL'))
    op.drop_column('books', 'removed_at')
    op.drop_column('books', 'hidden_at')
    op.create_index('uq_books_sentence_id', 'books', ['sentence_id'], unique=True)
