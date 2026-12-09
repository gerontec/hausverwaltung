#!/bin/bash
# Build step (run on the dell): fetch swagger-ui-dist from npm and copy the files served by /api/docs/.
# Usage: tools/build_swagger.sh [version]   (default: latest 5.x); target public/assets/swagger (not in git)
set -euo pipefail
VER=${1:-5}
W=~/build/swagger-hv
D="$(dirname "$(readlink -f "$0")")/../public/assets/swagger"
mkdir -p "$W" "$D" && cd "$W" && rm -rf package swagger-ui-dist-*.tgz
npm pack "swagger-ui-dist@$VER" --silent >/dev/null
tar xzf swagger-ui-dist-*.tgz
cp package/swagger-ui.css package/swagger-ui-bundle.js "$D/"
cp package/LICENSE "$D/LICENSE-swagger-ui.txt"
grep '"version"' package/package.json
