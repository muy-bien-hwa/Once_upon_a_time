"""publish a finished branch as a book in the library

Revision ID: f41874f2674d
Revises: acbcb7b4d2f9
Create Date: 2026-12-02 21:08:54.828663

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f41874f2674d'
down_revision: Union[str, Sequence[str], None] = 'acbcb7b4d2f9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # 끝맺은 가지(D-105)를 도서관에 펴낼지 묻는 투표 (D-107)
    # 낱말 주의: 펴내기·도서관이다. 약관 20·21조의 "출판"(운영자가 내는 종이책)과는 다른 일
    op.create_table('book_proposals',
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('sentence_id', sa.BigInteger(), nullable=False),
    sa.Column('proposer_id', sa.BigInteger(), nullable=False),
    sa.Column('closes_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('outcome', sa.String(length=10), server_default='open', nullable=False),
    sa.Column('decided_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("(outcome = 'open') = (decided_at IS NULL)", name=op.f('ck_book_proposals_decision_pair')),
    sa.CheckConstraint("outcome IN ('open', 'approved', 'rejected')", name=op.f('ck_book_proposals_outcome_valid')),
    sa.ForeignKeyConstraint(['proposer_id'], ['users.id'], name=op.f('fk_book_proposals_proposer_id_users')),
    sa.ForeignKeyConstraint(['sentence_id'], ['sentences.id'], name=op.f('fk_book_proposals_sentence_id_sentences')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_book_proposals'))
    )
    # 한 가지에 **열린** 투표는 하나만. 끝난 투표는 남으므로 부결된 가지를 곧바로 다시 올릴 수 있다
    op.create_index('uq_book_proposals_one_open_per_sentence', 'book_proposals', ['sentence_id'], unique=True, postgresql_where=sa.text("outcome = 'open'"))
    # 투표 명단 겸 표: 투표를 열 때 명단 사람 수만큼 줄을 깔고, 누르면 approve를 채움
    # (approve가 비어 있으면 아직 안 누른 사람 = 기권 → 찬성도 반대도 아님)
    op.create_table('book_ballots',
    sa.Column('proposal_id', sa.BigInteger(), nullable=False),
    sa.Column('user_id', sa.BigInteger(), nullable=False),
    sa.Column('approve', sa.Boolean(), nullable=True),
    sa.Column('voted_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('(approve IS NULL) = (voted_at IS NULL)', name=op.f('ck_book_ballots_ballot_pair')),
    sa.ForeignKeyConstraint(['proposal_id'], ['book_proposals.id'], name=op.f('fk_book_ballots_proposal_id_book_proposals')),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_book_ballots_user_id_users')),
    sa.PrimaryKeyConstraint('proposal_id', 'user_id', name=op.f('pk_book_ballots'))
    )
    # 통과해서 도서관에 들어간 책 (가지 하나당 한 권)
    op.create_table('books',
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('sentence_id', sa.BigInteger(), nullable=False),
    sa.Column('proposal_id', sa.BigInteger(), nullable=False),
    sa.Column('published_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['proposal_id'], ['book_proposals.id'], name=op.f('fk_books_proposal_id_book_proposals')),
    sa.ForeignKeyConstraint(['sentence_id'], ['sentences.id'], name=op.f('fk_books_sentence_id_sentences')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_books'))
    )
    op.create_index('ix_books_published_at_id', 'books', ['published_at', 'id'], unique=False)
    op.create_index('uq_books_proposal_id', 'books', ['proposal_id'], unique=True)
    op.create_index('uq_books_sentence_id', 'books', ['sentence_id'], unique=True)
    # 책이 된 가지의 **모든 문장**에 찍는 잠금 시각 (한 번 찍으면 비우지 않음)
    # 칸으로 둔 까닭과 F-18 끼워넣기가 이 칸을 함께 봐야 하는 까닭은 models/sentence.py 참고
    op.add_column('sentences', sa.Column('locked_at', sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('sentences', 'locked_at')
    op.drop_index('uq_books_sentence_id', table_name='books')
    op.drop_index('uq_books_proposal_id', table_name='books')
    op.drop_index('ix_books_published_at_id', table_name='books')
    op.drop_table('books')
    op.drop_table('book_ballots')
    op.drop_index('uq_book_proposals_one_open_per_sentence', table_name='book_proposals', postgresql_where=sa.text("outcome = 'open'"))
    op.drop_table('book_proposals')
