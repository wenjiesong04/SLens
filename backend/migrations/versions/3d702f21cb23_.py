"""empty message

Revision ID: 3d702f21cb23
Revises: d5fa9cfe7788
Create Date: 2025-09-08 10:31:35.075394

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '3d702f21cb23'
down_revision = 'd5fa9cfe7788'
branch_labels = None
depends_on = None


def upgrade():
    # lenses: FK -> shooting_plans.id ON DELETE CASCADE
    with op.batch_alter_table('lenses', recreate='always') as batch_op:
        # 如果原来存在唯一约束 (shooting_plan_id, order_index)，在重建时显式创建回来
        try:
            batch_op.create_unique_constraint('uq_plan_order_index', ['shooting_plan_id', 'order_index'])
        except Exception:
            # 若已存在则忽略（SQLite 重建时可能报已存在）
            pass
        batch_op.create_foreign_key(
            'fk_lenses_plan', 'shooting_plans',
            ['shooting_plan_id'], ['id'],
            ondelete='CASCADE'
        )

    # shooting_plans: FK -> projects.id ON DELETE CASCADE
    with op.batch_alter_table('shooting_plans', recreate='always') as batch_op:
        batch_op.create_foreign_key(
            'fk_plan_project', 'projects',
            ['project_id'], ['id'],
            ondelete='CASCADE'
        )

    # user_projects: 两个外键都要 CASCADE
    with op.batch_alter_table('user_projects', recreate='always') as batch_op:
        batch_op.create_foreign_key(
            'fk_userproj_user', 'users',
            ['user_id'], ['id'],
            ondelete='CASCADE'
        )
        batch_op.create_foreign_key(
            'fk_userproj_project', 'projects',
            ['project_id'], ['id'],
            ondelete='CASCADE'
        )

    # projects.created_by: SET NULL
    with op.batch_alter_table('projects', recreate='always') as batch_op:
        batch_op.alter_column('created_by', existing_type=sa.Integer(), nullable=True)
        batch_op.create_foreign_key(
            'fk_projects_created_by', 'users',
            ['created_by'], ['id'],
            ondelete='SET NULL'
        )


def downgrade():
    with op.batch_alter_table('lenses', recreate='always') as batch_op:
        try:
            batch_op.create_unique_constraint('uq_plan_order_index', ['shooting_plan_id', 'order_index'])
        except Exception:
            pass
        batch_op.create_foreign_key('fk_lenses_plan', 'shooting_plans', ['shooting_plan_id'], ['id'])

    with op.batch_alter_table('shooting_plans', recreate='always') as batch_op:
        batch_op.create_foreign_key('fk_plan_project', 'projects', ['project_id'], ['id'])

    with op.batch_alter_table('user_projects', recreate='always') as batch_op:
        batch_op.create_foreign_key('fk_userproj_user', 'users', ['user_id'], ['id'])
        batch_op.create_foreign_key('fk_userproj_project', 'projects', ['project_id'], ['id'])

    with op.batch_alter_table('projects', recreate='always') as batch_op:
        batch_op.alter_column('created_by', existing_type=sa.Integer(), nullable=True)
        batch_op.create_foreign_key('fk_projects_created_by', 'users', ['created_by'], ['id'])
