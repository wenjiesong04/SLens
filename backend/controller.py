# backend/controller.py
from flask import request
from flask_restful import Resource
from exts import db
from sqlalchemy import or_
from models import UserModel, ProjectModel, UserProjectModel, ShootingPlanModel, LensModel, TemplatesModel
from datetime import datetime
import json
from blueprints.user import reset_daily_points


# ---- 序列化工具 ----
def user_to_dict(u: UserModel):
    return {
        "id": u.id,
        "username": u.username,
        "email": u.email,
        "join_time": u.join_time.strftime("%Y-%m-%d %H:%M:%S") if u.join_time else None,
        "balance_count": u.balance_count,
        "permissions": u.permissions
    }


def project_to_dict(f: ProjectModel):
    try:
        return {
            "id": f.id,
            "title": f.title,
            "type": f.type,  # SQLAlchemy会自动映射project_type到type属性
            "template": f.template,
            "date": f.date.strftime("%Y-%m-%d %H:%M:%S") if f.date else None,
            "fix_date": f.fix_date.strftime("%Y-%m-%d %H:%M:%S") if f.fix_date else None,
            "created_by": f.created_by,
            "script_content": f.script_content,
            "is_deleted": f.is_deleted,
            "deleted_time": f.deleted_time.strftime("%Y-%m-%d %H:%M:%S") if f.deleted_time else None
        }
    except Exception as e:
        print(f"Error in project_to_dict for project {f.id}: {e}")
        import traceback
        traceback.print_exc()
        # 返回一个基本的字典，避免完全失败
        return {
            "id": f.id,
            "title": getattr(f, 'title', 'Unknown'),
            "type": getattr(f, 'type', 'Unknown'),
            "template": getattr(f, 'template', 'default'),
            "date": None,
            "fix_date": None,
            "created_by": getattr(f, 'created_by', None),
            "script_content": getattr(f, 'script_content', None),
            "is_deleted": getattr(f, 'is_deleted', False),
            "deleted_time": None
        }

def lens_to_dict(l: LensModel):
    # 安全检查：如果lens对象为None，返回None
    if l is None:
        return None
        
    result = {
        "id": l.id,
        "order_index": l.order_index,
        "lens_no": l.lens_no,
        "name": l.name,
        "description": l.description,
        "storyboard_image": l.storyboard_image,
        "reference_image": l.reference_image,
        "scenery": l.shot_size,  # 映射到scenery字段
        "duration_seconds": l.duration_seconds,
        "content": l.content,
        "remark": l.remark,
        "scenario_expectations": l.scenario_expectations,
        "sound": l.sound,
        "camera_angle": l.camera_angle,
        "movement_mirror": l.movement_mirror,
        "camera_support": l.camera_support,
        "focal_length": l.focal_length,
        "shooting_plan_id": l.shooting_plan_id,
        "created_at": l.created_at.strftime("%Y-%m-%d %H:%M:%S") if l.created_at else None,
    }
    
    # 添加自定义字段
    if l.custom_fields:
        try:
            custom_fields = json.loads(l.custom_fields)
            result.update(custom_fields)
        except:
            pass
    
    return result

# -------- Users --------
class UserListResource(Resource):
    def get(self):
        users = UserModel.query.order_by(UserModel.id.desc()).all()
        return {"code": 200, "message": "success", "data": [user_to_dict(u) for u in users]}

    def post(self):
        data = request.get_json(force=True) or {}
        username = data.get("username")
        email = data.get("email")
        password = data.get("password")

        if not all([username, email, password]):
            return {"code": 400, "message": "username, email, password are required", "data": None}, 400

        if UserModel.query.filter((UserModel.username == username) | (UserModel.email == email)).first():
            return {"code": 409, "message": "username or email already exists", "data": None}, 409

        try:
            u = UserModel(
                username=username,
                email=email,
                password=password,
                balance_count=500,
                permissions=0
            )
            db.session.add(u)
            db.session.commit()
            return {"code": 201, "message": "created", "data": {"id": u.id}}, 201
        except Exception as e:
            db.session.rollback()
            return {"code": 500, "message": "creation failed", "data": None}, 500


class UserResource(Resource):
    def get(self, id):
        u = UserModel.query.get(id)
        if not u:
            return {"code": 404, "message": "not found", "data": None}, 404

        # 检查点数重置
        reset_daily_points(u)

        return {"code": 200, "message": "success", "data": user_to_dict(u)}

    def put(self, id):
        u = UserModel.query.get(id)
        if not u:
            return {"code": 404, "message": "not found", "data": None}, 404

        data = request.get_json(force=True) or {}
        u.username = data.get("username", u.username)
        u.email = data.get("email", u.email)
        if data.get("password"):
            u.password = data["password"]

        try:
            db.session.commit()
            return {"code": 200, "message": "updated", "data": None}
        except Exception as e:
            db.session.rollback()
            return {"code": 500, "message": "update failed", "data": None}, 500

    def delete(self, id):
        u = UserModel.query.get(id)
        if not u:
            return {"code": 404, "message": "not found", "data": None}, 404

        try:
            db.session.delete(u)
            db.session.commit()
            return {"code": 200, "message": "deleted", "data": None}
        except Exception as e:
            db.session.rollback()
            return {"code": 500, "message": "delete failed", "data": None}, 500


