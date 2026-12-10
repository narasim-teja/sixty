#!/usr/bin/env bash
# Puts a commit on the server:  deploy/deploy.sh [COMMIT]      (default HEAD; an older one rolls back)
# The code goes up through S3 and is installed over SSM, so the server needs no SSH and no Git access.
set -euo pipefail
cd "$(dirname "$0")/.."
export AWS_PROFILE=sixty AWS_REGION=us-east-1
bucket=sixty-keeper-$(aws sts get-caller-identity --query Account --output text)

commit=$(git rev-parse --short=12 "${1:-HEAD}")
[[ -n "${1:-}" || -z "$(git status --porcelain)" ]] || { echo "commit your changes first" >&2; exit 1; }
server=$(aws cloudformation describe-stacks --stack-name sixty-server --query 'Stacks[0].Outputs[?OutputKey==`InstanceId`].OutputValue' --output text)

git archive --format=tar.gz "$commit" | aws s3 cp - "s3://$bucket/deploy/$commit.tar.gz" --only-show-errors
script="set -euo pipefail
cloud-init status --wait >/dev/null || true
test -e /var/lib/sixty-server-ready || { echo 'the server did not finish setting up: see /var/log/cloud-init-output.log'; exit 1; }
dir=/opt/sixty/releases/$commit
mkdir -p \$dir
aws s3 cp s3://$bucket/deploy/$commit.tar.gz - --region $AWS_REGION | tar -xz -C \$dir
touch \$dir
bash \$dir/deploy/server/install.sh $bucket"
params=$(python3 -c 'import json,sys; print(json.dumps({"commands": ["bash -c " + __import__("shlex").quote(sys.argv[1])], "executionTimeout": ["900"]}))' "$script")
id=$(aws ssm send-command --instance-ids "$server" --document-name AWS-RunShellScript --comment "deploy $commit" --parameters "$params" --query Command.CommandId --output text)
echo "deploying $commit to $server"
while :; do
  sleep 4
  state=$(aws ssm get-command-invocation --command-id "$id" --instance-id "$server" --query Status --output text)
  [[ "$state" == Pending || "$state" == InProgress || "$state" == Delayed ]] || break
done
aws ssm get-command-invocation --command-id "$id" --instance-id "$server" --query '[StandardOutputContent,StandardErrorContent]' --output text
echo "$state"
[[ "$state" == Success ]]
