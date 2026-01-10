FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        wkhtmltopdf \
        fontconfig \
        xfonts-75dpi \
        xfonts-base && \
    rm -rf /var/lib/apt/lists/*
EXPOSE 8000
CMD ["python", "main.py"]