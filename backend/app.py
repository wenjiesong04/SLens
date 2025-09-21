from flask import Flask, jsonify
import config
from exts import db, cors, mail, login_manager  # cors 跨域访问
from blueprints.user import bp as user_bp
from blueprints.media import media_bp
from blueprints.transaction_journal import transaction_journal_bp
from blueprints.shots_generation import bp as shots_bp
from flask_migrate import Migrate
from flask_restful import Api  # 采用RESTful APIs
from controller import (
    UserListResource,
    UserResource,
    ProjectListResource,
    ProjectResource,
    UserProjectLinkResource,
    UserProjectsResource,
    UserDeletedProjectsResource,
    ProjectPermanentDeleteResource,
    UserDeletedTemplatesResource, TemplateRestoreResource, TemplatePermanentDeleteResource,
    UserDeletedPlansResource, PlanRestoreResource, PlanPermanentDeleteResource, ShootingPlanDeleteResource,
    StatisticsResource,
    ShootingPlanListResource,
    ProjectPlansResource,
    ProjectPlanResource,
    PlanLensesResource,
    LensResource,
    BatchUpdateLensOrderAPI,
)
from blueprints.templates_api import (
    TemplateListAPI, TemplateCloneAPI, TemplateUpdateAPI,
    TemplateSetDefaultAPI, TemplateDeleteAPI, ApplyTemplateToLensAPI,
    UserDefaultTemplateAPI
)
from seed import seed_system_templates
import os


# 绑定和初始化
app = Flask(__name__)
app.config.from_object(config)
db.init_app(app)
# Read allowed origins from env, fallback to production + local dev
_allowed = os.getenv(
    "ALLOWED_ORIGINS",
    "https://wenjies.ink,https://www.wenjies.ink,http://localhost:5173,http://127.0.0.1:5173"
).split(",")
cors.init_app(
    app,
    resources={
        r"/slens/*": {"origins": _allowed},
        r"/*": {"origins": _allowed},
    },
    supports_credentials=True,
)
mail.init_app(app)
login_manager.init_app(app)
login_manager.login_view = 'user.login'  # 设置登录视图
login_manager.login_message = 'Please log in to access this page.'
login_manager.login_message_category = 'info'

# 用户加载器
@login_manager.user_loader
def load_user(user_id):
    from models import UserModel
    return UserModel.query.get(int(user_id))

migrate = Migrate(app, db)


app.register_blueprint(user_bp)
app.register_blueprint(media_bp)
app.register_blueprint(transaction_journal_bp)
app.register_blueprint(shots_bp, url_prefix='/slens')

# --- RESTful API routing ---
api = Api(app, prefix="/slens/api")

# 用户和项目相关API
api.add_resource(UserListResource, "/users")              # GET(list), POST(create)
api.add_resource(UserResource, "/users/<int:id>")        # GET(read), PUT(update), DELETE(delete)
api.add_resource(ProjectListResource, "/projects")                 # GET(list), POST(create)
api.add_resource(ProjectResource, "/projects/<int:id>")            # GET(read), PUT(update), DELETE(delete)
api.add_resource(UserProjectLinkResource, "/user-projects")        # POST(link), DELETE(unlink)
api.add_resource(UserProjectsResource, "/users/<int:user_id>/projects")  # GET projects of a user
api.add_resource(UserDeletedProjectsResource, "/users/<int:user_id>/projects/deleted")  # GET deleted projects of a user
api.add_resource(ProjectPermanentDeleteResource, "/projects/<int:id>/permanent")  # DELETE permanent delete

# 模板垃圾箱API
api.add_resource(UserDeletedTemplatesResource, "/users/<int:user_id>/templates/deleted")  # GET deleted templates of a user
api.add_resource(TemplateRestoreResource, "/templates/<int:id>/restore")  # PATCH restore template
api.add_resource(TemplatePermanentDeleteResource, "/templates/<int:id>/permanent")  # DELETE permanent delete template

# 拍摄计划垃圾箱API
api.add_resource(UserDeletedPlansResource, "/users/<int:user_id>/plans/deleted")  # GET deleted plans of a user
api.add_resource(PlanRestoreResource, "/plans/<int:id>/restore")  # PATCH restore plan
api.add_resource(PlanPermanentDeleteResource, "/plans/<int:id>/permanent")  # DELETE permanent delete plan
api.add_resource(ShootingPlanDeleteResource, "/shooting_plans/<int:id>")  # DELETE soft delete plan
api.add_resource(StatisticsResource, "/statistics")                     # GET statistics
api.add_resource(ShootingPlanListResource, "/shooting_plans")           # GET shooting plans for gallery
api.add_resource(ProjectPlansResource, "/projects/<int:project_id>/plans")  # GET plans of a project, POST create plan
api.add_resource(ProjectPlanResource, "/projects/<int:project_id>/plans/<int:plan_id>")  # PUT update plan, DELETE plan
api.add_resource(PlanLensesResource, "/plans/<int:plan_id>/lenses")         # GET lenses of a plan
api.add_resource(LensResource, "/lenses", "/lenses/<int:lens_id>")           # POST create lens, PATCH lens, DELETE lens
api.add_resource(BatchUpdateLensOrderAPI, "/lenses/batch_update_order")     # POST batch update lens order

# 模板相关API
api.add_resource(TemplateListAPI, "/templates")                    # GET(list), POST(create)
api.add_resource(TemplateCloneAPI, "/templates/<int:template_id>/clone")  # POST(clone)
api.add_resource(TemplateUpdateAPI, "/templates/<int:template_id>")      # PATCH(update)
api.add_resource(TemplateSetDefaultAPI, "/templates/<int:template_id>/set_default")  # POST(set default)
api.add_resource(TemplateDeleteAPI, "/templates/<int:template_id>")      # DELETE(delete)
api.add_resource(UserDefaultTemplateAPI, "/templates/default")           # GET(default template)
api.add_resource(ApplyTemplateToLensAPI, "/shooting_plans/<int:plan_id>/lenses/apply_template")  # POST(apply to lens)


@app.route('/')
def start_page():
    return {"code": 200, "msg": "SLens backend is running"}

# 全局错误处理
@app.errorhandler(500)
def internal_error(error):
    print(f"Internal Server Error: {error}")
    return jsonify({"code": 500, "message": "Internal Server Error", "data": None}), 500

@app.errorhandler(404)
def not_found(error):
    return jsonify({"code": 404, "message": "Not Found", "data": None}), 404


def initialize_app():
    """初始化应用数据"""
    with app.app_context():
        # 确保数据库表存在
        db.create_all()
        # 初始化系统模板
        seed_system_templates()

# 在模块导入阶段也执行一次，兼容 flask run
initialize_app()


if __name__ == "__main__":
    debug = os.getenv("FLASK_DEBUG", "0") == "1"
    port = int(os.getenv("PORT", "8006"))
    app.run(host="127.0.0.1", port=port, debug=debug)
