FROM python:3.12-slim
WORKDIR /app
RUN useradd -m -u 1000 appuser
COPY requirements-serving.txt requirements-sequence.txt ./
ARG ENABLE_SEQUENCE=0
RUN pip install --no-cache-dir -r requirements-serving.txt && if [ "$ENABLE_SEQUENCE" = "1" ]; then pip install --no-cache-dir -r requirements-sequence.txt; fi
COPY --chown=appuser:appuser app.py ./app.py
COPY --chown=appuser:appuser source ./source
COPY --chown=appuser:appuser digital_twin ./digital_twin
COPY --chown=appuser:appuser public ./public
COPY --chown=appuser:appuser README.md ./README.md
USER appuser
EXPOSE 7860
CMD ["python","-m","uvicorn","app:app","--host","0.0.0.0","--port","7860"]
