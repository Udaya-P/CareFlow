# Used by Django, both Celery workers and Celery Beat. See compose.yaml.
FROM python:3.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# The static files volume takes its owner from this folder.
RUN useradd --system --no-create-home careflow \
    && mkdir staticfiles \
    && chown careflow staticfiles
USER careflow

EXPOSE 8000

# -v 0 turns off the access log, because search text can contain names.
CMD ["daphne", "-v", "0", "-b", "0.0.0.0", "-p", "8000", "config.asgi:application"]
