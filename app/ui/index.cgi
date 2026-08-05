#!/bin/bash
set -u

APP_NAME="quicproxy-fpk"
SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
PACKAGE_ROOT=$(cd "$SCRIPT_DIR/../.." && pwd)
APP_ROOT="${TRIM_APPDEST:-$PACKAGE_ROOT}"
for candidate in "$APP_ROOT" "$SCRIPT_DIR/.." "$PACKAGE_ROOT/target" "$PACKAGE_ROOT" "$PACKAGE_ROOT/app"; do
    if [ -d "$candidate/www" ]; then
        APP_ROOT="$candidate"
        break
    fi
done

# fnOS normally extracts app.tgz beside ui/, but keep the direct sibling as a
# final fallback for older package layouts where TRIM_APPDEST is not exported.
[ -d "$APP_ROOT/www" ] || APP_ROOT=$(cd "$SCRIPT_DIR/.." && pwd)

DATA_ROOT="${TRIM_DATA_SHARE_PATHS:-}"
DATA_ROOT="${DATA_ROOT%%:*}"
DATA_ROOT="${DATA_ROOT:-/var/apps/${APP_NAME}/var}"
WEB_ROOT="${APP_ROOT}/www"
PORT="${QUICPROXY_MANAGE_PORT:-8080}"
PASSWORD_FILE="${DATA_ROOT}/manage-password"

header() { printf 'Content-Type: %s\r\n\r\n' "$1"; }
status() { printf 'Status: %s\r\nContent-Type: text/plain; charset=utf-8\r\n\r\n%s\n' "$1" "$2"; }
json_escape() {
    local line escaped first=1
    while IFS= read -r line || [ -n "$line" ]; do
        escaped=$(printf '%s' "$line" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g')
        [ "$first" = 1 ] || printf '\\n'
        printf '%s' "$escaped"
        first=0
    done
}

uri="${REQUEST_URI:-/}"
request_path="${uri%%\?*}"
marker="/index.cgi"
case "$request_path" in
    *"$marker"*)
        script_path="${request_path%%$marker*}${marker}"
        raw="${uri#*$marker}"
        ;;
    *)
        script_path="${SCRIPT_NAME:-/cgi/ThirdParty/${APP_NAME}/index.cgi}"
        raw=/
        ;;
esac
[ -n "$raw" ] || raw=/
path="${raw%%\?*}"
[ -n "$path" ] || path=/

password=$(cat "$PASSWORD_FILE" 2>/dev/null || true)
request_host="${HTTP_HOST:-127.0.0.1:${PORT}}"
embedded_url="http://${request_host}${script_path}"

# Keep the Web UI's optional server-session API in sync with the current CGI
# URL and install-generated key for clients that use server-side persistence.
if [ "${REQUEST_METHOD:-GET}" = GET ] && [ "$path" = /api/persist/web_server_sessions ]; then
    value=$(printf '[{"label":"QuicProxy","url":"%s","password":"%s"}]\n' "$embedded_url" "$password" | json_escape)
    printf 'Content-Type: application/json; charset=utf-8\r\n\r\n{"value":"%s"}\n' "$value"
    exit 0
fi
if [ "${REQUEST_METHOD:-GET}" = GET ] && [ "$path" = /api/persist/web_last_server_url ]; then
    value=$(printf '"%s"' "$embedded_url")
    printf 'Content-Type: application/json; charset=utf-8\r\n\r\n{"value":%s}\n' "$value"
    exit 0
fi