# -------- Projects (List / CRUD) --------
class ProjectListResource(Resource):
    def get(self):
        user_id = request.args.get('user_id', type=int)
        base_q = ProjectModel.query.filter(ProjectModel.is_deleted == False)

        if user_id:
            base_q = (
                base_q.outerjoin(
                    UserProjectModel,
                    UserProjectModel.project_id == ProjectModel.id
                )
                .filter(
                    or_(
                        ProjectModel.created_by == user_id,
                        UserProjectModel.user_id == user_id
                    )
                )
            )

        q = base_q.order_by(
            ProjectModel.fix_date.desc(),
            ProjectModel.date.desc(),
            ProjectModel.id.desc()
        )
        return {"code": 200, "message": "success", "data": [project_to_dict(p) for p in q.all()]}

    def post(self):
        data = request.get_json(force=True) or {}
        title = data.get("title")
        project_type = data.get("type") or "Storyboard"
        # 兼容前端传来的大小写或别名
        mapping = {
            'storyboard': 'Storyboard',
            'poster': 'Poster',
            'illustration': 'Illustration',
            'script': 'Script',
        }
        key = str(project_type).strip().lower()
        project_type = mapping.get(key, project_type)

        template = data.get("template", "default")
        user_id = data.get("user_id")
        script_content = data.get("content")  # 添加script_content字段处理

        if not title or not user_id:
            return {"code": 400, "message": "title and user_id are required", "data": None}, 400

        try:
            project = ProjectModel(
                title=title,
                type=project_type,
                template=template,
                created_by=user_id,
                date=datetime.now(),
                fix_date=datetime.now(),
                script_content=script_content  # 保存script_content
            )
            db.session.add(project)
            db.session.flush()

            link = UserProjectModel(user_id=user_id, project_id=project.id)
            db.session.add(link)

            db.session.commit()
            return {
                "code": 201,
                "message": "project created",
                "data": {
                    **project_to_dict(project),
                    "link_created": True
                }
            }, 201
        except Exception:
            db.session.rollback()
            return {"code": 500, "message": "Project creation failed", "data": None}, 500


class ProjectResource(Resource):
    def get(self, id):
        p = ProjectModel.query.get(id)
        if not p or p.is_deleted:
            return {"code": 404, "message": "not found", "data": None}, 404
        return {"code": 200, "message": "success", "data": project_to_dict(p)}

    def put(self, id):
        p = ProjectModel.query.get(id)
        if not p or p.is_deleted:
            return {"code": 404, "message": "not found", "data": None}, 404

        data = request.get_json(force=True) or {}
        p.title = data.get("title", p.title)
        p.type = data.get("type", p.type)
        p.template = data.get("template", p.template)
        p.script_content = data.get("script_content", p.script_content)
        # 更新 fix_date 作为"最后修改时间"
        p.fix_date = datetime.now()

        try:
            db.session.commit()
            return {"code": 200, "message": "updated", "data": None}
        except Exception:
            db.session.rollback()
            return {"code": 500, "message": "update failed", "data": None}, 500

    def delete(self, id):
        p = ProjectModel.query.get(id)
        if not p or p.is_deleted:
            return {"code": 404, "message": "not found", "data": None}, 404

        try:
            p.is_deleted = True
            p.deleted_time = datetime.now()
            db.session.commit()
            return {"code": 200, "message": "soft-deleted", "data": None}
        except Exception:
            db.session.rollback()
            return {"code": 500, "message": "delete failed", "data": None}, 500

    def patch(self, id):
        """恢复已删除的项目"""
        p = ProjectModel.query.get(id)
        if not p or not p.is_deleted:
            return {"code": 404, "message": "deleted project not found", "data": None}, 404

        try:
            p.is_deleted = False
            p.deleted_time = None
            db.session.commit()
            return {"code": 200, "message": "restored", "data": None}
        except Exception:
            db.session.rollback()
            return {"code": 500, "message": "restore failed", "data": None}, 500


