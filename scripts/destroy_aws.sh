#!/usr/bin/env bash
# Remove everything deploy_aws.sh created, including the images.
set -euo pipefail
cd "$(dirname "$0")/.."
terraform -chdir=infra/aws destroy -input=false -auto-approve -var "image_tag=destroy"
