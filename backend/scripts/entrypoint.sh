#!/bin/sh
# Apply database migrations, then start whatever command was given (the API server).
set -e
echo "Running database migrations..."
alembic upgrade head
exec "$@"
