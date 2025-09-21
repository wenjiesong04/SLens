#!/bin/bash
# backend/start_with_gunicorn.sh
# 使用Gunicorn启动SLens后端服务

echo "=== SLens 使用Gunicorn启动 ==="

# 设置环境变量
export FLASK_APP=app.py
export FLASK_ENV=production
export PYTHONPATH=/www/wwwroot/slens/backend:$PYTHONPATH

# 超时配置
export WORKER_TIMEOUT=120
export QWEN_API_TIMEOUT=60
export WANX_API_TIMEOUT=45
export MODEL_SWITCH_TIMEOUT=30

# 进入后端目录
cd /www/wwwroot/slens/backend

# 检查依赖
echo "检查Python依赖..."
python -c "
import sys
required_modules = ['flask', 'werkzeug', 'sqlalchemy', 'flask_cors', 'flask_mail', 'gunicorn']
missing = []
for module in required_modules:
    try:
        __import__(module)
    except ImportError:
        missing.append(module)

if missing:
    print(f'⚠️ 缺少依赖: {missing}')
    print('请运行: pip install -r requirements.txt')
else:
    print('✓ 所有依赖已安装')
"

# 检查数据库
echo "检查数据库..."
if [ ! -f "instance/db.sqlite3" ]; then
    echo "初始化数据库..."
    python -c "
from app import app, db
with app.app_context():
    db.create_all()
    print('✓ 数据库初始化完成')
"
fi

# 使用Gunicorn启动应用
echo "启动SLens后端服务 (Gunicorn)..."
gunicorn -c gunicorn.conf.py app:app

