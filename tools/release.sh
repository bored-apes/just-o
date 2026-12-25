#!/bin/sh
# Prepares a release: sets the version, runs the tests, commits and tags. Pushing is left to you.
#   tools/release.sh 1.0.1
set -eu
cd "$(dirname "$0")/.."
fail() { echo "release: $1" >&2; exit 1; }

version=${1:-}
echo "$version" | grep -Eq '^[0-9]+\.[0-9]+\.[0-9]+$' || fail "give a version like 1.0.1"
[ -z "$(git status --porcelain)" ] || fail "commit your changes first"
[ "$(git branch --show-current)" = main ] || fail "switch to main first"
git rev-parse -q --verify "refs/tags/v$version" >/dev/null && fail "v$version already exists"
grep -q "^## $version\$" CHANGELOG.md || fail "add a '## $version' section to CHANGELOG.md and commit it"

echo "$version" > VERSION
sed -i '' "s/^  \"version\": \".*\"/  \"version\": \"$version\"/" package.json
python3 -m unittest discover tests
git add VERSION package.json
git diff --cached --quiet || git commit -m "release: $version"
git tag -a "v$version" -m "justopen $version"
echo
echo "Ready. To publish it everywhere:"
echo "  git push origin main v$version"
