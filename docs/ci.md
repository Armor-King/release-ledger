# GitHub Checks adapter

In a trusted workflow with checks write permission, GH_TOKEN supplied by the runner, and a validated decision artifact for that SHA, run

```sh
python github_check.py "$GITHUB_REPOSITORY" "$GITHUB_SHA" decision.json
```

The GitHub CLI creates a completed check. Only ALLOW succeeds. Use an always-running reporting step and make the original gate job required so a missing artifact cannot accidentally pass. Never grant write credentials to untrusted pull request code. The installed example workflow uses read-only permissions. Check creation requires a GitHub App token with the appropriate permission and is optional.
