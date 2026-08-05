#!/usr/bin/env bash
set -euo pipefail
ROOT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")/.."&&pwd);BINARY="$ROOT_DIR/app/bin/quicproxy"
for p in manifest ICON.PNG ICON_256.PNG config/privilege config/resource cmd/main app/default-config.json app/ui/config app/ui/index.cgi app/www/index.html;do [ -e "$ROOT_DIR/$p" ]||{ echo "Missing $p" >&2;exit 1;};done
[ -d "$ROOT_DIR/app/www" ] || { echo 'Missing Web UI directory' >&2; exit 1; }
[ -x "$BINARY" ]||{ echo 'Missing QuicProxy binary' >&2;exit 1;};info=$(file -b "$BINARY");case "$info" in *ELF*64-bit*x86-64*) ;;*)echo "$info" >&2;exit 1;;esac
for f in "$ROOT_DIR"/cmd/* "$ROOT_DIR"/scripts/*.sh;do bash -n "$f";done;bash -n "$ROOT_DIR/app/ui/index.cgi";node -e 'for(const p of process.argv.slice(1))JSON.parse(require("fs").readFileSync(p));' "$ROOT_DIR/config/privilege" "$ROOT_DIR/config/resource" "$ROOT_DIR/app/ui/config" "$ROOT_DIR/wizard/install" "$ROOT_DIR/wizard/config";"$BINARY" --help >/dev/null;echo 'Verification passed.'
