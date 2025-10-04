#!/bin/bash
# SLens 智能增量同步脚本

echo "=== SLens 智能增量同步 ==="

SERVER="root@slens.wenjies.ink"
REMOTE_PATH="/www/wwwroot/slens/backend"
LOCAL_PATH="backend"

# 检查SSH连接
echo "🔍 检查SSH连接..."
ssh -o ConnectTimeout=10 "$SERVER" "echo 'SSH连接正常'" 2>/dev/null
if [ $? -ne 0 ]; then
    echo "❌ SSH连接失败，请检查网络和密钥配置"
    exit 1
fi

echo "✅ SSH连接正常"

# 创建备份
echo "📦 创建远程备份..."
ssh "$SERVER" "cd $REMOTE_PATH && cp -r services services.backup.$(date +%Y%m%d_%H%M%S) 2>/dev/null || true"

# 同步文件
echo "🚀 开始增量同步..."

rsync -avzP \
    --exclude="__pycache__/" \
    --exclude="*.pyc" \
    --exclude="*.pyo" \
    --exclude=".git/" \
    --exclude="*.log" \
    --exclude="instance/" \
    --exclude="migrations/" \
    --exclude="node_modules/" \
    --exclude="venv/" \
    --exclude=".env" \
    --include="services/" \
    --include="services/*.py" \
    --include="blueprints/" \
    --include="blueprints/*.py" \
    --include="gunicorn.conf.py" \
    --include="start_with_gunicorn.sh" \
    --exclude="*" \
    "$LOCAL_PATH/" \
    "$SERVER:$REMOTE_PATH/"

if [ $? -eq 0 ]; then
    echo "✅ 同步成功"
else
    echo "❌ 同步失败"
    exit 1
fi

# 设置权限
echo "🔐 设置文件权限..."
ssh "$SERVER" "chmod +x $REMOTE_PATH/start_with_gunicorn.sh 2>/dev/null || true"

# 重启服务
echo "🔄 重启服务..."
ssh "$SERVER" "supervisorctl restart slens"

# 检查状态
echo "📊 检查服务状态..."
ssh "$SERVER" "supervisorctl status slens"

echo "🎉 增量同步完成！"

