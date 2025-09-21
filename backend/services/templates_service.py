from sqlalchemy.exc import IntegrityError
from exts import db
from models import TemplatesModel, UserTemplateModel, ShootingPlanModel, LensModel

# 可编辑的模板字段
EDITABLE_FIELDS = {
    "name", "description", "column_config", "default_values"
}

def list_templates_for_user(user_id: int, scope: str = "all"):
    """
    获取用户的模板列表
    :param user_id: 用户ID
    :param scope: 范围 ("all", "system", "mine")
    :return: 模板列表
    """
    q_sys = TemplatesModel.query.filter_by(is_system=True, is_deleted=False)
    q_my = TemplatesModel.query.filter_by(is_system=False, created_by=user_id, is_deleted=False)
    
    if scope == "system":
        return q_sys.order_by(TemplatesModel.order_index.asc()).all()
    if scope == "mine":
        return q_my.order_by(TemplatesModel.created_at.desc()).all()
    
    # 合并系统模板和用户模板，系统模板在前
    return q_sys.union(q_my).order_by(
        TemplatesModel.is_system.desc(), 
        TemplatesModel.created_at.desc()
    ).all()

def clone_template_for_user(user_id: int, template_id: int) -> TemplatesModel:
    """
    为用户克隆一个模板
    :param user_id: 用户ID
    :param template_id: 源模板ID
    :return: 新的用户模板
    """
    src = TemplatesModel.query.get(template_id)
    if not src or src.is_deleted:
        raise ValueError("Template not found")
    
    # 创建新的用户模板
    new_tpl = TemplatesModel(
        is_system=False, 
        created_by=user_id,
        name=f"{src.name} (Copy)",  # 添加标识
        description=src.description,
        column_config=src.column_config,
        default_values=src.default_values
    )
    
    db.session.add(new_tpl)
    db.session.flush()  # 获取新模板的ID
    
    # 创建用户模板关联
    link = UserTemplateModel(user_id=user_id, template_id=new_tpl.id)
    db.session.add(link)
    
    try:
        db.session.commit()
        return new_tpl
    except IntegrityError:
        db.session.rollback()
        raise ValueError("Failed to clone template")

def update_user_template(user_id: int, template_id: int, payload: dict) -> TemplatesModel:
    """
    更新用户模板
    :param user_id: 用户ID
    :param template_id: 模板ID
    :param payload: 更新数据
    :return: 更新后的模板
    """
    tpl = TemplatesModel.query.get(template_id)
    if not tpl or tpl.is_deleted:
        raise ValueError("Template not found")
    
    # 如果是系统模板，先克隆再修改
    if tpl.is_system:
        tpl = clone_template_for_user(user_id, template_id)
    
    # 检查权限
    if tpl.created_by != user_id:
        raise PermissionError("Not owner")
    
    # 更新字段
    for k, v in payload.items():
        if k in EDITABLE_FIELDS:
            if k in ['column_config', 'default_values'] and isinstance(v, (list, dict)):
                # 将JSON数据转换为字符串存储
                import json
                setattr(tpl, k, json.dumps(v))
            else:
                setattr(tpl, k, v)
    
    try:
        db.session.commit()
        return tpl
    except IntegrityError:
        db.session.rollback()
        raise ValueError("Failed to update template")

def set_default_template(user_id: int, template_id: int):
    """
    设置用户的默认模板
    :param user_id: 用户ID
    :param template_id: 模板ID
    :return: 用户模板关联对象
    """
    tpl = TemplatesModel.query.get(template_id)
    if not tpl or tpl.is_deleted:
        raise ValueError("Template not found")
    
    # 查找或创建用户模板关联
    link = UserTemplateModel.query.filter_by(user_id=user_id, template_id=tpl.id).first()
    if not link:
        # 若没关联（比如系统模板），先创建关联
        link = UserTemplateModel(user_id=user_id, template_id=tpl.id)
        db.session.add(link)
        db.session.flush()
    
    # 事务式确保单一默认
    UserTemplateModel.query.filter_by(user_id=user_id, is_default=True).update({"is_default": False})
    link.is_default = True
    
    try:
        db.session.commit()
        return link
    except IntegrityError:
        db.session.rollback()
        raise ValueError("Failed to set default template")

def apply_template_to_lens(user_id: int, plan_id: int, template_id: int, order_index: int, lens_no: str = None) -> LensModel:
    """
    将模板应用到镜头
    :param user_id: 用户ID
    :param plan_id: 拍摄计划ID
    :param template_id: 模板ID
    :param order_index: 镜头顺序
    :param lens_no: 镜头号（可选）
    :return: 创建的镜头对象
    """
    # 验证拍摄计划
    plan = ShootingPlanModel.query.get(plan_id)
    if not plan or plan.is_deleted:
        raise ValueError("Plan not found")
    
    # 验证模板
    tpl = TemplatesModel.query.get(template_id)
    if not tpl or tpl.is_deleted:
        raise ValueError("Template not found")
    
    # 检查order_index是否已存在
    existing_lens = LensModel.query.filter_by(
        shooting_plan_id=plan_id, 
        order_index=order_index
    ).first()
    if existing_lens:
        raise ValueError(f"Lens with order_index {order_index} already exists in this plan")
    
    # 创建镜头
    lens = LensModel(
        shooting_plan_id=plan_id,
        order_index=order_index,
        lens_no=lens_no or tpl.lens_no,
        name=tpl.name,
        description=tpl.description,
        storyboard_image=tpl.storyboard_image,
        reference_image=tpl.reference_image,
        shot_size=tpl.shot_size,
        duration_seconds=tpl.duration_seconds,
        content=tpl.content,
        remark=tpl.remark,
        scenario_expectations=tpl.scenario_expectations,
        sound=tpl.sound,
        camera_angle=tpl.camera_angle,
        movement_mirror=tpl.movement_mirror,
        camera_support=tpl.camera_support,
        focal_length=tpl.focal_length
    )
    
    db.session.add(lens)
    
    try:
        db.session.commit()
        return lens
    except IntegrityError:
        db.session.rollback()
        raise ValueError("Failed to create lens from template")

def get_user_default_template(user_id: int) -> TemplatesModel:
    """
    获取用户的默认模板
    :param user_id: 用户ID
    :return: 默认模板对象
    """
    link = UserTemplateModel.query.filter_by(user_id=user_id, is_default=True).first()
    if link:
        return TemplatesModel.query.get(link.template_id)
    return None

def delete_user_template(user_id: int, template_id: int):
    """
    删除用户模板（软删除）
    :param user_id: 用户ID
    :param template_id: 模板ID
    """
    tpl = TemplatesModel.query.get(template_id)
    if not tpl or tpl.is_deleted:
        raise ValueError("Template not found")
    
    if tpl.is_system:
        raise PermissionError("Cannot delete system template")
    
    if tpl.created_by != user_id:
        raise PermissionError("Not owner")
    
    tpl.is_deleted = True
    tpl.deleted_time = db.func.now()
    
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise ValueError("Failed to delete template")