class ProjectPermanentDeleteResource(Resource):
    """永久删除项目API"""
    def delete(self, id):
        p = ProjectModel.query.get(id)
        if not p or not p.is_deleted:
            return {"code": 404, "message": "deleted project not found", "data": None}, 404

        try:
            db.session.delete(p)
            db.session.commit()
            return {"code": 200, "message": "permanently deleted", "data": None}
        except Exception:
            db.session.rollback()
            return {"code": 500, "message": "permanent delete failed", "data": None}, 500

# -------- Templates Trash Box --------
class UserDeletedTemplatesResource(Resource):
    """获取用户已删除的模板"""
    
    def get(self, user_id):
        try:
            templates = (
                TemplatesModel.query
                .filter(
                    TemplatesModel.is_deleted == True,
                    TemplatesModel.created_by == user_id
                )
                .order_by(
                    TemplatesModel.deleted_time.desc(),
                    TemplatesModel.id.desc()
                )
            ).all()
            
            return {
                "code": 200, 
                "message": "success", 
                "data": [template_to_dict(t) for t in templates]
            }
        except Exception as e:
            print(f"Error in UserDeletedTemplatesResource: {e}")
            import traceback
            traceback.print_exc()
            return {"code": 500, "message": str(e), "data": None}, 500

class TemplateRestoreResource(Resource):
    """恢复已删除的模板"""
    
    def patch(self, id):
        """恢复已删除的模板"""
        t = TemplatesModel.query.get(id)
        if not t or not t.is_deleted:
            return {"code": 404, "message": "deleted template not found", "data": None}, 404
        
        try:
            t.is_deleted = False
            t.deleted_time = None
            db.session.commit()
            return {"code": 200, "message": "restored", "data": None}
        except Exception:
            db.session.rollback()
            return {"code": 500, "message": "restore failed", "data": None}, 500

class TemplatePermanentDeleteResource(Resource):
    """永久删除模板API"""
    
    def delete(self, id):
        """永久删除模板"""
        t = TemplatesModel.query.get(id)
        if not t or not t.is_deleted:
            return {"code": 404, "message": "deleted template not found", "data": None}, 404
        
        try:
            db.session.delete(t)
            db.session.commit()
            return {"code": 200, "message": "permanently deleted", "data": None}
        except Exception:
            db.session.rollback()
            return {"code": 500, "message": "permanent delete failed", "data": None}, 500

# -------- Shooting Plans Trash Box --------
class UserDeletedPlansResource(Resource):
    """获取用户已删除的拍摄计划"""
    
    def get(self, user_id):
        try:
            plans = (
                ShootingPlanModel.query
                .join(ProjectModel, ShootingPlanModel.project_id == ProjectModel.id)
                .outerjoin(UserProjectModel, UserProjectModel.project_id == ProjectModel.id)
                .filter(
                    ShootingPlanModel.is_deleted == True,
                    or_(
                        ProjectModel.created_by == user_id,
                        UserProjectModel.user_id == user_id
                    )
                )
                .order_by(
                    ShootingPlanModel.deleted_time.desc(),
                    ShootingPlanModel.id.desc()
                )
            ).all()
            
            return {
                "code": 200, 
                "message": "success", 
                "data": [plan_to_dict(p) for p in plans]
            }
        except Exception as e:
            print(f"Error in UserDeletedPlansResource: {e}")
            import traceback
            traceback.print_exc()
            return {"code": 500, "message": str(e), "data": None}, 500

class PlanRestoreResource(Resource):
    """恢复已删除的拍摄计划"""
    
    def patch(self, id):
        """恢复已删除的拍摄计划"""
        p = ShootingPlanModel.query.get(id)
        if not p or not p.is_deleted:
            return {"code": 404, "message": "deleted plan not found", "data": None}, 404
        
        try:
            p.is_deleted = False
            p.deleted_time = None
            db.session.commit()
            return {"code": 200, "message": "restored", "data": None}
        except Exception:
            db.session.rollback()
            return {"code": 500, "message": "restore failed", "data": None}, 500

class PlanPermanentDeleteResource(Resource):
    """永久删除拍摄计划API"""
    
    def delete(self, id):
        """永久删除拍摄计划"""
        p = ShootingPlanModel.query.get(id)
        if not p or not p.is_deleted:
            return {"code": 404, "message": "deleted plan not found", "data": None}, 404
        
        try:
            db.session.delete(p)
            db.session.commit()
            return {"code": 200, "message": "permanently deleted", "data": None}
        except Exception:
            db.session.rollback()
            return {"code": 500, "message": "permanent delete failed", "data": None}, 500

