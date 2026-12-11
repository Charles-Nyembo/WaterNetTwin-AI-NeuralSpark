FROM python:3.13-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY simulation simulation
COPY ai ai
COPY backend backend
COPY tests tests
COPY pytest.ini pytest.ini
# Les modèles entraînés sont versionnés (ai/models). Pour les régénérer :
#   docker compose run --rm backend sh -c "python -m ai.datasets.build_datasets && python -m ai.training.train_all"
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=40s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/api/health').status==200 else 1)"
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
