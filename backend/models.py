from exts import db
from datetime import datetime, timedelta
from sqlalchemy import UniqueConstraint
from sqlalchemy import event
from sqlalchemy.engine import Engine

@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    try:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()
    except Exception:
        pass


class UserModel(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    username = db.Column(db.String(45), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(50), unique=True, nullable=False, index=True)
    join_time = db.Column(db.DateTime, default=datetime.now)
    balance_count = db.Column(db.Integer, default=500)
    # 账号权限默认为普通账号: 0 , 超级账号: 1
    permissions = db.Column(db.Integer, default=0)

    projects = db.relationship('UserProjectModel', back_populates='user', cascade='all, delete-orphan', passive_deletes=True)
    templates = db.relationship('UserTemplateModel', back_populates='user', cascade='all, delete-orphan', passive_deletes=True)


class ProjectModel(db.Model):
    __tablename__ = 'projects'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    title = db.Column(db.String(100), nullable=False)
    type = db.Column(db.Enum('Storyboard', 'Script'), name="project_type", default='Storyboard')
    template = db.Column(db.String(100), default='default')
    date = db.Column(db.DateTime, default=datetime.now)
    fix_date = db.Column(db.DateTime, default=datetime.now)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    script_content = db.Column(db.Text, nullable=True)  # 存储脚本内容

    is_deleted = db.Column(db.Boolean, default=False)
    deleted_time = db.Column(db.DateTime)

    users = db.relationship("UserProjectModel", back_populates="project", cascade='all, delete-orphan', passive_deletes=True)
    shooting_plans = db.relationship("ShootingPlanModel", back_populates="project", cascade='all, delete-orphan', passive_deletes=True)
    creator = db.relationship('UserModel', foreign_keys=[created_by])


class UserProjectModel(db.Model):
    __tablename__ = 'user_projects'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False)

    user = db.relationship("UserModel", back_populates="projects")
    project = db.relationship("ProjectModel", back_populates="users")


class EmailCaptchaModel(db.Model):
    __tablename__ = 'captcha'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    email = db.Column(db.String(100), nullable=False)
    captcha = db.Column(db.String(100), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now)
    expires_at = db.Column(db.DateTime)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # 验证码5分钟后过期
        self.expires_at = datetime.now() + timedelta(minutes=5)

    @property
    def is_expired(self):
        return datetime.now() > self.expires_at


class ShootingPlanModel(db.Model):
    __tablename__ = 'shooting_plans'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    scenes_title = db.Column(db.String(100), nullable=False)
    time_period = db.Column(db.Enum("Night", "Sunrise", "Morning", "Noon", "Afternoon", "Evening", "Dusk", "Sunset", name="time_period_enum"))
    interior_or_exterior = db.Column(db.Enum('interior', 'exterior', name='interior_exterior_enum'))
    shooting_date = db.Column(db.DateTime)
    shooting_time = db.Column(db.DateTime)
    shooting_location = db.Column(db.String(100))

    created_at = db.Column(db.DateTime, default=datetime.now)
    is_deleted = db.Column(db.Boolean, default=False, index=True)
    deleted_time = db.Column(db.DateTime)

    # Each shooting plan belongs to a single project
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False, index=True)
    project = db.relationship("ProjectModel", back_populates="shooting_plans")
    lenses = db.relationship("LensModel", back_populates="shooting_plan", cascade='all, delete-orphan', passive_deletes=True, order_by=lambda: (LensModel.order_index, LensModel.lens_no))


