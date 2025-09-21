from flask import request, jsonify
from flask_restful import Resource
from exts import db
from services.templates_service import (
    list_templates_for_user, clone_template_for_user, update_user_template,
    set_default_template, apply_template_to_lens, get_user_default_template,
    delete_user_template
)

def get_current_user_id():
    """获取当前用户ID - 这里需要根据你的认证系统调整"""
    # TODO: 替换为你的实际认证逻辑（session/JWT等）
    return int(request.headers.get("X-User-Id", "1"))

class TemplateListAPI(Resource):
    """模板列表API"""
    
    def get(self):
        """
        GET /slens/api/templates?scope=all|system|mine
        获取模板列表
        """
        try:
            user_id = get_current_user_id()
            scope = request.args.get("scope", "all")
            items = list_templates_for_user(user_id, scope)
            
            def serialize_template(t):
                import json
                return {
                    "id": t.id, 
                    "is_system": t.is_system, 
                    "created_by": t.created_by,
                    "name": t.name,
                    "description": t.description,
                    "column_config": json.loads(t.column_config) if t.column_config else [],
                    "default_values": json.loads(t.default_values) if t.default_values else {},
                    "is_deleted": t.is_deleted,
                    "created_at": t.created_at.strftime("%Y-%m-%d %H:%M:%S") if t.created_at else None,
                    "updated_at": t.updated_at.strftime("%Y-%m-%d %H:%M:%S") if t.updated_at else None
                }
            
            return {
                "code": 200, 
                "data": [serialize_template(x) for x in items], 
                "message": "ok"
            }
        except Exception as e:
            return {"code": 500, "data": None, "message": str(e)}, 500

    def post(self):
        """
        POST /slens/api/templates
        创建新模板
        """
        try:
            user_id = get_current_user_id()
            data = request.get_json() or {}
            
            # 创建新模板
            from models import TemplatesModel, UserTemplateModel
            from exts import db
            import json
            
            # 默认列配置
            default_column_config = [
                {"key": "storyboard", "label": "Storyboard", "width": 120, "visible": True},
                {"key": "reference", "label": "Reference", "width": 120, "visible": True},
                {"key": "scenery", "label": "Scenery", "width": 140, "visible": True},
                {"key": "duration", "label": "Duration(s)", "width": 100, "visible": True},
                {"key": "content", "label": "Content", "width": 150, "visible": True},
                {"key": "remark", "label": "Remark", "width": 150, "visible": True},
                {"key": "scenario", "label": "Scenario", "width": 150, "visible": True},
                {"key": "sound", "label": "Sound", "width": 120, "visible": True},
                {"key": "cameraAngle", "label": "Camera Angle", "width": 120, "visible": True},
                {"key": "movement", "label": "Movement", "width": 120, "visible": True},
                {"key": "support", "label": "Support", "width": 120, "visible": True},
                {"key": "focalLength", "label": "Focal Length(mm)", "width": 140, "visible": True}
            ]
            
            # 默认值配置
            default_values = {
                "scenery": "MS",
                "camera_angle": "EYE",
                "movement_mirror": "STATIC",
                "camera_support": "TRIPOD",
                "focal_length": 50,
                "duration_seconds": 0
            }
            
            template = TemplatesModel(
                is_system=False,
                created_by=user_id,
                name=data.get("name", "New Template"),
                description=data.get("description", ""),
                column_config=json.dumps(data.get("column_config", default_column_config)),
                default_values=json.dumps(data.get("default_values", default_values))
            )
            
            db.session.add(template)
            db.session.flush()  # 获取模板ID
            
            # 创建用户模板关联
            user_template = UserTemplateModel(
                user_id=user_id,
                template_id=template.id,
                is_default=False
            )
            db.session.add(user_template)
            
            db.session.commit()
            
            return {
                "code": 201,
                "data": {
                    "id": template.id,
                    "is_system": template.is_system,
                    "created_by": template.created_by,
                    "name": template.name,
                    "description": template.description,
                    "column_config": json.loads(template.column_config) if template.column_config else [],
                    "default_values": json.loads(template.default_values) if template.default_values else {},
                    "is_deleted": template.is_deleted,
                    "created_at": template.created_at.strftime("%Y-%m-%d %H:%M:%S") if template.created_at else None,
                    "updated_at": template.updated_at.strftime("%Y-%m-%d %H:%M:%S") if template.updated_at else None
                },
                "message": "Template created successfully"
            }, 201
            
        except Exception as e:
            db.session.rollback()
            return {"code": 500, "data": None, "message": f"Failed to create template: {str(e)}"}, 500

