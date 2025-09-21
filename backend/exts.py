from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from flask_mail import Mail
from flask_login import LoginManager


db = SQLAlchemy()
cors = CORS()  # 允许前端跨域访问
mail = Mail()
login_manager = LoginManager()