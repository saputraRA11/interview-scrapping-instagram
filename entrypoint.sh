#!/bin/bash
set -e

echo "Creating directories..."
mkdir -p /app/data /app/models /tmp/screenshots
chmod -R 777 /app/data /app/models /tmp/screenshots

echo "Checking directory permissions..."
ls -la /app/ | grep -E "(data|models)"
ls -la /app/data/ 2>/dev/null || echo "Data directory is empty"

echo "Setting JSON storage path..."
export JSON_STORAGE_PATH=${JSON_STORAGE_PATH:-/app/data}
echo "JSON_STORAGE_PATH=${JSON_STORAGE_PATH}"

echo "Starting application..."
exec python -u -m uvicorn main:app --host "${API_HOST:-0.0.0.0}" --port "${API_PORT:-8000}"

