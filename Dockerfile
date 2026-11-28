# The linked data service: the web application, the data layers and the Python service
# that serves both. Built by Cloud Build when the Publish workflow deploys from source.

# ---- the web application
FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

# ---- the service
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080
WORKDIR /app

COPY requirements-enrich.txt requirements-publish.txt ./
RUN pip install --no-cache-dir "rdflib>=6.0.0" -r requirements-enrich.txt -r requirements-publish.txt

COPY data.ttl vocab.ttl shapes.ttl context.json links.ttl evidence.ttl ./
COPY bibliography/abr50.ttl bibliography/abr50.ttl
COPY reconciliation/ reconciliation/
COPY extractions/ extractions/
COPY enrich/ enrich/
COPY publish/ publish/
COPY static/ static/

# Rebuild the layers from data.ttl offline and write the dumps and the item index.
# `enrich all` exits non-zero if validation fails, so a broken layer cannot be published.
RUN python -m enrich all > /dev/null && python -m publish build > /dev/null

COPY --from=web /web/dist web/dist

# Nothing is written at run time, so the service does not need to run as root.
USER nobody
EXPOSE 8080
CMD ["python", "-m", "publish", "serve", "--host", "0.0.0.0", "--no-build", "--log", "-"]
