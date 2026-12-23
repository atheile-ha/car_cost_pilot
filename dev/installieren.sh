#!/usr/bin/env bash
# Installiert die Integration aus einem Tag des eigenen Repositorys in die Testinstanz.
# Aufruf (in Ubuntu/WSL2): REPO_URL=<URL> bash dev/installieren.sh <AP-Tag>
set -euo pipefail
: "${REPO_URL:?Umgebungsvariable REPO_URL auf die URL des eigenen Repositorys setzen}"
TAG="${1:?Aufruf: dev/installieren.sh <AP-Tag>}"
CONTAINER="ha-test"
ZIEL="/config/custom_components/car_cost_pilot"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
git clone --quiet --depth 1 --branch "$TAG" "$REPO_URL" "$TMP/repo"
NEU="$TMP/repo/custom_components/car_cost_pilot"
version() {
  sed -n 's/.*"version"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' "$1/manifest.json"
}
VERSION="$(version "$NEU")"
COMMIT="$(git -C "$TMP/repo" rev-parse --short HEAD)"
# Der Konfigurationsordner gehört root; deshalb wird über den Container geschrieben.
# Erster Zugriff: Ohne laufenden Container bricht das Skript hier ab.
docker exec "$CONTAINER" mkdir -p /config/custom_components
# Gleiche Version mit anderem Inhalt: Der Stand lässt sich nicht an der Version erkennen.
GLEICHE_VERSION=""
if docker exec "$CONTAINER" test -f "$ZIEL/manifest.json"; then
  docker cp "$CONTAINER:$ZIEL" "$TMP/alt"
  if [ "$(version "$TMP/alt")" = "$VERSION" ] &&
    ! diff -rq -x __pycache__ "$TMP/alt" "$NEU" >/dev/null; then
    GLEICHE_VERSION="ja"
  fi
fi
docker exec "$CONTAINER" rm -rf "$ZIEL"
docker cp "$NEU" "$CONTAINER:$ZIEL"
docker restart "$CONTAINER"
echo "Integration $TAG installiert, Home Assistant startet neu."
echo "Installierte Version $VERSION, Commit $COMMIT."
if [ -n "$GLEICHE_VERSION" ]; then
  echo "Warnung: Version $VERSION war bereits mit anderem Inhalt installiert." >&2
fi
