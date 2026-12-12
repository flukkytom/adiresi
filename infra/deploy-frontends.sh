#!/usr/bin/env bash
# Build the three public SPAs and push them to their S3 buckets.
# Usage: ./infra/deploy-frontends.sh
set -euo pipefail

# Gate: nothing ships unless the suite is green (SKIP_CHECK=1 to bypass).
if [ "${SKIP_CHECK:-0}" != "1" ]; then
  "$(cd "$(dirname "$0")" && pwd)/../scripts/check.sh"
fi

REGION="${AWS_REGION_OVERRIDE:-af-south-1}"
PROFILE="${AWS_PROFILE:-default}"

# Defaults are the prod subdomains; override with env while the domain
# isn't pointed (e.g. the dxxx.cloudfront.net edges).
API="${API_URL_OVERRIDE:-https://api.adiresi.com.ng}"
SITE="${SITE_URL_OVERRIDE:-https://adiresi.com.ng}"
APP="${CONSOLE_URL_OVERRIDE:-https://console.adiresi.com.ng}"

SITE_BUCKET="${SITE_BUCKET:-adiresi-site}"
CONSOLE_BUCKET="${CONSOLE_BUCKET:-adiresi-console}"
CAPTURE_BUCKET="${CAPTURE_BUCKET:-adiresi-c}"

cf_dist() { # S3 bucket name → CloudFront distribution id
  aws cloudfront list-distributions --profile "$PROFILE" \
    --query "DistributionList.Items[?Origins.Items[?starts_with(DomainName,'$1.')]].Id | [0]" \
    --output text
}

CF_SITE_DIST_ID="${CF_SITE_DIST_ID:-$(cf_dist "$SITE_BUCKET")}"
CF_CONSOLE_DIST_ID="${CF_CONSOLE_DIST_ID:-$(cf_dist "$CONSOLE_BUCKET")}"
CF_C_DIST_ID="${CF_C_DIST_ID:-$(cf_dist "$CAPTURE_BUCKET")}"

pnpm install --frozen-lockfile

build() { # app_dir, bucket, cf_distribution_id
  local dir="$1" bucket="$2" dist_id="$3"
  (cd "apps/$dir" && pnpm exec vite build)
  aws s3 sync "apps/$dir/dist" "s3://$bucket" --delete \
    --cache-control "public,max-age=300" \
    --exclude "assets/*" --region "$REGION" --profile "$PROFILE"
  aws s3 sync "apps/$dir/dist/assets" "s3://$bucket/assets" --delete \
    --cache-control "public,max-age=31536000,immutable" \
    --region "$REGION" --profile "$PROFILE"
  aws cloudfront create-invalidation --distribution-id "$dist_id" --paths "/*" \
    --profile "$PROFILE" >/dev/null
  echo "→ $bucket deployed"
}

export VITE_API_URL="$API"

VITE_CONSOLE_URL="$APP" \
  build site "$SITE_BUCKET" "$CF_SITE_DIST_ID"

VITE_SITE_URL="$SITE" \
  build console "$CONSOLE_BUCKET" "$CF_CONSOLE_DIST_ID"

build capture "$CAPTURE_BUCKET" "$CF_C_DIST_ID"
