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
# Der Konfigurationsordner gehört root; deshalb wird über den Container geschrieben.
docker exec "$CONTAINER" mkdir -p /config/custom_components
docker exec "$CONTAINER" rm -rf "$ZIEL"
docker cp "$TMP/repo/custom_components/car_cost_pilot" "$CONTAINER:$ZIEL"
docker restart "$CONTAINER"
echo "Integration $TAG installiert, Home Assistant startet neu."
