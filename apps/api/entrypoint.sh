#!/bin/sh
set -eu

# Migrations are an explicit deployment/bootstrap step using the eaos
# migration role. The API runtime must never auto-migrate and must use only
# the least-privileged application credential provided by the deployment.
echo "Starting Enterprise Agent OS API (migrations are disabled here)..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips="*"
