# 生产环境配置
from dotenv import load_dotenv
import os

BASE_DIR = os.path.dirname(__file__)
DOTENV_PATH = os.path.join(BASE_DIR, "utils", ".env")

# 尝试加载 .env 文件
if os.path.exists(DOTENV_PATH):
    load_dotenv(DOTENV_PATH)
else:
    # 如果没有 .env 文件，尝试从项目根目录加载
    root_env_path = os.path.join(os.path.dirname(BASE_DIR), ".env")
    if os.path.exists(root_env_path):
        load_dotenv(root_env_path)

# Flask 密钥配置
SECRET_KEY = os.getenv("SECRET_KEY", "SpiritisabestTodosoftware!")

# SQLite 数据库配置
SQLALCHEMY_DATABASE_URI = 'sqlite:///db.sqlite3'
SQLALCHEMY_TRACK_MODIFICATIONS = True

# 邮件配置
MAIL_SERVER = os.getenv("MAIL_SERVER", "smtp.qq.com")
MAIL_PORT = int(os.getenv("MAIL_PORT", 465))
MAIL_USE_TLS = os.getenv("MAIL_USE_TLS", "False").lower() == "true"
MAIL_USE_SSL = os.getenv("MAIL_USE_SSL", "True").lower() == "true"
MAIL_USERNAME = os.getenv("MAIL_USERNAME")
MAIL_PASSWORD = os.getenv("MAIL_PASSWORD")
MAIL_DEFAULT_SENDER = os.getenv("MAIL_DEFAULT_SENDER")

# 生产环境设置
FLASK_DEBUG = os.getenv("FLASK_DEBUG", "0") == "1"
PORT = int(os.getenv("PORT", 8006))

