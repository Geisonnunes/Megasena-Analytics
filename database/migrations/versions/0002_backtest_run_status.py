"""acompanhamento das simulações (nome, estado, progresso); só acrescenta colunas em backtest_runs

Revision ID: 0002
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('backtest_runs', sa.Column('name', sa.String(length=120), server_default='Simulação', nullable=False))
    op.add_column('backtest_runs', sa.Column('status', sa.String(length=16), server_default='done', nullable=False))
    op.add_column('backtest_runs', sa.Column('progress', sa.Float(), server_default='1', nullable=False))
    # SQLite não aceita CURRENT_TIMESTAMP como padrão em ADD COLUMN: o modo batch recria a tabela (vazia até aqui).
    with op.batch_alter_table('backtest_runs') as batch:
        batch.add_column(sa.Column('heartbeat_at', sa.DateTime(timezone=True),
                                   server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False))
    op.add_column('backtest_runs', sa.Column('message', sa.Text(), nullable=True))


def downgrade() -> None:
    for name in ('message', 'heartbeat_at', 'progress', 'status', 'name'):
        op.drop_column('backtest_runs', name)
