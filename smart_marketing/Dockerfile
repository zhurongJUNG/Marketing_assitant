# 智慧营销助手（保险智慧营销 + 线上商城导购）
# 单容器运行：Flask 应用 + SQLite + vosk 离线语音识别
# 数字分身视频合成（Duix.Avatar）需要 NVIDIA GPU，另行部署后把地址填入系统设置。
FROM python:3.11-slim

WORKDIR /app

# 依赖（国内网络可加 -i https://pypi.tuna.tsinghua.edu.cn/simple）
RUN pip install --no-cache-dir flask==3.1.* vosk==0.3.*

# 应用代码
COPY app.py db.py llm.py duix.py ./
COPY index.html admin.html ./

# vosk 中文模型（66MB，构建上下文需能访问 models/ 目录）
COPY models/vosk-model-small-cn-0.22 /app/models/vosk-model-small-cn-0.22

# 数据库在容器卷中初始化（首次启动自动建表播种）
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
VOLUME ["/app/data"]

EXPOSE 8800

# 健康检查
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8800/api/v1/industries',timeout=4)" || exit 1

# DB 放数据卷：启动时符号链接 /app/data 到库文件位置由 app 自动处理
# （app.py 的 DB_PATH 为源码目录下 marketing.db，容器内挂 /app/data 覆盖）
COPY --chmod=755 <<'EOF' /app/entrypoint.sh
#!/bin/sh
set -e
# 首次启动把库初始化到数据卷
if [ ! -f /app/data/marketing.db ]; then
  python -c "import db; db.init_db({})" 2>/dev/null || true
  [ -f /app/marketing.db ] && cp /app/marketing.db /app/data/ 2>/dev/null || true
fi
ln -sf /app/data/marketing.db /app/marketing.db 2>/dev/null || true
DOCKER=1 exec python app.py
EOF

CMD ["/app/entrypoint.sh"]
