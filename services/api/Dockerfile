FROM python:3.12-alpine
RUN apk add --no-cache ffmpeg
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
EXPOSE 8092
HEALTHCHECK --interval=30s --timeout=5s CMD wget -qO- http://127.0.0.1:8092/healthz || exit 1
USER 65532:65532
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8092"]
