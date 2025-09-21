"""merge transaction journal

Revision ID: 233271d0382f
Revises: 7f58b491cede, add_transaction_journal
Create Date: 2025-09-19 01:24:52.029295

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '233271d0382f'
down_revision = ('7f58b491cede', 'add_transaction_journal')
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
