# backend/gunicorn.conf.py
"""
Gunicorn配置文件
优化worker超时和性能设置
"""

import os
import multiprocessing

# 服务器套接字
bind = "0.0.0.0:8006"
backlog = 2048

# Worker进程
workers = multiprocessing.cpu_count() * 2 + 1
worker_class = "sync"
worker_connections = 1000
timeout = int(os.getenv('WORKER_TIMEOUT', '120'))  # 2分钟超时
keepalive = 2

# 重启设置
max_requests = 1000
max_requests_jitter = 50
preload_app = True

# 日志设置
accesslog = "-"
errorlog = "-"
loglevel = "info"
access_log_format = '%(h)s %(l)s %(u)s %(t)s "%(r)s" %(s)s %(b)s "%(f)s" "%(a)s" %(D)s'

# 进程名称
proc_name = "slens"

# 安全设置
limit_request_line = 4094
limit_request_fields = 100
limit_request_field_size = 8190

# 性能优化
worker_tmp_dir = "/dev/shm"  # 使用内存作为临时目录

