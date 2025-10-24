# FastThink Ops Bootstrap – Setup

This bundle gives you:
- `.ops_context.md` with bot-readable TL;DR and auto-generated snapshot section
- Snapshot updater script
- Pre-commit safety net (PSSA, Pester, secret guard)
- PSScriptAnalyzer settings and sane `.gitattributes`

## Where to put files

From your repo root (e.g., `C:/North_Star_Projects/repos/agent-work`):

```
<repo-root>/
  .ops_context.md
  PSScriptAnalyzerSettings.psd1
  .githooks/
    pre-commit
  scripts/
    ops/
      snapshot-context.ps1
    git/
      pre-commit.ps1
  .gitattributes
```

## Install steps (Windows / PowerShell 7)

1. **Enable Git hooks path** (one-time per repo):
   ```powershell
   git config --local core.hooksPath .githooks
   ```

2. **Install required modules** (user scope is fine):
   ```powershell
   Install-Module PSScriptAnalyzer -Scope CurrentUser -Force
   Install-Module Pester -Scope CurrentUser -Force
   Install-Module Microsoft.PowerShell.SecretManagement -Scope CurrentUser -Force
   ```

3. **Run the snapshot updater**:
   ```powershell
   pwsh -NoLogo -NoProfile -ExecutionPolicy Bypass -File .\scripts\ops\snapshot-context.ps1 -Path .\.ops_context.md
   ```

4. **Commit as normal** – the pre-commit hook blocks secrets, PSSA errors, and failing tests.

## Notes

- The snapshot updater **redacts** likely secrets by regex; still keep `.env` out of git.
- If your Tailnet DNS name differs from `machine.tail2ccb03.ts.net`, edit that token in `.ops_context.md` and `snapshot-context.ps1`.
- For WinRM over HTTPS, add a cert and listener; consider a future runbook to automate it.