class TemplateCloneAPI(Resource):
    """模板克隆API"""
    
    def post(self, template_id):
        """
        POST /slens/api/templates/<int:template_id>/clone
        克隆模板
        """
        try:
            user_id = get_current_user_id()
            tpl = clone_template_for_user(user_id, template_id)
            return {
                "code": 200, 
                "data": {"template_id": tpl.id}, 
                "message": "Template cloned successfully"
            }
        except ValueError as e:
            return {"code": 400, "data": None, "message": str(e)}, 400
        except Exception as e:
            return {"code": 500, "data": None, "message": str(e)}, 500

class TemplateUpdateAPI(Resource):
    """模板更新API"""
    
    def patch(self, template_id):
        """
        PATCH /slens/api/templates/<int:template_id>
        更新模板（系统模板会自动克隆）
        """
        try:
            user_id = get_current_user_id()
            payload = request.get_json() or {}
            tpl = update_user_template(user_id, template_id, payload)
            return {
                "code": 200, 
                "data": {"template_id": tpl.id}, 
                "message": "Template updated successfully"
            }
        except ValueError as e:
            return {"code": 400, "data": None, "message": str(e)}, 400
        except PermissionError as e:
            return {"code": 403, "data": None, "message": str(e)}, 403
        except Exception as e:
            return {"code": 500, "data": None, "message": str(e)}, 500

class TemplateSetDefaultAPI(Resource):
    """设置默认模板API"""
    
    def post(self, template_id):
        """
        POST /slens/api/templates/<int:template_id>/set_default
        设置默认模板
        """
        try:
            user_id = get_current_user_id()
            link = set_default_template(user_id, template_id)
            return {
                "code": 200, 
                "data": {
                    "user_template_id": link.id, 
                    "template_id": template_id,
                    "is_default": True
                }, 
                "message": "Default template set successfully"
            }
        except ValueError as e:
            return {"code": 400, "data": None, "message": str(e)}, 400
        except Exception as e:
            return {"code": 500, "data": None, "message": str(e)}, 500

class TemplateDeleteAPI(Resource):
    """删除模板API"""
    
    def delete(self, template_id):
        """
        DELETE /slens/api/templates/<int:template_id>
        删除用户模板（软删除）
        """
        try:
            user_id = get_current_user_id()
            delete_user_template(user_id, template_id)
            return {
                "code": 200, 
                "data": None, 
                "message": "Template deleted successfully"
            }
        except ValueError as e:
            return {"code": 400, "data": None, "message": str(e)}, 400
        except PermissionError as e:
            return {"code": 403, "data": None, "message": str(e)}, 403
        except Exception as e:
            return {"code": 500, "data": None, "message": str(e)}, 500

class ApplyTemplateToLensAPI(Resource):
    """应用模板到镜头API"""
    
    def post(self, plan_id):
        """
        POST /slens/api/shooting_plans/<int:plan_id>/lenses/apply_template
        将模板应用到镜头
        Body: { "template_id": 12, "order_index": 3, "lens_no": "2B" }
        """
        try:
            user_id = get_current_user_id()
            json_data = request.get_json() or {}
            
            template_id = int(json_data.get("template_id"))
            order_index = int(json_data.get("order_index"))
            lens_no = json_data.get("lens_no")
            
            lens = apply_template_to_lens(user_id, plan_id, template_id, order_index, lens_no)
            return {
                "code": 200, 
                "data": {
                    "lens_id": lens.id,
                    "order_index": lens.order_index,
                    "lens_no": lens.lens_no,
                    "name": lens.name
                }, 
                "message": "Lens created from template successfully"
            }
        except ValueError as e:
            return {"code": 400, "data": None, "message": str(e)}, 400
        except Exception as e:
            return {"code": 500, "data": None, "message": str(e)}, 500

class UserDefaultTemplateAPI(Resource):
    """用户默认模板API"""
    
    def get(self):
        """
        GET /slens/api/templates/default
        获取用户的默认模板
        """
        try:
            user_id = get_current_user_id()
            default_tpl = get_user_default_template(user_id)
            
            if not default_tpl:
                return {
                    "code": 404, 
                    "data": None, 
                    "message": "No default template set"
                }, 404
            
            return {
                "code": 200, 
                "data": {
                    "id": default_tpl.id,
                    "name": default_tpl.name,
                    "lens_no": default_tpl.lens_no,
                    "shot_size": default_tpl.shot_size,
                    "camera_angle": default_tpl.camera_angle,
                    "movement_mirror": default_tpl.movement_mirror,
                    "camera_support": default_tpl.camera_support,
                    "focal_length": default_tpl.focal_length,
                    "duration_seconds": default_tpl.duration_seconds,
                    "description": default_tpl.description
                }, 
                "message": "ok"
            }
        except Exception as e:
            return {"code": 500, "data": None, "message": str(e)}, 500