class ShootingPlanDeleteResource(Resource):
    """删除拍摄计划API（软删除）"""
    
    def delete(self, id):
        """软删除拍摄计划"""
        p = ShootingPlanModel.query.get(id)
        if not p or p.is_deleted:
            return {"code": 404, "message": "plan not found", "data": None}, 404
        
        try:
            p.is_deleted = True
            p.deleted_time = db.func.now()
            db.session.commit()
            return {"code": 200, "message": "plan deleted successfully", "data": None}
        except Exception:
            db.session.rollback()
            return {"code": 500, "message": "delete failed", "data": None}, 500


# -------- User <-> Project 关系 --------
class UserProjectLinkResource(Resource):
    def post(self):
        data = request.get_json(force=True) or {}
        user_id = data.get("user_id")
        project_id = data.get("project_id")

        if not all([user_id, project_id]):
            return {"code": 400, "message": "user_id and project_id are required", "data": None}, 400

        if not UserModel.query.get(user_id) or not ProjectModel.query.get(project_id):
            return {"code": 404, "message": "user or project not found", "data": None}, 404

        if UserProjectModel.query.filter_by(user_id=user_id, project_id=project_id).first():
            return {"code": 200, "message": "already linked", "data": None}

        try:
            link = UserProjectModel(user_id=user_id, project_id=project_id)
            db.session.add(link)
            db.session.commit()
            return {"code": 201, "message": "linked", "data": None}, 201
        except Exception as e:
            db.session.rollback()
            return {"code": 500, "message": "link failed", "data": None}, 500

    def delete(self):
        data = request.get_json(force=True) or {}
        user_id = data.get("user_id")
        project_id = data.get("project_id")

        if not all([user_id, project_id]):
            return {"code": 400, "message": "user_id and project_id are required", "data": None}, 400

        link = UserProjectModel.query.filter_by(user_id=user_id, project_id=project_id).first()
        if not link:
            return {"code": 404, "message": "link not found", "data": None}, 404

        try:
            db.session.delete(link)
            db.session.commit()
            return {"code": 200, "message": "unlinked", "data": None}
        except Exception as e:
            db.session.rollback()
            return {"code": 500, "message": "unlink failed", "data": None}, 500


class UserProjectsResource(Resource):
    def get(self, user_id):
        try:
            q = (
                ProjectModel.query
                .outerjoin(
                    UserProjectModel,
                    UserProjectModel.project_id == ProjectModel.id
                )
                .filter(
                    ProjectModel.is_deleted == False,
                    or_(
                        ProjectModel.created_by == user_id,
                        UserProjectModel.user_id == user_id
                    )
                )
                .order_by(
                    ProjectModel.fix_date.desc(),
                    ProjectModel.date.desc(),
                    ProjectModel.id.desc()
                )
            )
            projects = q.all()
            return {"code": 200, "message": "success", "data": [project_to_dict(p) for p in projects]}
        except Exception as e:
            print(f"Error in UserProjectsResource: {e}")
            import traceback
            traceback.print_exc()
            return {"code": 500, "message": str(e), "data": None}, 5001


class UserDeletedProjectsResource(Resource):
    """获取用户已删除的项目"""
    def get(self, user_id):
        try:
            q = (
                ProjectModel.query
                .outerjoin(
                    UserProjectModel,
                    UserProjectModel.project_id == ProjectModel.id
                )
                .filter(
                    ProjectModel.is_deleted == True,
                    or_(
                        ProjectModel.created_by == user_id,
                        UserProjectModel.user_id == user_id
                    )
                )
                .order_by(
                    ProjectModel.deleted_time.desc(),
                    ProjectModel.id.desc()
                )
            )
            projects = q.all()
            return {"code": 200, "message": "success", "data": [project_to_dict(p) for p in projects]}
        except Exception as e:
            print(f"Error in UserDeletedProjectsResource: {e}")
            import traceback
            traceback.print_exc()
            return {"code": 500, "message": str(e), "data": None}, 500


