#!/bin/sh
# Builds dist/justopen-<version>.tar.gz, the file Homebrew downloads.
set -eu
cd "$(dirname "$0")/.."
version=$(cat VERSION)
mkdir -p dist
git archive --format=tar --prefix="justopen-$version/" HEAD bin lib shell plugins themes VERSION CHANGELOG.md LICENSE README.md |
  gzip -n9 > "dist/justopen-$version.tar.gz"
echo "dist/justopen-$version.tar.gz"
