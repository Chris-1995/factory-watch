"""GitHub über die gh-Kommandozeile. Kein Token im Code."""

from __future__ import annotations

import json
import subprocess


class GhError(RuntimeError):
    pass


def default_runner(cmd: list[str]):
    return subprocess.run(cmd, capture_output=True, text=True)


class GitHub:
    def __init__(self, repo: str, runner=default_runner):
        self.repo = repo
        self.runner = runner

    def _gh(self, *args: str) -> str:
        proc = self.runner(["gh", *args])
        if proc.returncode != 0:
            raise GhError((proc.stderr or proc.stdout or "gh fehlgeschlagen").strip()[:400])
        return proc.stdout

    def _json(self, *args: str):
        out = self._gh(*args)
        return json.loads(out) if out.strip() else None

    def open_issues(self) -> list[dict]:
        return self._json(
            "issue", "list", "-R", self.repo, "--state", "open", "--limit", "300",
            "--json", "number,title,body,labels,assignees,state,createdAt,updatedAt",
        ) or []

    def issue(self, number: int) -> dict:
        return self._json(
            "issue", "view", str(number), "-R", self.repo,
            "--json", "number,title,body,labels,assignees,state",
        ) or {}

    def sub_issues(self, number: int) -> list[dict]:
        return self._json(
            "api", "--paginate", f"repos/{self.repo}/issues/{number}/sub_issues",
        ) or []

    def add_label(self, number: int, label: str) -> None:
        self._gh("issue", "edit", str(number), "-R", self.repo, "--add-label", label)

    def remove_label(self, number: int, label: str) -> None:
        self._gh("issue", "edit", str(number), "-R", self.repo, "--remove-label", label)

    def comment(self, number: int, body: str) -> None:
        self._gh("issue", "comment", str(number), "-R", self.repo, "--body", body)

    def latest_android_run(self) -> dict | None:
        rows = self._json(
            "run", "list", "-R", self.repo, "--workflow", "android.yml", "--branch", "main",
            "--limit", "1", "--json",
            "databaseId,status,conclusion,headSha,number,createdAt,displayTitle",
        ) or []
        if not rows:
            return None
        run = rows[0]
        if run.get("status") == "completed" and run.get("conclusion") == "success":
            return run
        return None

    def run_detail(self, run_id: int) -> dict:
        return self._json("api", f"repos/{self.repo}/actions/runs/{run_id}") or {}

    def download_artifact(self, run_id: int, artifact: str, dest) -> None:
        proc = self.runner([
            "gh", "run", "download", str(run_id), "-R", self.repo,
            "-n", artifact, "-D", str(dest),
        ])
        if proc.returncode != 0:
            raise GhError((proc.stderr or proc.stdout or "Artefakt-Download fehlgeschlagen").strip()[:400])