# -------- Statistics --------
class StatisticsResource(Resource):
    """统计数据API"""
    
    def get(self):
        """
        GET /slens/api/statistics
        获取系统统计数据
        """
        try:
            user_id = request.args.get('user_id', type=int)
            
            # 基础查询条件 - 处理NULL值情况
            base_project_filter = or_(ProjectModel.is_deleted == False, ProjectModel.is_deleted.is_(None))
            base_plan_filter = or_(ShootingPlanModel.is_deleted == False, ShootingPlanModel.is_deleted.is_(None))
            base_lens_filter = or_(LensModel.is_deleted == False, LensModel.is_deleted.is_(None))
            base_template_filter = or_(TemplatesModel.is_deleted == False, TemplatesModel.is_deleted.is_(None))
            
            if user_id:
                # 如果指定了用户ID，只统计该用户相关的数据
                # 项目：用户创建的项目 + 用户参与的项目
                user_projects_query = (
                    ProjectModel.query
                    .outerjoin(UserProjectModel, UserProjectModel.project_id == ProjectModel.id)
                    .filter(
                        base_project_filter,
                        or_(
                            ProjectModel.created_by == user_id,
                            UserProjectModel.user_id == user_id
                        )
                    )
                )
                
                # 拍摄计划：属于用户项目的拍摄计划
                user_plans_query = (
                    ShootingPlanModel.query
                    .join(ProjectModel, ShootingPlanModel.project_id == ProjectModel.id)
                    .outerjoin(UserProjectModel, UserProjectModel.project_id == ProjectModel.id)
                    .filter(
                        base_plan_filter,
                        or_(
                            ProjectModel.created_by == user_id,
                            UserProjectModel.user_id == user_id
                        )
                    )
                )
                
                # 镜头：属于用户拍摄计划的镜头
                user_lenses_query = (
                    LensModel.query
                    .join(ShootingPlanModel, LensModel.shooting_plan_id == ShootingPlanModel.id)
                    .join(ProjectModel, ShootingPlanModel.project_id == ProjectModel.id)
                    .outerjoin(UserProjectModel, UserProjectModel.project_id == ProjectModel.id)
                    .filter(
                        base_lens_filter,
                        or_(
                            ProjectModel.created_by == user_id,
                            UserProjectModel.user_id == user_id
                        )
                    )
                )
                
                # 模板：系统模板 + 用户创建的模板
                user_templates_query = (
                    TemplatesModel.query
                    .filter(
                        base_template_filter,
                        or_(
                            TemplatesModel.is_system == True,
                            TemplatesModel.created_by == user_id
                        )
                    )
                )
                
                projects_count = user_projects_query.count()
                shooting_plans_count = user_plans_query.count()
                templates_count = user_templates_query.count()
                shots_count = user_lenses_query.count()
                
            else:
                # 系统全局统计
                projects_count = ProjectModel.query.filter(base_project_filter).count()
                shooting_plans_count = ShootingPlanModel.query.filter(base_plan_filter).count()
                templates_count = TemplatesModel.query.filter(base_template_filter).count()
                shots_count = LensModel.query.filter(base_lens_filter).count()
            
            return {
                "code": 200,
                "message": "success",
                "data": {
                    "projects": projects_count,
                    "shooting_plans": shooting_plans_count,
                    "templates": templates_count,
                    "shots": shots_count
                }
            }
            
        except Exception as e:
            return {"code": 500, "message": f"Failed to get statistics: {str(e)}", "data": None}, 500


def shooting_plan_to_dict(sp: ShootingPlanModel):
    """拍摄计划序列化"""
    return {
        "id": sp.id,
        "scenes_title": sp.scenes_title,
        "time_period": sp.time_period,
        "interior_or_exterior": sp.interior_or_exterior,
        "shooting_date": sp.shooting_date.strftime("%Y-%m-%d %H:%M:%S") if sp.shooting_date else None,
        "shooting_time": sp.shooting_time.strftime("%Y-%m-%d %H:%M:%S") if sp.shooting_time else None,
        "shooting_location": sp.shooting_location,
        "created_at": sp.created_at.strftime("%Y-%m-%d %H:%M:%S") if sp.created_at else None,
        "project_id": sp.project_id,
        "project_title": sp.project.title if sp.project else None,
        "lenses_count": len([l for l in sp.lenses if not l.is_deleted]) if sp.lenses else 0,
        "first_lens_image": next((l.storyboard_image for l in sp.lenses if not l.is_deleted and l.storyboard_image), None)
    }

def template_to_dict(t: TemplatesModel):
    """将模板模型转换为字典"""
    return {
        "id": t.id,
        "name": t.name,
        "description": t.description,
        "is_system": t.is_system,
        "created_by": t.created_by,
        "created_at": t.created_at.isoformat() if t.created_at else None,
        "updated_at": t.updated_at.isoformat() if t.updated_at else None,
        "is_deleted": t.is_deleted,
        "deleted_time": t.deleted_time.isoformat() if t.deleted_time else None,
    }

def plan_to_dict(p: ShootingPlanModel):
    """将拍摄计划模型转换为字典（别名）"""
    return shooting_plan_to_dict(p)


