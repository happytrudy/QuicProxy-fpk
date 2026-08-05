#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
OUT=${OUTPUT_DIR:-"$ROOT_DIR/dist"}
VERSION=${VERSION:-$(sed -n 's/^version=//p' "$ROOT_DIR/manifest" | head -n1)}
VERSION=${VERSION#v}
CORE_VERSION=${QUICPROXY_VERSION:-$VERSION}
TAG=${QUICPROXY_TAG:-v$CORE_VERSION}
REPO=${QUICPROXY_REPOSITORY:-RealBikiniBottom/QuicProxy}
NAME="QuicProxy-fpk-${VERSION}-x86.fpk"
TMP=$(mktemp -d)
STAGE=$(mktemp -d)
SRC="$TMP/source"
trap 'rm -rf "$TMP" "$STAGE"' EXIT

BIN="$TMP/quicproxy"
if [ -n "${QUICPROXY_BINARY_PATH:-}" ]; then
    cp "$QUICPROXY_BINARY_PATH" "$BIN"
else
    curl --fail --location --retry 3 --silent --show-error \
        "https://github.com/$REPO/releases/download/$TAG/quicproxy-core-linux-x64.tar.gz" \
        -o "$TMP/core.tar.gz"
    mkdir -p "$TMP/archive"
    tar -xzf "$TMP/core.tar.gz" -C "$TMP/archive"
    found=$(find "$TMP/archive" -type f -name quicproxy -print -quit)
    [ -n "$found" ] || { echo 'QuicProxy binary not found in release archive' >&2; exit 1; }
    cp "$found" "$BIN"
fi

WEB_SOURCE=${QUICPROXY_WEB_DIR:-}
if [ -z "$WEB_SOURCE" ] && [ -f /opt/quicproxy/web/index.html ]; then
    WEB_SOURCE=/opt/quicproxy/web
fi
if [ -z "$WEB_SOURCE" ]; then
    curl --fail --location --retry 3 --silent --show-error \
        "https://github.com/$REPO/releases/download/$TAG/QuicProxy-Web-Full.zip" \
        -o "$TMP/web.zip"
    mkdir -p "$TMP/web"
    unzip -q "$TMP/web.zip" -d "$TMP/web"
    WEB_SOURCE="$TMP/web"
fi
[ -f "$WEB_SOURCE/index.html" ] || { echo "Web UI index.html not found: $WEB_SOURCE" >&2; exit 1; }

mkdir -p "$ROOT_DIR/app/bin"
install -m0755 "$BIN" "$ROOT_DIR/app/bin/quicproxy"
rm -rf "$ROOT_DIR/app/www" "$ROOT_DIR/app/www.tmp"
mkdir -p "$ROOT_DIR/app/www.tmp"
cp -a "$WEB_SOURCE/." "$ROOT_DIR/app/www.tmp/"
# The fnOS desktop entry mounts the same files below a CGI path. A relative
# Flutter base keeps assets working there and when served directly on :8080.
sed -i 's#<base href="/">#<base href="./">#' "$ROOT_DIR/app/www.tmp/index.html"
mv "$ROOT_DIR/app/www.tmp" "$ROOT_DIR/app/www"

chmod +x "$ROOT_DIR"/cmd/* "$ROOT_DIR"/scripts/*.sh
"$ROOT_DIR/scripts/verify.sh"

FNPACK=${FNPACK:-$(command -v fnpack || true)}
[ -x "$FNPACK" ] || { echo 'Set FNPACK=/path/to/fnpack' >&2; exit 1; }
mkdir -p "$SRC" "$OUT"
cp -a "$ROOT_DIR/." "$SRC/"
rm -rf "$SRC/dist" "$SRC/.git"
sed -i "s/^version=.*/version=$VERSION/" "$SRC/manifest"

(cd "$STAGE" && "$FNPACK" build --directory "$SRC")
pkg=$(find "$STAGE" -maxdepth 1 -type f -name '*.fpk' -print -quit)
[ -n "$pkg" ] || { echo 'fnpack did not produce an FPK' >&2; exit 1; }
install -m0644 "$pkg" "$OUT/$NAME"
echo "Built: $OUT/$NAME"