# Proxy all manager and core API routes through the local management process.
# The browser session does not need to know the generated key; it is added here.
case "$path" in
    /observe|/outbounds|/selector|/mode|/connections|/trace|/request|/quit|/traffic|/api/*)
        command -v curl >/dev/null 2>&1 || { status 503 'curl 不可用'; exit 0; }
        mkdir -p "$DATA_ROOT"
        headers_file="$DATA_ROOT/.headers.$$"
        body_file="$DATA_ROOT/.body.$$"
        request_file="$DATA_ROOT/.request.$$"
        trap 'rm -f "$headers_file" "$body_file" "$request_file"' EXIT

        method="${REQUEST_METHOD:-GET}"
        args=(--silent --show-error --max-time 20 --request "$method" --dump-header "$headers_file" --output "$body_file")
        if [ -n "${HTTP_AUTHORIZATION:-}" ]; then
            args+=(--header "Authorization: ${HTTP_AUTHORIZATION}")
        elif [ -n "$password" ]; then
            args+=(--header "Authorization: ${password}")
        fi
        if [ "$method" = POST ] || [ "$method" = PUT ] || [ "$method" = PATCH ] || [ "$method" = DELETE ]; then
            cat >"$request_file"
            args+=(--header 'Content-Type: application/json' --data-binary "@$request_file")
        fi
        curl "${args[@]}" "http://127.0.0.1:${PORT}${raw}" || { status 502 'QuicProxy 管理服务不可用'; exit 0; }
        code=$(awk 'NR==1{print $2}' "$headers_file")
        type=$(awk 'BEGIN{IGNORECASE=1}/^Content-Type:/{sub(/^[^:]*:[[:space:]]*/,"");print;exit}' "$headers_file")
        [ -n "$code" ] || code=200
        [ -n "$type" ] || type='application/json; charset=utf-8'
        printf 'Status: %s\r\nContent-Type: %s\r\n\r\n' "$code" "$type"
        cat "$body_file"
        exit 0
        ;;
esac

[ "$path" = / ] && path=/index.html
case "$path" in *..*) status 400 'Bad Request'; exit 0 ;; esac
target="$WEB_ROOT$path"
[ -f "$target" ] || { status 404 'Not Found'; exit 0; }

case "${target##*.}" in
    html) mime='text/html; charset=utf-8' ;;
    css) mime='text/css; charset=utf-8' ;;
    js|mjs) mime='application/javascript; charset=utf-8' ;;
    json|map) mime='application/json; charset=utf-8' ;;
    png) mime='image/png' ;;
    jpg|jpeg) mime='image/jpeg' ;;
    gif) mime='image/gif' ;;
    svg) mime='image/svg+xml' ;;
    ico) mime='image/x-icon' ;;
    wasm) mime='application/wasm' ;;
    bin) mime='application/octet-stream' ;;
    woff) mime='font/woff' ;;
    woff2) mime='font/woff2' ;;
    ttf) mime='font/ttf' ;;
    *) mime='application/octet-stream' ;;
esac

header "$mime"
if [ "$path" = /index.html ] || [ "$path" = / ]; then
    base_path="${script_path%/}/"
    escaped_base=$(printf '%s' "$base_path" | sed 's/[&|\\]/\\&/g')
    embedded_url_js=$(printf '%s\n' "$embedded_url" | json_escape)
    password_js=$(printf '%s\n' "$password" | json_escape)
    while IFS= read -r line || [ -n "$line" ]; do
        line=$(printf '%s' "$line" | sed "s|<base href=\"[^\"]*\">|<base href=\"${escaped_base}\">|")
        if [[ "$line" == *'<script src="flutter_bootstrap.js"'* ]]; then
            printf '%s\n' '  <script>'
            printf '%s\n' '    (() => {'
            printf '      const url = "%s";\n' "$embedded_url_js"
            printf '      const password = "%s";\n' "$password_js"
            printf '%s\n' '      const sessions = JSON.stringify([{ label: "QuicProxy", url, password }]);'
            printf '%s\n' '      localStorage.setItem("flutter.web_server_sessions", JSON.stringify(sessions));'
            printf '%s\n' '      localStorage.setItem("flutter.web_last_server_url", JSON.stringify(url));'
            printf '%s\n' '    })();'
            printf '%s\n' '  </script>'
        fi
        printf '%s\n' "$line"
    done <"$target"
else
    cat "$target"
fi
