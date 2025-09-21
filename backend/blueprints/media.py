import os, uuid
from flask import Blueprint, request, send_from_directory
from exts import db
from models import LensModel
from werkzeug.utils import secure_filename

media_bp = Blueprint("media", __name__, url_prefix="/slens/media")

# 以当前文件为基准，向上两级到项目根 SLens/
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

ALLOWED = {"png", "jpg", "jpeg", "gif", "webp"}

def _safe_int(v):
    try:
        if v is None or v == "":
            return None
        return int(v)
    except Exception:
        return None


@media_bp.route("/upload", methods=["POST"])
def upload():
    """
    上传图片到 uploads 层级目录。

    表单字段（multipart/form-data）：
    - file: 二进制文件（必填）
    - user_id: int（可选）
    - project_id: int（可选）
    - plan_id: int（可选）
    - lens_id: int（可选）
    - kind: str（可选，upload|gen，默认 upload）

    返回：{"code":200, "data": {"url": "/slens/media/u_1/p_2/sp_3/l_4/upload/xxx.png", "rel_path": "u_1/.../xxx.png"}}
    """
    f = request.files.get("file")
    if not f:
        return {"code": 400, "message": "no file"}, 400

    # 读取元数据
    form = request.form or {}
    user_id = _safe_int(form.get("user_id"))
    project_id = _safe_int(form.get("project_id"))
    plan_id = _safe_int(form.get("plan_id"))
    lens_id = _safe_int(form.get("lens_id"))
    kind = (form.get("kind") or "upload").strip().lower()
    if kind not in {"upload", "gen"}:
        kind = "upload"

    # 校验扩展名
    filename = secure_filename(f.filename or "image")
    ext = (filename.rsplit(".", 1)[-1].lower() if "." in filename else "png")
    if ext not in ALLOWED:
        return {"code": 400, "message": "bad file type"}, 400

    # 组装相对路径层级
    parts = []
    if user_id is not None:
        parts.append(f"u_{user_id}")
    if project_id is not None:
        parts.append(f"p_{project_id}")
    if plan_id is not None:
        parts.append(f"sp_{plan_id}")
    if lens_id is not None:
        parts.append(f"l_{lens_id}")
    parts.append(kind)

    # 确保目录存在
    target_dir = os.path.join(UPLOAD_DIR, *parts) if parts else UPLOAD_DIR
    os.makedirs(target_dir, exist_ok=True)

    # 用 uuid 防重名
    saved_name = f"{uuid.uuid4().hex}.{ext}"
    save_path = os.path.join(target_dir, saved_name)
    f.save(save_path)

    # 拼装相对路径/URL
    rel_path = "/".join(parts + [saved_name]) if parts else saved_name
    url = f"/slens/media/{rel_path}"
    # 可选：更新指定镜头字段（storyboard_image 或 reference_image）
    update_field = (form.get("update_field") or "").strip()
    updated = False
    if lens_id is not None and update_field in {"storyboard_image", "reference_image"}:
        try:
            lens = LensModel.query.get(lens_id)
            if lens is not None:
                setattr(lens, update_field, url)
                db.session.add(lens)
                db.session.commit()
                updated = True
        except Exception:
            db.session.rollback()

    return {"code": 200, "data": {"url": url, "rel_path": rel_path, "updated": updated}}


@media_bp.route("/list", methods=["GET"])
def list_media():
    """
    列出某层级目录下的文件，按层级筛选。
    Query: user_id, project_id, plan_id, lens_id, kind
    返回 { code:200, data: [ { url, rel_path, name, size } ] }
    """
    form = request.args or {}
    user_id = _safe_int(form.get("user_id"))
    project_id = _safe_int(form.get("project_id"))
    plan_id = _safe_int(form.get("plan_id"))
    lens_id = _safe_int(form.get("lens_id"))
    kind = (form.get("kind") or "").strip().lower() or None

    parts = []
    if user_id is not None:
        parts.append(f"u_{user_id}")
    if project_id is not None:
        parts.append(f"p_{project_id}")
    if plan_id is not None:
        parts.append(f"sp_{plan_id}")
    if lens_id is not None:
        parts.append(f"l_{lens_id}")
    if kind:
        parts.append(kind)

    target_dir = os.path.join(UPLOAD_DIR, *parts) if parts else UPLOAD_DIR
    if not os.path.isdir(target_dir):
        return {"code": 200, "data": []}

    items = []
    for name in os.listdir(target_dir):
        path = os.path.join(target_dir, name)
        if not os.path.isfile(path):
            continue
        ext = name.rsplit('.', 1)[-1].lower() if '.' in name else ''
        if ext and ext not in ALLOWED:
            continue
        rel_path = "/".join(parts + [name]) if parts else name
        items.append({
            "name": name,
            "rel_path": rel_path,
            "url": f"/slens/media/{rel_path}",
            "size": os.path.getsize(path)
        })

    return {"code": 200, "data": items}

@media_bp.route("/<path:filename>", methods=["GET"])
def get_media(filename):
    # 访问已上传图片：/slens/media/xxxx.png
    return send_from_directory(UPLOAD_DIR, filename)


@media_bp.route("/delete", methods=["POST"])
def delete_media():
    """删除指定相对路径的文件。Body(JSON或Form): rel_path"""
    rel_path = request.values.get('rel_path') or (request.get_json(silent=True) or {}).get('rel_path')
    if not rel_path:
        return {"code": 400, "message": "rel_path required"}, 400
    # 防目录穿越
    rel_path = rel_path.lstrip('/').replace('..', '')
    abs_path = os.path.join(UPLOAD_DIR, rel_path)
    if not abs_path.startswith(UPLOAD_DIR):
        return {"code": 400, "message": "invalid path"}, 400
    if not os.path.isfile(abs_path):
        return {"code": 404, "message": "file not found"}, 404
    try:
        os.remove(abs_path)
        return {"code": 200, "message": "deleted"}
    except Exception as e:
        return {"code": 500, "message": str(e)}, 500
