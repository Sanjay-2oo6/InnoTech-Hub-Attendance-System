#!/bin/sh
# Container entrypoint: run migrations, then hand the process over to uvicorn.
# Each step is logged so a silent exit on Railway can be located.
set -e
export PYTHONUNBUFFERED=1

echo "[start] migration revision before upgrade:"
python -m alembic current || echo "[start] alembic current failed (exit $?)"

echo "[start] running alembic upgrade head"
python -m alembic upgrade head
echo "[start] migrations done; revision now:"
python -m alembic current || true

python schema_check.py || echo "[start] schema_check failed; continuing"

if [ -n "$BOOTSTRAP_ADMIN_EMAIL" ] && [ -n "$BOOTSTRAP_ADMIN_PASSWORD" ]; then
  python create_admin.py || echo "[start] create_admin failed; continuing"
fi

if [ -n "$DEMO_SEED_PASSWORD" ]; then
  python seed_demo.py || echo "[start] seed_demo failed; continuing"
fi

echo "[start] starting uvicorn on port ${PORT:-8000}"
exec python -m uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --workers 1 --log-level info