# -------- Shooting Plans --------
class ShootingPlanListResource(Resource):
    """拍摄计划列表API"""
    
    def get(self):
        """
        GET /slens/api/shooting_plans?user_id=1&limit=4
        获取拍摄计划列表，用于Gallery显示
        """
        try:
            user_id = request.args.get('user_id', type=int)
            limit = request.args.get('limit', type=int, default=4)
            
            # 基础查询条件
            base_filter = or_(ShootingPlanModel.is_deleted == False, ShootingPlanModel.is_deleted.is_(None))
            
            if user_id:
                # 获取用户相关的拍摄计划
                query = (
                    ShootingPlanModel.query
                    .join(ProjectModel, ShootingPlanModel.project_id == ProjectModel.id)
                    .outerjoin(UserProjectModel, UserProjectModel.project_id == ProjectModel.id)
                    .filter(
                        base_filter,
                        or_(
                            ProjectModel.created_by == user_id,
                            UserProjectModel.user_id == user_id
                        )
                    )
                    .order_by(ShootingPlanModel.created_at.desc())
                    .limit(limit)
                )
            else:
                # 获取所有拍摄计划
                query = (
                    ShootingPlanModel.query
                    .filter(base_filter)
                    .order_by(ShootingPlanModel.created_at.desc())
                    .limit(limit)
                )
            
            plans = query.all()
            
            return {
                "code": 200,
                "data": [shooting_plan_to_dict(plan) for plan in plans],
                "message": "ok"
            }
            
        except Exception as e:
            return {"code": 500, "data": None, "message": str(e)}, 500


# -------- Plans of Project --------
class ProjectPlansResource(Resource):
    """获取某项目下的拍摄计划列表"""

    def get(self, project_id: int):
        try:
            q = (
                ShootingPlanModel.query
                .filter(
                    ShootingPlanModel.project_id == project_id,
                    or_(ShootingPlanModel.is_deleted == False, ShootingPlanModel.is_deleted.is_(None))
                )
                .order_by(ShootingPlanModel.created_at.desc())
            )
            plans = q.all()
            return {"code": 200, "data": [shooting_plan_to_dict(p) for p in plans], "message": "ok"}
        except Exception as e:
            return {"code": 500, "data": None, "message": str(e)}, 500

    def post(self, project_id: int):
        """创建新的拍摄计划"""
        try:
            data = request.get_json(force=True) or {}
            
            # 验证项目是否存在
            project = ProjectModel.query.get(project_id)
            if not project or project.is_deleted:
                return {"code": 404, "message": "Project not found", "data": None}, 404
            
            # 获取必需字段
            scenes_title = data.get("scenes_title", "新拍摄计划")
            time_period = data.get("time_period", "Morning")
            interior_or_exterior = data.get("interior_or_exterior", "interior")
            shooting_location = data.get("shooting_location", "")
            
            # 处理日期时间
            shooting_date = None
            shooting_time = None
            if data.get("shooting_date"):
                try:
                    shooting_date = datetime.strptime(data["shooting_date"], "%Y-%m-%d")
                except ValueError:
                    shooting_date = datetime.now().date()
            
            if data.get("shooting_time"):
                try:
                    shooting_time = datetime.strptime(data["shooting_time"], "%H:%M")
                except ValueError:
                    shooting_time = datetime.now().time()
            
            # 创建拍摄计划
            plan = ShootingPlanModel(
                project_id=project_id,
                scenes_title=scenes_title,
                time_period=time_period,
                interior_or_exterior=interior_or_exterior,
                shooting_date=shooting_date,
                shooting_time=shooting_time,
                shooting_location=shooting_location,
                created_at=datetime.now()
            )
            
            db.session.add(plan)
            db.session.commit()
            
            return {
                "code": 201,
                "message": "Shooting plan created successfully",
                "data": shooting_plan_to_dict(plan)
            }, 201
            
        except Exception as e:
            db.session.rollback()
            return {"code": 500, "data": None, "message": f"Failed to create shooting plan: {str(e)}"}, 500


