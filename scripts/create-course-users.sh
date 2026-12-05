#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

compose=(docker compose -f compose.yaml -f compose.local.yaml)
occ=("${compose[@]}" exec -T -u www-data nextcloud php occ)
if ! "${occ[@]}" status --output=json | grep -E '"installed"[[:space:]]*:[[:space:]]*true' >/dev/null; then
  echo 'Сначала завершите установку Nextcloud и создайте администратора в браузере.' >&2
  exit 1
fi

umask 077
accounts=.env.accounts
if [[ ! -e "$accounts" ]]; then
  (set -o noclobber; : > "$accounts")
fi
chmod 600 "$accounts"

for name in teacher student01 student02; do
  case "$name" in
    teacher) group=teachers; label='Мұғалім' ;;
    student01) group=students; label='Оқушы 1' ;;
    student02) group=students; label='Оқушы 2' ;;
  esac
  if "${occ[@]}" user:info "$name" >/dev/null 2>&1; then
    if ! "${occ[@]}" group:info "$group" >/dev/null 2>&1; then
      "${occ[@]}" group:add "$group"
    fi
    "${occ[@]}" group:adduser "$group" "$name"
    continue
  fi
  password="$(sed -n "s/^$name=//p" "$accounts")"
  if [[ -z "$password" ]]; then
    password="$(openssl rand -hex 20)"
    printf '%s=%s\n' "$name" "$password" >> "$accounts"
  fi
  printf '%s\n' "$password" |
    "${compose[@]}" exec -T -u www-data nextcloud sh -c '
      IFS= read -r NC_PASS
      export NC_PASS
      exec php occ user:add --password-from-env --group "$1" --display-name "$2" "$3"
    ' sh "$group" "$label" "$name"
done
printf '%s\n' 'Учётные записи готовы. Пароли новых пользователей находятся в локальном файле .env.accounts.'