class LensModel(db.Model):
    __tablename__ = 'lenses'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)

    # 排序：在同一拍摄计划内稳定排序；必须唯一
    order_index = db.Column(db.Integer, nullable=False, index=True)

    # 镜号（可重复，例如 1A、1B；不强制唯一）
    lens_no = db.Column(db.String(20), nullable=False, index=True)

    # 标题/别名
    name = db.Column(db.String(100))

    # 镜头内容描述（动作、走位、镜头运动等）
    description = db.Column(db.Text)

    # 画面与参考（文件路径或 URL）
    storyboard_image = db.Column(db.String(255))   # 画面
    reference_image = db.Column(db.String(255))    # 参考

    # Standard shot size codes (Extreme Close-Up, Close-Up, Medium Close-Up, Medium Shot, Medium Long Shot, Long Shot, Extreme Long Shot)
    shot_size = db.Column(db.Enum('ECU', 'CU', 'MCU', 'MCS', 'MS', 'MFS', 'MLS', 'LS', 'ELS', name='shot_size_enum'), index=True)

    # 时长（秒）
    duration_seconds = db.Column(db.Integer)

    # 文本内容与备注
    content = db.Column(db.Text)
    remark = db.Column(db.Text)

    # 场景预期与声音
    scenario_expectations = db.Column(db.Text)
    sound = db.Column(db.Text)

    # 摄像机角度与运镜
    camera_angle = db.Column(db.Enum("EYE", "HIGH", "LOW", "DUTCH", "OTS", "BIRD", name="camera_angle_enum"), index=True)
    movement_mirror = db.Column(db.Enum(
        'STATIC',  # 固定
        'PAN',  # 横摇
        'TILT',  # 俯仰
        'TRUCK',  # 横移
        'PEDESTAL',  # 升降
        'DOLLY',  # 轨道推拉
        'ZOOM',  # 变焦推拉
        'FOLLOW',  # 正跟随
        'PULL_BACK',  # 倒跟随
        'ARC',  # 环绕
        'TRACKING',  # 滑轨横移
        name="camera_movement_enum"
    ), index=True)

    # 摄像机装备和焦段
    camera_support = db.Column(db.Enum(
        'TRIPOD',  # 固定（三脚架/静态）
        'DOLLY',  # 轨道
        'HANDHELD',  # 手持
        'GIMBAL',  # 稳定器（云台/斯坦尼康）
        'DRONE',  # 航拍（无人机）
        'CRANE',  # 摇臂/摇杆
        name="camera_support_enum"
    ), index=True)
    focal_length = db.Column(db.Integer, index=True)  # 焦段（mm）

    created_at = db.Column(db.DateTime, default=datetime.now)
    is_deleted = db.Column(db.Boolean, default=False, index=True)
    deleted_time = db.Column(db.DateTime)

    # 自定义字段（JSON格式存储用户自定义的字段）
    custom_fields = db.Column(db.Text)  # JSON: {"custom_field1": "value1", "custom_field2": "value2"}

    # 归属关系
    shooting_plan_id = db.Column(db.Integer, db.ForeignKey('shooting_plans.id', ondelete='CASCADE'), nullable=False, index=True)
    shooting_plan = db.relationship('ShootingPlanModel', back_populates='lenses')

    # 约束：同一拍摄计划内 order_index 必须唯一，保证前端拖拽排序
    __table_args__ = (
        UniqueConstraint('shooting_plan_id', 'order_index', name='uq_plan_order_index'),
    )


class TemplatesModel(db.Model):
    __tablename__ = 'templates'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    is_system = db.Column(db.Boolean, default=True, index=True)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True, index=True)
    
    # 模板基本信息
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    
    # 表头配置（JSON格式存储列配置）
    column_config = db.Column(db.Text)  # JSON: [{"key": "storyboard", "label": "Storyboard", "width": 120, "visible": true}, ...]
    
    # 默认值配置（JSON格式存储每列的默认值）
    default_values = db.Column(db.Text)  # JSON: {"scenery": "MS", "camera_angle": "EYE", "movement_mirror": "STATIC", ...}
    
    created_at = db.Column(db.DateTime, default=datetime.now)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)
    is_deleted = db.Column(db.Boolean, default=False, index=True)
    deleted_time = db.Column(db.DateTime)

    users = db.relationship("UserTemplateModel", back_populates="template", cascade='all, delete-orphan', passive_deletes=True)
    creator = db.relationship('UserModel', foreign_keys=[created_by])


class UserTemplateModel(db.Model):
    __tablename__ = 'user_templates'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    template_id = db.Column(db.Integer, db.ForeignKey('templates.id', ondelete='CASCADE'), nullable=False)
    is_default = db.Column(db.Boolean, default=False, index=True)

    __table_args__ = (
        UniqueConstraint('user_id', 'template_id', name='uq_user_template_once'),
    )

    user = db.relationship("UserModel", back_populates="templates")
    template = db.relationship("TemplatesModel", back_populates="users")


class TransactionJournalModel(db.Model):
    __tablename__ = 'transaction_journal'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    action = db.Column(db.String(50), nullable=False)  # create, update, delete, export, import, login, logout, etc.
    entity_type = db.Column(db.String(50), nullable=False)  # project, plan, shot, template, script, user, file, etc.
    entity_id = db.Column(db.Integer, nullable=True)  # ID of the affected entity
    entity_name = db.Column(db.String(200), nullable=True)  # Name of the affected entity
    details = db.Column(db.Text, nullable=True)  # Additional details about the action
    timestamp = db.Column(db.DateTime, default=datetime.now, nullable=False)
    
    # Additional fields for specific operations
    file_size = db.Column(db.String(50), nullable=True)  # For file operations
    file_type = db.Column(db.String(50), nullable=True)  # For file operations
    ip_address = db.Column(db.String(45), nullable=True)  # For login/logout operations
    user_agent = db.Column(db.Text, nullable=True)  # For login/logout operations
    
    # Relationship
    user = db.relationship('UserModel', foreign_keys=[user_id])
