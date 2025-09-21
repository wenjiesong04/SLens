# SLens 项目

## 项目简介

SLens是一个基于Vue.js前端和Flask后端的全栈Web应用项目。

## 项目结构

```
SLens/
├── backend/                 # Flask后端应用
│   ├── app.py              # 主应用文件
│   ├── blueprints/         # 蓝图模块
│   ├── models.py           # 数据模型
│   ├── services/           # 业务逻辑服务
│   ├── migrations/         # 数据库迁移文件
│   └── requirements.txt    # Python依赖
├── frontend/               # Vue.js前端应用
│   ├── src/                # 源代码
│   │   ├── components/     # Vue组件
│   │   ├── views/          # 页面视图
│   │   ├── stores/         # Pinia状态管理
│   │   ├── utils/          # 工具函数
│   │   └── api/            # API接口
│   ├── package.json        # Node.js依赖
│   └── vite.config.ts      # Vite配置
├── uploads/                # 文件上传目录
└── sync_incremental.sh     # 增量同步脚本
```

## 技术栈

### 后端
- **Flask**: Python Web框架
- **SQLAlchemy**: ORM数据库操作
- **Alembic**: 数据库迁移工具
- **Gunicorn**: WSGI服务器

### 前端
- **Vue.js 3**: 前端框架
- **TypeScript**: 类型安全的JavaScript
- **Vite**: 构建工具
- **Pinia**: 状态管理
- **Element Plus**: UI组件库

## Git 工作流程

### 分支结构
- `main`: 主分支，用于生产环境
- `develop`: 开发分支，用于集成开发
- `feature/*`: 功能分支，用于开发新功能
- `hotfix/*`: 热修复分支，用于紧急修复

### 开发流程
1. 从 `develop` 分支创建功能分支
2. 在功能分支上进行开发
3. 完成开发后合并到 `develop` 分支
4. 测试通过后合并到 `main` 分支

### 常用命令
```bash
# 查看分支
git branch

# 切换分支
git checkout <branch-name>

# 创建并切换分支
git checkout -b <new-branch-name>

# 合并分支
git merge <branch-name>

# 查看提交历史
git log --oneline

# 查看文件状态
git status
```

## 环境配置

### 后端环境
1. 安装Python依赖：
```bash
cd backend
pip install -r requirements.txt
```

2. 配置环境变量（参考 `env.example`）

3. 运行数据库迁移：
```bash
flask db upgrade
```

### 前端环境
1. 安装Node.js依赖：
```bash
cd frontend
npm install
```

2. 启动开发服务器：
```bash
npm run dev
```

## 部署

### 生产环境部署
使用提供的部署脚本：
```bash
./backend/deploy.sh
```

### Gunicorn部署
```bash
./backend/start_with_gunicorn.sh
```

## 贡献指南

1. Fork项目
2. 创建功能分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 创建Pull Request

## 许可证

本项目采用MIT许可证 - 查看 [LICENSE](LICENSE) 文件了解详情。
