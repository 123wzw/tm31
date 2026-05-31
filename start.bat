@echo off
chcp 65001
echo === 分布式爬虫与知识图谱可视化平台 ===

echo.
echo 1. 启动基础服务 (Redis, MongoDB, Neo4j)...
docker-compose up -d redis mongodb neo4j

echo.
echo 2. 等待服务启动...
timeout /t 15 /nobreak

echo.
echo 3. 安装 Python 依赖...
pip install -r requirements.txt

echo.
echo 4. 下载 spaCy 中文模型...
python -m spacy download zh_core_web_sm

echo.
echo 5. 启动 Celery Worker (请在新终端中运行)...
echo    celery -A scheduler.tasks worker --loglevel=info --concurrency=2 --pool=solo

echo.
echo 6. 启动 Flower 监控面板 (请在新终端中运行)...
echo    celery -A scheduler.tasks flower --port=5555

echo.
echo 7. 启动 FastAPI 服务...
uvicorn api.main:app --host 0.0.0.0 --port=8000 --reload

echo.
echo 服务启动完成！
echo   - API 文档: http://localhost:8000/docs
echo   - 可视化界面: http://localhost:8000/static/index.html
echo   - Flower 监控: http://localhost:5555
echo   - Neo4j 控制台: http://localhost:7474
