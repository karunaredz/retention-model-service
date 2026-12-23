#!/usr/bin/env bash
# Deploy the service to AWS Lambda.
#
# Needs: AWS CLI v2 with credentials (`aws sts get-caller-identity` works), Docker, and
# Terraform 1.6 or later. Create infra/aws/terraform.tfvars from the example first.
#
#   ./scripts/deploy_aws.sh
#
# Costs: within the AWS free tier for light use. infra/aws sets a monthly budget alarm.
set -euo pipefail

cd "$(dirname "$0")/.."
TF="terraform -chdir=infra/aws"
REGION=$(awk -F'"' '/^region/ {print $2}' infra/aws/terraform.tfvars 2>/dev/null || true)
REGION=${REGION:-ap-southeast-2}
TAG=$(git rev-parse --short HEAD)

echo "== 1. Image repository"
$TF init -input=false
$TF apply -input=false -auto-approve -target=aws_ecr_repository.this \
  -target=aws_ecr_lifecycle_policy.this
REPO=$($TF output -raw ecr_repository_url)

echo "== 2. Build and push image $TAG"
# Tags are immutable, so an image already pushed for this commit is reused.
if aws ecr describe-images --region "$REGION" --repository-name "${REPO##*/}" \
    --image-ids imageTag="$TAG" >/dev/null 2>&1; then
  echo "Image $TAG already in the repository"
else
  aws ecr get-login-password --region "$REGION" |
    docker login --username AWS --password-stdin "${REPO%%/*}"
  docker build --platform linux/amd64 --provenance=false -f Dockerfile.lambda -t "$REPO:$TAG" .
  docker push "$REPO:$TAG"
fi

echo "== 3. Function, API, logs and budget"
$TF apply -input=false -auto-approve -var "image_tag=$TAG"
URL=$($TF output -raw api_url)

echo "== 4. Smoke test"
python3 scripts/smoke_test.py "$URL"
echo "Deployed: $URL/docs"
