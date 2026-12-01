FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg espeak-ng && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY requirements.txt requirements-media.txt ./
ARG MEDIA_RUNTIME=false
RUN pip install --no-cache-dir -r requirements.txt
RUN if [ "$MEDIA_RUNTIME" = "true" ]; then pip install --no-cache-dir -r requirements-media.txt; fi
COPY app ./app
RUN useradd -u 10001 -m app && mkdir -p /data /work && chown -R app:app /data /work
USER app
EXPOSE 8092
HEALTHCHECK --interval=15s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8092/healthz',timeout=4).read()"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8092"]
