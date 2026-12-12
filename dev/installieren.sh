#!/usr/bin/env bash
# Installiert die Integration aus einem Tag des eigenen Repositorys in die Testinstanz.
# Aufruf (in Ubuntu/WSL2): REPO_URL=<URL> bash dev/installieren.sh <AP-Tag>
set -euo pipefail
: "${REPO_URL:?Umgebungsvariable REPO_URL auf die URL des eigenen Repositorys setzen}"
TAG="${1:?Aufruf: dev/installieren.sh <AP-Tag>}"
KONFIG="${HOME}/ha-test/config"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
git clone --quiet --depth 1 --branch "$TAG" "$REPO_URL" "$TMP/repo"
mkdir -p "$KONFIG/custom_components"
rm -rf "$KONFIG/custom_components/car_cost_pilot"
cp -a "$TMP/repo/custom_components/car_cost_pilot" "$KONFIG/custom_components/car_cost_pilot"
docker restart ha-test
echo "Integration $TAG installiert, Home Assistant startet neu."
