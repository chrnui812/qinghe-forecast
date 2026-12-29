FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# 先装依赖，利用镜像层缓存
COPY pyproject.toml requirements.txt ./
COPY src ./src
RUN pip install --no-cache-dir -r requirements.txt && \
    pip install --no-cache-dir -e .

# 示例数据与前端
COPY scripts ./scripts
COPY data/sample ./data/sample
COPY src/qinghe/web ./src/qinghe/web

EXPOSE 8000

CMD ["uvicorn", "qinghe.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
