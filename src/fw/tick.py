"""Ein Tick: Läufe überwachen, Queue abarbeiten, deployen, berichten."""

from __future__ import annotations

from datetime import datetime, timezone

from . import deploy as dpl
from .factory import TERMINAL, Factory, Run, is_policy_stop
from .github import GitHub
from .notify import Notifier
from .queue import order
from .readiness import judge, label_names
from .state import State

# Läufe, die keinen aktiven Agenten haben und neu angestoßen werden müssen.
NOT_RUNNING = {"ready", "issue_loaded"}


def _moment(value: str):
    """ISO-Zeit lesen; GitHub schreibt Z, wir schreiben einen Offset."""
    try:
        return datetime.fromisoformat((value or "").replace("Z", "+00:00"))
    except ValueError:
        return None


class Watcher:
    def __init__(
        self,
        cfg,
        gh: GitHub,
        factory: Factory,
        notifier: Notifier,
        state: State,
        now: datetime | None = None,
        dry: bool = False,
        main_head=None,
        play_runner=None,
    ):
        self.cfg = cfg
        self.gh = gh
        self.factory = factory
        self.notifier = notifier
        self.state = state
        self.now = now or datetime.now(timezone.utc).astimezone()
        self.dry = dry
        self.main_head = main_head or (lambda sha: sha)
        self.play_runner = play_runner

    # -- kleine Helfer -------------------------------------------------

    def fresh(self, run: Run) -> bool:
        alter = self.now.timestamp() - run.mtime
        return alter <= self.cfg.stale_hours * 3600

    def started_recently(self, number: int) -> bool:
        stamp = (self.state.get("started") or {}).get(str(number))
        if not stamp:
            return False
        try:
            when = datetime.fromisoformat(stamp)
        except ValueError:
            return False
        return (self.now - when).total_seconds() < 30 * 60

    def has_run(self, number: int, runs: list[Run]) -> bool:
        return self.started_recently(number) or any(
            r.issue_number == number and r.status not in NOT_RUNNING
            for r in runs
        )

    def send(self, text: str) -> None:
        self.notifier.send(text)

    # -- die Schritte --------------------------------------------------

    def watch_runs(self, runs: list[Run], summary: dict) -> None:
        retried = self.state.data.setdefault("retried", {})
        merged_new: list[str] = []
        blocked_new: list[str] = []
        old_blocked: list[str] = []
        retry_done: tuple[str, str] | None = None
        merges_left = self.cfg.max_merges_per_tick
        for run in runs:
            number = run.issue_number or "?"
            if run.status == "merged":
                if self.fresh(run):
                    if self.state.once(f"merged:{run.name}"):
                        merged_new.append(f"#{number}")
                        self.state.set("dirty_since_deploy", True)
                else:
                    # Alte Merges nicht mehr melden; nur als erledigt merken.
                    self.state.once(f"merged:{run.name}")
            elif run.status == "needs_human":
                policy = is_policy_stop(run)
                if policy:
                    # Größe ist kein Halt für den Wächter: approved, CI grün, Gate grün.
                    if merges_left > 0 and self.state.once(f"merge:{run.name}"):
                        self.factory.act("merge", run.name, self.dry)
                        summary["merge_started"].append(number)
                        merges_left -= 1
                elif not self.fresh(run):
                    # Alte Läufe werden nicht automatisch geweckt, nur gesammelt gemeldet.
                    old_blocked.append(f"#{number}")
                elif retried.get(run.name, 0) < 1 and retry_done is None:
                    # A stop with a failed node is retried; any other stop continues
                    # from the plan that fits its reason (`resume` does nothing here).
                    verb = "retry" if run.failed_node else "continue"
                    self.factory.act(verb, run.name, self.dry)
                    retried[run.name] = 1
                    retry_done = (str(number), verb)
                elif self.state.once(f"blocked:{run.name}"):
                    blocked_new.append(f"#{number} {run.reason or 'Entscheidung nötig'}")
                    summary["blocked"].append(number)
            elif run.status == "failed":
                # A failed run is retried once from its failed node; if it fails again
                # it is reported and waits for a human.
                if not self.fresh(run):
                    old_blocked.append(f"#{number}")
                elif retried.get(run.name, 0) < 1 and retry_done is None:
                    self.factory.act("retry", run.name, self.dry)
                    retried[run.name] = 1
                    retry_done = (str(number), "retry")
                elif self.state.once(f"blocked:{run.name}"):
                    blocked_new.append(f"#{number} {run.reason or 'Lauf fehlgeschlagen'}")
                    summary["blocked"].append(number)
            elif run.status == "checks_passed":
                if self.state.once(f"merge:{run.name}"):
                    self.factory.act("merge", run.name, self.dry)
                    summary["merge_started"].append(number)
            elif run.status not in TERMINAL and not self.fresh(run):
                # A run the server restart or a crash left behind: resume from the
                # checkpoint. If it is still stale next time, it is reported instead.
                if self.state.once(f"stale:{run.name}"):
                    self.factory.act("resume", run.name, self.dry)
                    summary["stale"].append(run.name)
                else:
                    old_blocked.append(f"#{number}")

        if merged_new:
            summary["merged"] = merged_new
        if retry_done:
            number, verb = retry_done
            summary["retried"].append(retry_done)
        self.state.set("blocked_old", sorted(set(old_blocked)))

    def start_next(self, issues: list[dict], runs: list[Run], open_numbers: set[int], summary: dict) -> None:
        in_flight = [
            r for r in runs
            if r.status not in TERMINAL and r.status not in NOT_RUNNING and self.fresh(r)
        ]
        if in_flight:
            self.state.set("idle", "")
            return
        kandidaten = [
            issue for issue in issues
            if judge(issue, open_numbers, has_run=self.has_run(int(issue["number"]), runs)).pickable
        ]
        geordnet = order(kandidaten)
        if not geordnet:
            if self.state.get("idle") != "queue-leer":
                self.send("Queue leer: kein pickbares Issue, kein Lauf aktiv. Ich warte.")
                self.state.set("idle", "queue-leer")
                summary["idle"] = "queue-leer"
            return
        self.state.set("idle", "")
        for issue in geordnet[: self.cfg.max_starts_per_tick]:
            number = int(issue["number"])
            url = f"https://github.com/{self.cfg.repo}/issues/{number}"
            self.factory.start(url, self.dry)
            self.state.data.setdefault("started", {})[str(number)] = self.now.isoformat()
            summary["started"].append(number)

    def deploy(self, issues: list[dict], runs: list[Run], open_numbers: set[int], summary: dict) -> None:
        subs = self.gh.sub_issues(self.cfg.map_issue)
        body = self.gh.issue(self.cfg.map_issue).get("body") or ""
        queue = dpl.build_queue_numbers(body)
        komplett, _warum = dpl.group_complete(subs, queue, open_numbers)
        if not komplett:
            if subs or queue:
                # Die Map ist bekannt und nicht fertig: kein Rückfall.
                return
            in_flight = [
                r for r in runs
                if r.status not in TERMINAL and r.status not in NOT_RUNNING and self.fresh(r)
            ]
            pickbar = any(
                judge(i, open_numbers, has_run=self.has_run(int(i["number"]), runs)).pickable
                for i in issues
            )
            if in_flight or pickbar or not self.state.get("dirty_since_deploy"):
                return

        run_info = self.gh.latest_android_run()
        if not run_info:
            return
        sha = run_info.get("headSha") or ""
        if not sha or self.state.get("deployed_sha") == sha:
            return
        # Nichts deployen, was vor der Installation schon da war: der Versionscode
        # könnte in der Play Console längst verbraucht sein.
        angelegt = run_info.get("createdAt") or ""
        a, b = _moment(angelegt), _moment(self.state.get("installed_at", ""))
        if a and b and a < b:
            return
        head = self.main_head(sha)
        if head and head != sha:
            return

        detail = self.gh.run_detail(int(run_info["databaseId"]))
        code = dpl.version_code(int(run_info.get("number") or 0), int(detail.get("run_attempt") or 1))
        ziel = dpl.aab_path(self.cfg.path("aab_dir"), code, sha)
        aab = dpl.find_aab(ziel)
        if aab is None:
            if self.dry:
                return
            ziel.mkdir(parents=True, exist_ok=True)
            self.gh.download_artifact(int(run_info["databaseId"]), self.cfg.artifact, ziel)
            aab = dpl.find_aab(ziel)
        if aab is None:
            self.send(f"Deploy {code}: kein AAB im Artefakt gefunden ({ziel}).")
            return

        cmd = dpl.play_command(self.cfg.play_release, aab)
        if self.dry or self.play_runner is None:
            summary["deployed"] = f"[dry] {code}"
            return
        proc = self.play_runner(cmd)
        out = f"{proc.stdout or ''}{proc.stderr or ''}"
        link = dpl.link_from_output(out)
        if proc.returncode != 0:
            self.send(f"Deploy {code} fehlgeschlagen: {out.strip()[-300:]}")
            summary["deploy_failed"] = code
            return
        self.send(f"Neue App-Version {code} im internen Test: {link or 'Link in der Play Console'}")
        self.state.set("deployed_sha", sha)
        self.state.set("dirty_since_deploy", False)
        summary["deployed"] = code

    def digest(self, issues: list[dict], runs: list[Run], open_numbers: set[int], summary: dict) -> None:
        if self.now.hour < self.cfg.digest_hour:
            return
        tag = self.now.date().isoformat()
        if self.state.get("digest_date") == tag:
            return
        zeilen = []
        for issue in issues:
            number = int(issue["number"])
            verdict = judge(issue, open_numbers, has_run=self.has_run(number, runs))
            labels = label_names(issue)
            if verdict.pickable:
                if self.cfg.label_not_ready in labels and not self.dry:
                    self.gh.remove_label(number, self.cfg.label_not_ready)
                continue
            if verdict.reason in {"hat schon einen Lauf", "geschlossen"}:
                continue
            zeilen.append(f"#{number} {issue.get('title', '')}: {verdict.reason}")
            if self.cfg.label_not_ready not in labels and not self.dry:
                self.gh.add_label(number, self.cfg.label_not_ready)
        if zeilen:
            mehr = "" if len(zeilen) <= 20 else f"\n… {len(zeilen) - 20} weitere"
            teile = [f"Nicht pickbar heute ({len(zeilen)}):\n" + "\n".join(zeilen[:20]) + mehr]
        else:
            teile = []
        alt = self.state.get("blocked_old") or []
        if alt:
            mehr = "" if len(alt) <= 20 else " …"
            teile.append(f"Läufe warten auf dich ({len(alt)}): " + ", ".join(alt[:20]) + mehr)
        if teile:
            self.send("\n\n".join(teile))
            summary["digest"] = len(zeilen)
        self.state.set("digest_date", tag)

    def tick(self) -> dict:
        if self.state.get("installed_at") is None:
            self.state.set("installed_at", self.now.isoformat())
        summary = {
            "started": [], "merged": [], "merge_started": [], "blocked": [],
            "retried": [], "stale": [], "deployed": "", "deploy_failed": "", "digest": "",
            "idle": "", "check": "",
        }
        check = self.factory.check(self.dry)
        if check:
            summary["check"] = check.splitlines()
        issues = self.gh.open_issues()
        open_numbers = {int(i["number"]) for i in issues}
        runs = self.factory.runs()
        self.watch_runs(runs, summary)
        self.start_next(issues, runs, open_numbers, summary)
        self.deploy(issues, runs, open_numbers, summary)
        self.digest(issues, runs, open_numbers, summary)
        if not self.dry:
            self.state.save()
        return summary
