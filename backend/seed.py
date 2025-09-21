from exts import db
from models import TemplatesModel
import json

SYSTEM_TEMPLATES = [
    dict(
        name='Default Template',
        description='Default storyboard template with standard columns and default values.',
        column_config=json.dumps([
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
        ]),
        default_values=json.dumps({
            "scenery": "MS",
            "camera_angle": "EYE",
            "movement_mirror": "STATIC",
            "camera_support": "TRIPOD",
            "focal_length": 50,
            "duration_seconds": 0
        })
    )
]

def seed_system_templates():
    """初始化系统默认模板（一次性/幂等）"""
    # 检查是否已经存在系统模板
    exists = db.session.query(TemplatesModel.id).filter_by(is_system=True).first()
    if exists:
        print("System templates already exist, skipping seed.")
        return
    
    print("Seeding system templates...")
    for item in SYSTEM_TEMPLATES:
        tpl = TemplatesModel(
            is_system=True, 
            created_by=None, 
            **item
        )
        db.session.add(tpl)
    
    try:
        db.session.commit()
        print(f"Successfully seeded {len(SYSTEM_TEMPLATES)} system templates.")
    except Exception as e:
        db.session.rollback()
        print(f"Error seeding system templates: {e}")
        raise