# -------- Single Plan Resource --------
class ProjectPlanResource(Resource):
    """单个拍摄计划的更新和删除"""

    def put(self, project_id: int, plan_id: int):
        """更新拍摄计划"""
        try:
            data = request.get_json(force=True) or {}
            
            # 验证项目是否存在
            project = ProjectModel.query.get(project_id)
            if not project or project.is_deleted:
                return {"code": 404, "message": "Project not found", "data": None}, 404
            
            # 验证拍摄计划是否存在
            plan = ShootingPlanModel.query.get(plan_id)
            if not plan or plan.is_deleted or plan.project_id != project_id:
                return {"code": 404, "message": "Shooting plan not found", "data": None}, 404
            
            # 更新字段
            if "scenes_title" in data:
                plan.scenes_title = data["scenes_title"]
            if "time_period" in data:
                plan.time_period = data["time_period"]
            if "interior_or_exterior" in data:
                plan.interior_or_exterior = data["interior_or_exterior"]
            if "shooting_location" in data:
                plan.shooting_location = data["shooting_location"]
            
            # 处理日期时间
            if "shooting_date" in data:
                if data["shooting_date"]:
                    try:
                        plan.shooting_date = datetime.strptime(data["shooting_date"], "%Y-%m-%d")
                    except ValueError:
                        plan.shooting_date = None
                else:
                    plan.shooting_date = None
            
            if "shooting_time" in data:
                if data["shooting_time"]:
                    try:
                        plan.shooting_time = datetime.strptime(data["shooting_time"], "%H:%M")
                    except ValueError:
                        plan.shooting_time = None
                else:
                    plan.shooting_time = None
            
            db.session.commit()
            
            return {
                "code": 200,
                "message": "Shooting plan updated successfully",
                "data": shooting_plan_to_dict(plan)
            }, 200
            
        except Exception as e:
            db.session.rollback()
            return {"code": 500, "data": None, "message": f"Failed to update shooting plan: {str(e)}"}, 500

    def delete(self, project_id: int, plan_id: int):
        """删除拍摄计划（软删除）"""
        try:
            # 验证项目是否存在
            project = ProjectModel.query.get(project_id)
            if not project or project.is_deleted:
                return {"code": 404, "message": "Project not found", "data": None}, 404
            
            # 验证拍摄计划是否存在
            plan = ShootingPlanModel.query.get(plan_id)
            if not plan or plan.is_deleted or plan.project_id != project_id:
                return {"code": 404, "message": "Shooting plan not found", "data": None}, 404
            
            # 软删除
            plan.is_deleted = True
            plan.deleted_time = datetime.now()
            db.session.commit()
            
            return {
                "code": 200,
                "message": "Shooting plan deleted successfully",
                "data": None
            }, 200
            
        except Exception as e:
            db.session.rollback()
            return {"code": 500, "data": None, "message": f"Failed to delete shooting plan: {str(e)}"}, 500


# -------- Lenses of a Plan --------
class PlanLensesResource(Resource):
    """获取某拍摄计划下的镜头列表（含图片路径）"""

    def get(self, plan_id: int):
        try:
            q = (
                LensModel.query
                .filter(
                    LensModel.shooting_plan_id == plan_id,
                    or_(LensModel.is_deleted == False, LensModel.is_deleted.is_(None))
                )
                .order_by(LensModel.order_index.asc(), LensModel.lens_no.asc())
            )
            lenses = q.all()
            # 过滤掉None值并转换为字典
            lens_dicts = [lens_to_dict(l) for l in lenses if l is not None]
            lens_dicts = [d for d in lens_dicts if d is not None]  # 再次过滤None值
            return {"code": 200, "data": lens_dicts, "message": "ok"}
        except Exception as e:
            return {"code": 500, "data": None, "message": str(e)}, 500


