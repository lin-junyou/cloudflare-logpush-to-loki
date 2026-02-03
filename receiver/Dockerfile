# Cloudflare Logpush Receiver Dockerfile
FROM python:3.11-slim

# 設定工作目錄
WORKDIR /app

# 複製 requirements.txt 並安裝依賴
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 複製應用程式碼
COPY main.py .

# 暴露 Port
EXPOSE 8080

# 啟動應用
CMD ["python", "main.py"]
