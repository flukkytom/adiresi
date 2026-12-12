#!/usr/bin/env bash
# Render /opt/adiresi/.env from the adiresi/prod Secrets Manager secret.
# Runs ON the box (via SSM). Values are double-quoted so the file can also be
# `source`d by bash — compose's env_file parser strips the quotes.
set -euo pipefail

SECRET_ID="${SECRET_ID:-adiresi/prod}"
REGION="${AWS_REGION:-af-south-1}"

aws secretsmanager get-secret-value \
  --secret-id "$SECRET_ID" --region "$REGION" \
  --query SecretString --output text \
| python3 -c '
import json, sys
for k, v in json.load(sys.stdin).items():
    v = str(v).replace("\\", "\\\\").replace(chr(34), "\\" + chr(34))
    print(f"{k}=\"{v}\"")
' > /opt/adiresi/.env

echo "rendered $(grep -c '=' /opt/adiresi/.env) vars to /opt/adiresi/.env"