# -------- Lens CRUD --------
class LensResource(Resource):
    """镜头的创建、更新、删除"""

    def post(self):
        """创建新镜头"""
        data = request.get_json(force=True) or {}
        shooting_plan_id = data.get("shooting_plan_id")
        
        if not shooting_plan_id:
            return {"code": 400, "message": "shooting_plan_id is required", "data": None}, 400
        
        # 验证拍摄计划存在
        plan = ShootingPlanModel.query.get(shooting_plan_id)
        if not plan or plan.is_deleted:
            return {"code": 404, "message": "shooting plan not found", "data": None}, 404
        
        try:
            # 获取下一个可用的order_index（避免与软删除的镜头冲突）
            existing_orders = db.session.query(LensModel.order_index).filter(
                LensModel.shooting_plan_id == shooting_plan_id
            ).all()
            existing_orders = [order[0] for order in existing_orders]
            
            # 找到第一个可用的order_index
            next_order = 1
            while next_order in existing_orders:
                next_order += 1
            
            # 处理自定义字段
            custom_fields = {}
            standard_fields = {
                "shooting_plan_id", "order_index", "lens_no", "name", "description",
                "storyboard_image", "reference_image", "scenery", "duration_seconds",
                "content", "remark", "scenario_expectations", "sound", "camera_angle",
                "movement_mirror", "camera_support", "focal_length"
            }
            
            for key, value in data.items():
                if key not in standard_fields and value is not None:
                    custom_fields[key] = value
            
            lens = LensModel(
                shooting_plan_id=shooting_plan_id,
                order_index=next_order,
                lens_no=data.get("lens_no", str(next_order)),
                name=data.get("name", ""),
                description=data.get("description", ""),
                storyboard_image=data.get("storyboard_image", ""),
                reference_image=data.get("reference_image", ""),
                shot_size=data.get("scenery"),  # 映射scenery到shot_size
                duration_seconds=data.get("duration_seconds", 0),
                content=data.get("content", ""),
                remark=data.get("remark", ""),
                scenario_expectations=data.get("scenario_expectations", ""),
                sound=data.get("sound", ""),
                camera_angle=data.get("camera_angle"),
                movement_mirror=data.get("movement_mirror"),
                camera_support=data.get("camera_support"),
                focal_length=data.get("focal_length"),
                custom_fields=json.dumps(custom_fields) if custom_fields else None
            )
            
            db.session.add(lens)
            db.session.commit()
            return {"code": 201, "message": "created", "data": lens_to_dict(lens)}, 201
            
        except Exception as e:
            db.session.rollback()
            return {"code": 500, "message": f"creation failed: {str(e)}", "data": None}, 500

    def patch(self, lens_id: int):
        l = LensModel.query.get(lens_id)
        if not l or (l.is_deleted is True):
            return {"code": 404, "message": "lens not found", "data": None}, 404

        data = request.get_json(force=True) or {}
        
        # 处理自定义字段
        custom_fields = {}
        if l.custom_fields:
            try:
                custom_fields = json.loads(l.custom_fields)
            except:
                custom_fields = {}
        
        # 允许更新的字段
        allowed = {
            "name", "description", "storyboard_image", "reference_image", 
            "scenery", "duration_seconds", "content", "remark", 
            "scenario_expectations", "sound", "camera_angle", 
            "movement_mirror", "camera_support", "focal_length",
            "order_index", "lens_no"
        }
        
        standard_fields = {
            "shooting_plan_id", "order_index", "lens_no", "name", "description",
            "storyboard_image", "reference_image", "scenery", "duration_seconds",
            "content", "remark", "scenario_expectations", "sound", "camera_angle",
            "movement_mirror", "camera_support", "focal_length"
        }
        
        changed = False
        for k, v in data.items():
            if k in allowed:
                # 处理scenery字段映射到shot_size
                if k == "scenery":
                    setattr(l, "shot_size", v)
                else:
                    setattr(l, k, v)
                changed = True
            elif k not in standard_fields and v is not None:
                # 处理自定义字段
                custom_fields[k] = v
                changed = True
        
        # 更新自定义字段
        if custom_fields:
            l.custom_fields = json.dumps(custom_fields)
        else:
            l.custom_fields = None
        if not changed:
            return {"code": 400, "message": "no valid fields", "data": None}, 400
        try:
            db.session.commit()
            return {"code": 200, "message": "updated", "data": lens_to_dict(l)}
        except Exception as e:
            db.session.rollback()
            return {"code": 500, "message": "update failed", "data": None}, 500

    def delete(self, lens_id: int):
        """软删除镜头"""
        l = LensModel.query.get(lens_id)
        if not l or (l.is_deleted is True):
            return {"code": 404, "message": "lens not found", "data": None}, 404

        try:
            l.is_deleted = True
            l.deleted_time = datetime.now()
            db.session.commit()
            return {"code": 200, "message": "deleted", "data": None}
        except Exception as e:
            db.session.rollback()
            return {"code": 500, "message": "delete failed", "data": None}, 500


class BatchUpdateLensOrderAPI(Resource):
    """批量更新镜头排序和镜号"""
    
    def post(self):
        """批量更新镜头的order_index和lens_no"""
        data = request.get_json(force=True) or {}
        plan_id = data.get("plan_id")
        lens_updates = data.get("lens_updates", [])
        
        if not plan_id:
            return {"code": 400, "message": "plan_id is required", "data": None}, 400
        
        if not lens_updates:
            return {"code": 400, "message": "lens_updates is required", "data": None}, 400
        
        # 验证拍摄计划存在
        plan = ShootingPlanModel.query.get(plan_id)
        if not plan or plan.is_deleted:
            return {"code": 404, "message": "shooting plan not found", "data": None}, 404
        
        try:
            # 验证所有镜头都存在且属于该计划
            lens_ids = [update.get("lens_id") for update in lens_updates]
            lenses = LensModel.query.filter(
                LensModel.id.in_(lens_ids),
                LensModel.shooting_plan_id == plan_id,
                or_(LensModel.is_deleted == False, LensModel.is_deleted.is_(None))
            ).all()
            
            if len(lenses) != len(lens_ids):
                return {"code": 400, "message": "Some lenses not found or not belong to this plan", "data": None}, 400
            
            # 创建镜头ID到镜头对象的映射
            lens_map = {lens.id: lens for lens in lenses}
            
            # 更新每个镜头的order_index和lens_no
            for update in lens_updates:
                lens_id = update.get("lens_id")
                order_index = update.get("order_index")
                lens_no = update.get("lens_no")
                
                if lens_id in lens_map:
                    lens = lens_map[lens_id]
                    lens.order_index = order_index
                    lens.lens_no = lens_no
            
            db.session.commit()
            return {"code": 200, "message": "Batch update successful", "data": None}
            
        except Exception as e:
            db.session.rollback()
            return {"code": 500, "message": f"Batch update failed: {str(e)}", "data": None}, 500
