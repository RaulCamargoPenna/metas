#!/usr/bin/env bash
# VPS-side deployment: never execute a commit until its exact master CI run succeeds.
set -Eeuo pipefail
cd /opt/projetos/metas
state_dir=/opt/backups/metas
mkdir -p -m 700 "$state_dir"
exec 9>"$state_dir/ci-deploy.lock"
flock -n 9 || exit 0

sha=$(gh api repos/RaulCamargoPenna/metas/branches/master --jq .commit.sha)
[[ $sha =~ ^[0-9a-f]{40}$ ]] || { echo 'Invalid master SHA' >&2; exit 1; }
if [[ -f .release && $(<.release) == "$sha" ]]; then
    # A failed GitHub API call must be retryable without redeploying.
    python3 scripts/report_deployment.py "$sha" "$state_dir"
    exit 0
fi
if [[ -f $state_dir/last-ci-deploy-attempt && $(<"$state_dir/last-ci-deploy-attempt") == "$sha" ]]; then
    echo "Deployment of $sha was already attempted; operator intervention required" >&2
    exit 0
fi

# API response is ordered newest-first. Accept only the latest push run for this exact SHA.
result=$(gh api 'repos/RaulCamargoPenna/metas/actions/workflows/ci.yml/runs?branch=master&event=push&per_page=20' \
    | python3 -c 'import json,sys; sha=sys.argv[1]; runs=json.load(sys.stdin)["workflow_runs"]; run=next((r for r in runs if r["head_sha"]==sha and r["event"]=="push"), None); print("success" if run and run["status"]=="completed" and run["conclusion"]=="success" else "not-ready")' "$sha")
[[ $result == success ]] || { echo "CI not successful for $sha; not deploying"; exit 0; }

# Resolve the CI-approved checkout before invoking its deployment script. If
# the script changed in this release, running the old inode after checkout
# would silently apply the previous release procedure.
[[ -z $(git status --porcelain --untracked-files=normal) ]] || { echo 'Working tree must be clean' >&2; exit 1; }
git fetch --no-tags origin +refs/heads/master:refs/remotes/origin/master
[[ $(git rev-parse refs/remotes/origin/master) == "$sha" ]] || { echo 'Master moved after CI lookup' >&2; exit 1; }
git switch --detach "$sha"

umask 077
printf '%s\n' "$sha" > "$state_dir/last-ci-deploy-attempt.tmp"
mv "$state_dir/last-ci-deploy-attempt.tmp" "$state_dir/last-ci-deploy-attempt"
echo "Deploying CI-approved master commit $sha"
BACKUP_DIR="$state_dir" bash scripts/deploy.sh "$sha"
python3 scripts/report_deployment.py "$sha" "$state_dir"
