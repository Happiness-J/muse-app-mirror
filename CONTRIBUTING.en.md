# Contributing

[中文](CONTRIBUTING.md)

This repository mirrors official packages unchanged. Contribute scripts, docs, and tests. Do not commit installers.

## Reporting issues

Use a GitHub Issue and pick the matching template.

- Install or download failure: choose **Bug report**. Include the version, Windows version, architecture, exit code, the error text, and what happened if the Store page would not open. Do not paste tokens, paths, or passwords.
- A feature or platform idea: choose **Feature request**. Say which use it solves. For macOS, record only checked public sources, and do not write a guess as if it were already supported.
- The workflow opens **Mirror workflow failed** for itself. Maintainers handle that. Do not open another issue with the same title for the same failure.

Report security issues by email to `security@github.com`, as [SECURITY.md](SECURITY.md) says, and put `Happiness-J/muse-app-mirror` in the subject. Private vulnerability reporting is off. Do not open a public Issue. Do not attach exploit steps, tokens, paths, or private data.

## Sending changes

1. Branch from the latest `main`.
2. Keep the change inside the problem. One change, one Pull Request. Land it on `main` through a Pull Request. Do not push straight to `main`.
3. Open the PR with the repository's PR template. Say what changed and how you checked it, and confirm you did not rewrite, repack, or bypass an official package. Do not change or republish assets on an already published Release.
   Do not put a GitHub closing keyword immediately before `#` and an issue number in the PR body or the commit message. `close`, `closes`, `closed`, `fix`, `fixes`, `fixed`, `resolve`, `resolves`, and `resolved` followed by `#number` mark that issue done when merged into the default branch. Only the matching success step may close a workflow-opened **Mirror workflow failed** or **Mirror schedule was absent** issue. When you need to mention a number, write it as plain text, for example "number 273".
4. If you change the download page, a README banner, or another public page, attach screenshots on the PR: at least one about 1440 wide for a desktop, and at least one about 390 wide for a phone, and look at both light and dark. Screenshots must not show an account, an address, a token, or anything from inside a signed-in Muse. If you only change scripts, tests, or docs that are not public pages, say that no public page needs a screenshot.
5. Changing `.github/workflows/` cannot be pushed with the current `gh` token. It has `gist`, `read:org`, and `repo`, and not `workflow`, so an HTTPS push is rejected. Do not refresh an authorization or start a new device login just to push a workflow. Leave the branch local until a maintainer adds the `workflow` scope.
6. Wait until CI `test`, `test-arm64`, and `test-linux` pass before merging. A branch that only changes docs, scripts, or tests, and does not touch workflow files, can be pushed normally.

## Local tests

Python 3.12 or newer. Unit tests and the probe use the standard library only. To run a full local mirror and write `release-manifest.json`, first run `python3 -m pip install -r requirements.txt` (`jsonschema==4.26.0`).

```bash
python3 -m unittest discover -s tests -v
```

If you change `scripts/install-windows.ps1` or `scripts/prove-arm64-checksums.ps1`, check the syntax in PowerShell 7. CI `test` and `test-arm64` parse both scripts:

```powershell
$errors = $null
foreach ($script in @('scripts/install-windows.ps1', 'scripts/prove-arm64-checksums.ps1')) {
  [System.Management.Automation.Language.Parser]::ParseFile($script, [ref]$null, [ref]$errors)
  $errors
}
```

If you change `scripts/store-link`, also build it with the .NET 10 SDK:

```bash
dotnet build scripts/store-link/StoreLink.csproj -c Release
```

Do not download a Muse installer just to run tests. The probe script calls Microsoft's public endpoints, and that step is not required for the unit tests.

## Safety

This repository only mirrors official installers unchanged. Do not send a change that rewrites, repacks, or bypasses a signature, an account, a region, licensing, or organization policy.

To report a security issue, email `security@github.com` as [SECURITY.md](SECURITY.md) describes. Private vulnerability reporting is off. Do not open a public Issue or Pull Request. Do not attach exploit steps, tokens, keys, cookies, passwords, private keys, local paths, or personal addresses. Problems in the installer itself belong with the publisher, not this mirror. Workflow failures still go through **Mirror workflow failed**. Do not open another issue with that title.

Workflow files cannot be pushed right now: the maintainer's `gh` token does not have the `workflow` scope. That is not a reason to use another account or to bypass a GitHub check. A change that does not include `.github/workflows/` is not under this limit.

## Privacy

None of this may enter Git, an Issue, a PR, or docs:

- Virtual-machine accounts, passwords, WinRM addresses, and personal addresses
- GitHub tokens, SSH private keys, cookies, email addresses, and phone numbers
- After Muse is installed: signed-in identity, chats, files, or personal information in a screenshot

Search your own added diff before you commit. `dist/`, `probe.json`, and installers are already in `.gitignore`. Do not force them in. `probe.json` is only that probe's local output. Its version goes stale and is not the current Release. Copyright in the upstream installers stays with the rightsholder. This repository's MIT License does not cover those binaries.

The full disclaimer is [DISCLAIMER.md](DISCLAIMER.md). Do not edit that text.
