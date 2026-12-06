"""fill a deleted sentence's place by vote

Revision ID: 8f36c153d82d
Revises: f41874f2674d
Create Date: 2026-12-06 21:56:06.732843

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8f36c153d82d'
down_revision: Union[str, Sequence[str], None] = 'f41874f2674d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # 지워진 문장 자리를 다른 작가의 문장으로 채우기 (D-07·D-23 → 세부는 D-108)
    #
    # 표 만드는 순서가 중요하다: fill_rounds.winner_id가 fill_candidates를, 그 표의 round_id가
    # 다시 fill_rounds를 가리킨다. 서로를 가리키므로 **winner_id 관계만 맨 뒤로 미뤄** 건다
    # (CREATE TABLE에 같이 적으면 아직 없는 표를 참조해서 실패한다)
    op.create_table('fill_rounds',
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('sentence_id', sa.BigInteger(), nullable=False),
    sa.Column('closes_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('outcome', sa.String(length=10), server_default='open', nullable=False),
    sa.Column('decided_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('winner_id', sa.BigInteger(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("(outcome = 'open') = (decided_at IS NULL)", name=op.f('ck_fill_rounds_decision_pair')),
    sa.CheckConstraint("(winner_id IS NOT NULL) = (outcome = 'filled')", name=op.f('ck_fill_rounds_winner_pair')),
    sa.CheckConstraint("outcome IN ('open', 'filled', 'empty')", name=op.f('ck_fill_rounds_outcome_valid')),
    sa.ForeignKeyConstraint(['sentence_id'], ['sentences.id'], name=op.f('fk_fill_rounds_sentence_id_sentences')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_fill_rounds'))
    )
    # 한 자리에 **열린** 모집은 하나뿐. 끝난 모집은 몇 건이든 남아서 다시 모집할 수 있다
    op.create_index('uq_fill_rounds_one_open_per_sentence', 'fill_rounds', ['sentence_id'], unique=True, postgresql_where=sa.text("outcome = 'open'"))

    # 후보 한 개. 아직 문장이 아니다 — 뽑히면 그때 sentences에 문장으로 들어간다
    op.create_table('fill_candidates',
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('round_id', sa.BigInteger(), nullable=False),
    sa.Column('author_id', sa.BigInteger(), nullable=False),
    sa.Column('content', sa.String(length=100), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("content ~ '\\S'", name=op.f('ck_fill_candidates_content_not_blank')),
    sa.ForeignKeyConstraint(['author_id'], ['users.id'], name=op.f('fk_fill_candidates_author_id_users')),
    sa.ForeignKeyConstraint(['round_id'], ['fill_rounds.id'], name=op.f('fk_fill_candidates_round_id_fill_rounds')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_fill_candidates')),
    # 한 자리에 한 사람은 후보 하나 (도배를 막는 것이 이것뿐이다 — 하루 제한에는 안 셈, D-108)
    sa.UniqueConstraint('round_id', 'author_id', name=op.f('uq_fill_candidates_round_id_author_id'))
    )

    # 표 한 개. 열쇠가 (모집, 사람)이라 한 사람 한 표이고, candidate_id를 바꾸면 표를 옮기는 것이 된다
    op.create_table('fill_votes',
    sa.Column('round_id', sa.BigInteger(), nullable=False),
    sa.Column('user_id', sa.BigInteger(), nullable=False),
    sa.Column('candidate_id', sa.BigInteger(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['candidate_id'], ['fill_candidates.id'], name=op.f('fk_fill_votes_candidate_id_fill_candidates')),
    sa.ForeignKeyConstraint(['round_id'], ['fill_rounds.id'], name=op.f('fk_fill_votes_round_id_fill_rounds')),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_fill_votes_user_id_users')),
    sa.PrimaryKeyConstraint('round_id', 'user_id', name=op.f('pk_fill_votes'))
    )

    # 미뤄 둔 관계: 이제 fill_candidates가 있으므로 걸 수 있다
    op.create_foreign_key(op.f('fk_fill_rounds_winner_id_fill_candidates'), 'fill_rounds', 'fill_candidates', ['winner_id'], ['id'])

    # ── 관리자 봇 (D-108) ──
    # 끼워넣기 결과를 그 이야기 커뮤니티에 글로 남기는 계정. 글에는 작성자가 반드시 있어야 하므로
    # (forum_posts.author_id가 NOT NULL) 사람과 같은 줄로 둔다.
    # provider='system' — 구글 로그인은 provider='google'로 찾으므로 **이 계정으로는 로그인할 수 없다**.
    # 화면에서는 단계 뱃지 대신 "운영" 딱지를 붙여 구별한다 (봇은 0점이라 「가」 단계로 떠서).
    #
    # 두 번 돌아도 안전하게 NOT EXISTS로 감쌌다. 닉네임이 이미 누군가에게 있으면 여기서 **멈춘다** —
    # 조용히 봇 없이 지나가면 결과 글을 쓸 때가 되어서야 터지므로, 지금 터지는 쪽이 낫다
    op.execute(
        """
        INSERT INTO users (provider, provider_user_id, nickname)
        SELECT 'system', 'bot', '관리자 봇'
        WHERE NOT EXISTS (
            SELECT 1 FROM users WHERE provider = 'system' AND provider_user_id = 'bot'
        )
        """
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("DELETE FROM users WHERE provider = 'system' AND provider_user_id = 'bot'")
    op.drop_constraint(op.f('fk_fill_rounds_winner_id_fill_candidates'), 'fill_rounds', type_='foreignkey')
    op.drop_table('fill_votes')
    op.drop_table('fill_candidates')
    op.drop_index('uq_fill_rounds_one_open_per_sentence', table_name='fill_rounds', postgresql_where=sa.text("outcome = 'open'"))
    op.drop_table('fill_rounds')
