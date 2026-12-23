#!/usr/bin/env bash
# Run on the VPS only after the GitHub Actions test jobs pass.
set -Eeuo pipefail
cd /opt/projetos/metas

expected=${1:?expected CI commit SHA required}
[[ $expected =~ ^[0-9a-f]{40}$ ]] || { echo 'Expected a 40-character commit SHA' >&2; exit 2; }
exec 9>.deploy.lock
flock -n 9 || { echo 'Another deployment is in progress' >&2; exit 1; }

for file in .env.production secrets/postgres_password secrets/smtp_password secrets/grafana_admin_password; do
  [[ -s $file ]] || { echo "Missing required $file" >&2; exit 1; }
done
for file in .env.production secrets/postgres_password secrets/smtp_password; do
  [[ $(stat -c '%a' "$file") == 600 ]] || { echo "$file must be chmod 600" >&2; exit 1; }
done
[[ -z $(git status --porcelain --untracked-files=normal) ]] || { echo 'Working tree must be clean' >&2; exit 1; }

git fetch --no-tags origin +refs/heads/master:refs/remotes/origin/master
actual=$(git rev-parse refs/remotes/origin/master)
[[ $expected == "$actual" ]] || { echo 'CI SHA is not current remote master; refusing stale release' >&2; exit 1; }
git cat-file -e "$expected^{commit}"

git switch --detach "$expected"
# systemd's restrictive umask makes newly checked-out tracked files 0600/0700.
# These public configuration files must be readable by non-root monitoring UIDs.
chmod 755 grafana grafana/provisioning grafana/provisioning/datasources
chmod 644 prometheus.production.yml tempo.yml grafana/provisioning/datasources/observability.yml
compose=(docker compose --env-file .env.production -f compose.prod.yml -f compose.observability.yml)
"${compose[@]}" config -q

# A persistent volume means there may already be application data. Fail closed if it cannot be dumped.
had_database=false
if docker volume inspect metas_postgres_data >/dev/null 2>&1; then had_database=true; fi
"${compose[@]}" build backend frontend
"${compose[@]}" up -d --wait db redis
"${compose[@]}" up -d --no-deps tempo

if [[ $had_database == true ]]; then
  backup_dir=${BACKUP_DIR:-"$HOME/metas-backups"}
  mkdir -p -m 700 "$backup_dir"
  chmod 700 "$backup_dir"
  backup="$backup_dir/metas-$(date -u +%Y%m%dT%H%M%SZ)-${expected:0:12}.dump"
  umask 077
  "${compose[@]}" exec -T db sh -c 'exec pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$backup.tmp"
  [[ -s $backup.tmp ]] && "${compose[@]}" exec -T db pg_restore -l < "$backup.tmp" >/dev/null || { rm -f "$backup.tmp"; echo 'Database backup validation failed; no migration attempted' >&2; exit 1; }
  mv "$backup.tmp" "$backup"
  echo "Verified pre-migration backup: $backup"
fi

"${compose[@]}" run --rm --no-deps backend python -m django collectstatic --noinput
"${compose[@]}" run --rm --no-deps backend python -m django migrate --noinput
"${compose[@]}" up -d --no-deps backend
"${compose[@]}" up -d --no-deps frontend
"${compose[@]}" up -d --no-deps prometheus tempo grafana

for service in backend frontend prometheus tempo grafana; do
  healthy=false
  for attempt in $(seq 1 30); do
    container=$("${compose[@]}" ps -q "$service")
    if [[ -n $container ]]; then
      if [[ $service == backend || $service == frontend ]]; then
        status=$(docker inspect --format '{{.State.Health.Status}}' "$container")
        [[ $status == healthy ]] && healthy=true
      else
        status=$(docker inspect --format '{{.State.Running}}' "$container")
        [[ $status == true ]] && healthy=true
      fi
    fi
    [[ $healthy == true ]] && break
    sleep 3
  done
  [[ $healthy == true ]] || { echo "$service failed container check; release not marked (restore backup manually if needed)" >&2; exit 1; }
done
"${compose[@]}" exec -T backend python - < scripts/check-observability.py
"${compose[@]}" exec -T frontend wget -q -O /dev/null http://127.0.0.1/healthz
"${compose[@]}" exec -T backend python -c "import urllib.request; urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:8000/healthz', headers={'Host':'metas.raulcamargo.com.br','X-Forwarded-Proto':'https'}), timeout=3).read()"
# The public URL must serve Grafana rather than the SPA fallback before recording a release.
curl -fsS --max-time 20 https://metas.raulcamargo.com.br/grafana/login | python3 -c 'import sys; assert "grafana" in sys.stdin.read().lower(), "Grafana login missing"'
[[ $(curl -sS --max-time 10 -o /dev/null -w '%{http_code}' https://metas.raulcamargo.com.br/api/v1/metrics/) == 404 ]] || { echo 'Public metrics endpoint is not blocked' >&2; exit 1; }
printf '%s\n' "$expected" > .release.tmp
mv .release.tmp .release
echo "Released $expected"
