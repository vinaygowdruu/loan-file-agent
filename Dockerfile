FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir . && useradd -m app && mkdir /data && chown app /data
USER app
ENV DATA_DIR=/data
EXPOSE 8020
CMD ["uvicorn", "--factory", "loan_file_agent.api:production_app", "--host", "0.0.0.0", "--port", "8020"]
