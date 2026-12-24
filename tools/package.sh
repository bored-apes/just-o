#!/bin/sh
# Builds dist/just-o-<version>.tar.gz, the file Homebrew downloads.
set -eu
cd "$(dirname "$0")/.."
version=$(cat VERSION)
mkdir -p dist
git archive --format=tar --prefix="just-o-$version/" HEAD bin lib shell plugins themes VERSION CHANGELOG.md LICENSE README.md |
  gzip -n9 > "dist/just-o-$version.tar.gz"
echo "dist/just-o-$version.tar.gz"
