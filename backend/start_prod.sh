#!/bin/bash
# SLens 生产环境启动脚本

echo "=== SLens 生产环境启动 ==="

# 设置环境变量
export FLASK_APP=app.py
export FLASK_ENV=production
export PYTHONPATH=/srv/slens/backend:$PYTHONPATH

# 进入后端目录
cd /srv/slens/backend

# 检查依赖
echo "检查Python依赖..."
python -c "
import sys
required_modules = ['flask', 'werkzeug', 'sqlalchemy', 'flask_cors', 'flask_mail']
missing = []
for module in required_modules:
    try:
        __import__(module)
    except ImportError:
        missing.append(module)

if missing:
    print(f'⚠️ 缺少依赖: {missing}')
    print('请运行: pip install -r requirements.txt')
    # 不要使用 sys.exit(1)，让应用继续运行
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

# 启动应用
echo "启动SLens后端服务..."
python app.py
