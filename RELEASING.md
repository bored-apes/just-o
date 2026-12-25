# Releasing

## Once, before the first release

1. **Repository name.** GitHub → Settings → rename the repository to `justopen`, then:
   `git remote set-url origin https://github.com/bored-apes/justopen.git`
2. **Website.** GitHub → Settings → Pages → Source: **GitHub Actions**. Then Actions → website → Run workflow.
3. **Private reports.** GitHub → Settings → Advanced Security → turn on private vulnerability reporting.
4. **npm, first time by hand.** `npm login`, then `npm publish --access public`.
   The name is `justopen` everywhere: npm refused the first one, `just-o`, as too similar to `justo`.
5. **npm, from then on.** npmjs.com → justopen → Settings → Trusted Publisher → GitHub Actions:
   owner `bored-apes`, repository `justopen`, workflow `release.yml`, and allow `npm publish`.
   A new trusted publisher expires unless it is used within 2 days, so set it up just before your next release.

Homebrew needs no account: the formula lives in this repository and the release writes it.

## Every release

1. Add a `## 1.0.1` section to `CHANGELOG.md` and commit.
2. `tools/release.sh 1.0.1`
3. `git push origin main v1.0.1`

The `release` workflow tests it, then publishes the GitHub release, the Homebrew formula and the npm package.
