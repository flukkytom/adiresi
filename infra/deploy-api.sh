#!/usr/bin/env bash
# Build + push the API image, then roll the EC2 box (docker compose).
# Usage: ./infra/deploy-api.sh [tag]
set -euo pipefail

# Gate: nothing ships unless the suite is green (SKIP_CHECK=1 to bypass).
if [ "${SKIP_CHECK:-0}" != "1" ]; then
  "$(cd "$(dirname "$0")" && pwd)/../scripts/check.sh"
fi

REGION="${AWS_REGION_OVERRIDE:-af-south-1}"
PROFILE="${AWS_PROFILE:-default}"
TAG="${1:-latest}"
INSTANCE_ID="${EC2_INSTANCE_ID:?Set EC2_INSTANCE_ID}"

ACCOUNT=$(aws sts get-caller-identity --query Account --output text --profile "$PROFILE")
ECR="$ACCOUNT.dkr.ecr.$REGION.amazonaws.com/adiresi-api"

aws ecr get-login-password --region "$REGION" --profile "$PROFILE" \
  | docker login --username AWS --password-stdin "$ACCOUNT.dkr.ecr.$REGION.amazonaws.com"

# Always rebuild the widget bundle — the API serves /v1/widget.js from dist,
# and a stale bundle silently ships an old widget.
(cd apps/widget && pnpm install --frozen-lockfile && pnpm exec vite build)

# The box runs linux/amd64 — force the platform on Apple Silicon.
# Context is the repo root so the widget bundle ships inside the image.
docker build --platform linux/amd64 -f apps/api/Dockerfile -t "adiresi-api:$TAG" .
docker tag "adiresi-api:$TAG" "$ECR:$TAG"
docker push "$ECR:$TAG"

# The box's ECR token expires in 12h — log it in fresh every roll, and check
# the SSM result: a failed pull used to no-op silently behind a stale image.
CMD_ID=$(aws ssm send-command --instance-ids "$INSTANCE_ID" \
  --document-name "AWS-RunShellScript" \
  --parameters "commands=[\"aws ecr get-login-password --region $REGION | docker login --username AWS --password-stdin $ACCOUNT.dkr.ecr.$REGION.amazonaws.com\",\"docker compose -f /opt/adiresi/docker-compose.yml pull api worker\",\"docker compose -f /opt/adiresi/docker-compose.yml up -d api worker\"]" \
  --region "$REGION" --profile "$PROFILE" \
  --query 'Command.CommandId' --output text)

echo "Deployed $ECR:$TAG → $INSTANCE_ID — rolling ($CMD_ID)"

aws ssm wait command-executed --instance-id "$INSTANCE_ID" --command-id "$CMD_ID" \
  --region "$REGION" --profile "$PROFILE" || true
ROLL_STATUS=$(aws ssm get-command-invocation --instance-id "$INSTANCE_ID" --command-id "$CMD_ID" \
  --region "$REGION" --profile "$PROFILE" --query 'Status' --output text)
if [ "$ROLL_STATUS" != "Success" ]; then
  echo "Roll failed on the box ($ROLL_STATUS):" >&2
  aws ssm get-command-invocation --instance-id "$INSTANCE_ID" --command-id "$CMD_ID" \
    --region "$REGION" --profile "$PROFILE" \
    --query '[StandardOutputContent, StandardErrorContent]' --output text >&2
  exit 1
fi
echo "Roll OK"

# Post-deploy: wait for the roll, then sweep the live API.
if [ "${SKIP_SMOKE:-0}" != "1" ]; then
  echo "Waiting for the new containers to come up…"
  sleep 45
  for _ in $(seq 1 30); do
    curl -sf "https://api.adiresi.com.ng/healthz" >/dev/null && break
    sleep 6
  done
  python3 scripts/smoke.py || echo "SMOKE FAILURES — investigate before announcing."
fi
