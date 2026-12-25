#!/bin/sh
# Prints the Homebrew formula for a release.  tools/formula.sh <version> <sha256> [url]
set -eu
version=$1 sha=$2
url=${3:-https://github.com/bored-apes/justopen/releases/download/v$version/justopen-$version.tar.gz}
cat <<EOF
class Justopen < Formula
  desc "Type o and a few letters to open anything on your Mac"
  homepage "https://bored-apes.github.io/justopen/"
  url "$url"
  version "$version"
  sha256 "$sha"
  license "MIT"

  depends_on :macos

  def install
    libexec.install "bin", "lib", "shell", "plugins", "themes", "VERSION", "CHANGELOG.md"
    bin.install_symlink libexec/"bin/o"
    bin.install_symlink libexec/"bin/o" => "justopen"
  end

  def caveats
    <<~EOS
      One last step connects it to your terminal:
        o setup
    EOS
  end

  test do
    assert_match version.to_s, shell_output("#{bin}/o version")
    assert_equal "84", shell_output("#{bin}/o calc '12*(3+4)'").strip
  end
end
EOF
