class Justopen < Formula
  desc "Type o and a few letters to open anything on your Mac"
  homepage "https://bored-apes.github.io/justopen/"
  url "https://github.com/bored-apes/justopen/releases/download/v1.1.0/justopen-1.1.0.tar.gz"
  version "1.1.0"
  sha256 "9debf47dcee018da3ddbb999978fd615c2847a7eab5160c4fd214c34a68378de"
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
