#!/bin/bash
# SLens 服务器部署脚本

echo "=== SLens 服务器部署脚本 ==="

# 设置工作目录
cd /srv/slens/backend

# 1. 安装Python依赖
echo "1. 安装Python依赖..."
pip install -r requirements.txt

# 2. 创建环境变量文件
echo "2. 创建环境变量文件..."
if [ ! -f "utils/.env" ]; then
    cat > utils/.env << EOF
# SLens 后端环境配置
SECRET_KEY=SpiritisabestTodosoftware!

# 邮件配置 (请根据实际情况修改)
MAIL_SERVER=smtp.qq.com
MAIL_PORT=465
MAIL_USE_TLS=False
MAIL_USE_SSL=True
MAIL_USERNAME=your_email@qq.com
MAIL_PASSWORD=your_app_password
MAIL_DEFAULT_SENDER=your_email@qq.com

# 其他配置
FLASK_DEBUG=0
PORT=8006

# 允许的跨域来源
ALLOWED_ORIGINS=https://wenjies.ink,https://www.wenjies.ink,http://localhost:5173,http://127.0.0.1:5173
EOF
    echo "✓ 已创建 utils/.env 文件"
else
    echo "✓ .env 文件已存在"
fi

# 3. 创建数据库目录
echo "3. 创建数据库目录..."
mkdir -p instance
chmod 755 instance

# 4. 初始化数据库
echo "4. 初始化数据库..."
python -c "
from app import app, db
with app.app_context():
    db.create_all()
    print('✓ 数据库初始化完成')
"

# 5. 设置文件权限
echo "5. 设置文件权限..."
chmod +x app.py
chmod 644 *.py
chmod 644 blueprints/*.py
chmod 644 models.py
chmod 644 config.py

# 6. 测试启动
echo "6. 测试启动..."
python -c "
try:
    from app import app
    print('✓ 应用导入成功')
except Exception as e:
    print('✗ 应用导入失败:', e)
"

echo "=== 部署完成 ==="
echo "请检查以上输出，确保没有错误"
echo "然后可以运行: python app.py"
