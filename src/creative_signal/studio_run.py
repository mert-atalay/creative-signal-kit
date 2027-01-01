"""Coordinator-independent operation loop. No daemon or provider is started at import."""

from pathlib import Path
import time
from . import (
    adviser,
    advice_run,
    creative_pair,
    opening,
    evidence_context,
    fact_store,
    studio_cloud,
    studio_read,
    advice_store,
    agent_advice,
    run_trace,
    settlement,
)
from .operations import (
    Ledger,
    now,
    digest,
    decode,
    ordinary,
    require,
    output,
    private,
)


def capabilities(workspace):
    configured = (workspace / ".signal").exists()
    ledger = Ledger(workspace) if configured else None
    p = ledger.profile if configured else {}
    vertex = adviser.cloud_state(ledger)
    path = workspace / "workspace.json"
    preference = (
        decode(path.read_bytes()).get("review_level", "easy")
        if ordinary(path)
        else "easy"
    )
    require(
        preference in ("easy", "advanced", "agentic"),
        "Choose a supported review level.",
    )
    from .hermes_bridge import available

    return dict(
        network=False,
        saved=False,
        local="available",
        initialized=configured,
        preference=preference,
        vertex=vertex,
        guide="docs/always-on.md" if preference == "agentic" else "docs/levels.md",
        warehouse="temporary_query" if p.get("dataset") else "local",
        hermes="configured" if available() else "optional_not_configured",
        adviser=adviser.readiness(ledger, vertex),
        supported=[
            "two PNGs and copy.csv",
            "separate opening and whole-ad analysis",
            "scoped local memory",
            "optional second opinion",
            "private draft",
        ],
        unavailable=[
            "platform activation",
            "automatic offer approval",
            "customer sharing",
            "video in the two-picture path",
        ],
        notice="Configuration does not verify access. Preview the selected inputs before dispatch.",
    )


def snapshot(log, plan, *, as_of=None):
    s = plan["scope"]
    return evidence_context.resolve_context(
        log.workspace,
        location=s["location"],
        objective=s["objective"],
        metric=s["metric"],
        assignment=plan["assignment"],
        as_of=as_of,
    )


def forms(job, prior):
    if prior:
        return dict(
            assessment=job,
            stage="full",
            instructions="Now inspect the full ad and supply assessment.write with its code.",
        )
    return dict(
        opening=opening.plan(job),
        stage="opening",
        instructions="Read only the two pictures. Submit opening.write with its code to unlock the copy.",
    )


def _facts(snapshot):
    snapshot = evidence_context.facts(snapshot)
    # Keep timestamps on each view. A daily lookup can change its context ID
    # while all observed, corrected, approved and excluded facts remain identical.
    return {
        k: v
        for k, v in snapshot.items()
        if k not in ("context_id", "scope", "snapshot")
    } | {"scope": {k: v for k, v in snapshot.get("scope", {}).items() if k != "as_of"}}


OTHER_KIT = (
    "The kit changed after you approved this review, so it doesn’t run. Nothing was sent"
    " by the new version. Preview it again under a new name."
)


def current(log, run):
    """Revalidate rights before showing either a checkpoint or a final result."""
    status = log.status(run)
    row = log.record(run)
    plan = decode(row["plan"])
    state = row["state"]
    status.update(network=False, saved=False, trace=run_trace.steps(log, run))
    if status["trace"] is None:
        status["trace_note"] = (
            "A saved receipt of this job can’t be read, so its steps and costs aren’t"
            " listed. Check it before you pay for more."
        )
    if state == "queued" and plan.get("recipe") != studio_read.recipe():
        status.update(may_resume=False, reason=OTHER_KIT)
    if state in ("cancelled", "stale", "queued"):
        return status
    try:
        if state == "awaiting_reading":
            studio_read.past_vectors(log, plan)
            job, _ = studio_read.scope_view(log, plan)
            status.update(forms(job, row["result"]))
            return status
        if state == "completed":
            require(
                row["result"] and digest(row["result"].encode()) == row["artifact"],
                "Missing receipt.",
            )
            result = decode(row["result"])
            seal = row["artifact"]
        else:
            result = log.core(run)
            if not result:
                fact_store.verify(log, run)
                return status
            seal = digest(result)
        studio_read.past_vectors(log, plan, historical=True)
        studio_read.scope_view(log, plan, historical=True)
        if state != "completed" and plan.get("recipe") != studio_read.recipe():
            status.update(
                manual_resume=False,
                may_resume=False,
                reason="The execution version changed. Keep the saved analysis and use the original worker for pending work.",
            )
        current_contract = studio_read.compatible(plan)
        result.pop("vectors", None)
        previous = result["memory"]
        fresh = snapshot(log, plan)
        # The old memory field stays a current-only alias for existing consumers.
        result.update(
            review_time_memory=previous,
            current_memory=fresh,
            memory=fresh,
            history_changed=_facts(fresh) != _facts(previous),
        )
        if result["history_changed"]:
            result["draft"]["prior"] = (
                "Check the latest evidence before using this suggestion."
            )
        if not current_contract:
            result["draft"] = dict(
                status="historical",
                approved=False,
                action="Review the original ads under the current rules.",
                keep="The old reading is shown only for reference.",
            )
            result["diversity"]["next"] = result["draft"]["action"]
            result["diversity"]["duplicate_alert"] = None
        result["assistant"] = None
        if current_contract:
            result["assistant"] = advice_store.selection(
                log, row, result["diversity"], plan
            )
        # A review from before the advice step had its own record carries it inside.
        proposal = result.pop("coordinator", None) or advice_run.answer(log, run)
        result["coordinator"] = None
        if proposal and current_contract:
            wording = agent_advice.display(
                result["diversity"],
                proposal,
                binding=advice_store.identity(run, plan),
                testing=plan["testing"],
            )
            if wording:
                result["coordinator"] = {
                    k: proposal[k]
                    for k in ("reader", "authority", "action", "focus", "code")
                    if k in proposal
                }
                result["coordinator"]["suggestion"] = wording
        # Avoid racing a revocation or a newly completed run during the projection.
        with log.tx() as db:
            latest = log.record(run, db)
            fact_store.verify(log, run, db)
        require(
            latest["state"] == state
            and latest["artifact"] == row["artifact"]
            and latest["digest"] == row["digest"],
            "Review changed.",
        )
        status.update(
            result=result,
            receipt=seal,
            core_ready=True,
            current_contract=current_contract,
            advisory_status=_advice_state(plan, status, result),
            receipt_basis="original saved review"
            if state == "completed"
            else "saved core before advice",
            projection_digest=digest(result),
        )
    except (OSError, ValueError, TypeError, KeyError):
        status.update(
            state="stale",
            manual_resume=False,
            may_resume=False,
            reason="Recheck these sources and their permissions before reuse.",
        )
    return status


def _advice_state(plan, status, result):
    """One word for the optional suggestion. It never says anything about the main review."""
    if not plan["hermes"]:
        return "not_requested"
    if result["coordinator"]:
        return "attached"
    kept = status.get("advice", {}).get("state", "unavailable")
    return "unavailable" if kept == "attached" else kept


def _sources(log, run, plan):
    """The same check before the review, before the advice and before every request."""
    fact_store.verify(log, run)
    studio_read.past_vectors(log, plan)
    return studio_read.scope_view(log, plan)


def _still_permitted(log, run, plan):
    try:
        studio_cloud.scope(log.profile)
        return _sources(log, run, plan)[0]
    except (ValueError, OSError, KeyError, TypeError):
        return None


def _ask(log, run, lease, plan, decision):
    """Returns (state, reason, answer, final). Nothing here can touch the saved main review."""
    refused = (
        "not_permitted",
        "The approval, the sources or the kit changed after the main review. No further request was sent.",
        None,
        False,
    )
    job = _still_permitted(log, run, plan)
    if job is None:
        return refused
    from . import hermes_bridge

    binding, testing = advice_store.identity(run, plan), plan["testing"]
    try:
        form = agent_advice.packet(decision, binding=binding, testing=testing)
        # With a single permitted answer there is nothing to ask, so Hermes isn’t needed.
        if len(form["options"]) > 1:
            here = adviser.installed()
            if here == "present":
                try:
                    adviser.check(log)
                except (ValueError, OSError):
                    here = "unreachable"
            if here != "present":
                return here, adviser.WORDS[here], None, False
        cloud = studio_cloud.Cloud(log, run, lease, lambda: _sources(log, run, plan))
        proposed = hermes_bridge.suggest(
            cloud, plan["request"], decision, job, binding=binding, testing=testing
        )
        require(
            agent_advice.display(decision, proposed, binding=binding, testing=testing),
            "Invalid suggestion.",
        )
    except hermes_bridge.Withheld:
        return (
            "failed",
            "The words that the reader saw in these ads have a link, an address or "
            "something that looks like a key. The kit doesn’t send those, so it asked "
            "for no suggestion. Your own assistant can use harness advice instead.",
            None,
            True,
        )
    except hermes_bridge.Cut:
        return (
            "failed",
            "The answer was empty or cut off. It’s saved, so a repeat would end the same "
            "way. Your own assistant can use harness advice instead.",
            None,
            True,
        )
    except hermes_bridge.Rejected:
        return (
            "failed",
            "Hermes answered outside the permitted choices. The answer isn’t shown or asked for again. "
            "Your own assistant can use harness advice instead.",
            None,
            True,
        )
    except Exception:
        if _still_permitted(log, run, plan) is None:
            return refused
        return (
            "failed",
            "Hermes stopped before it gave a usable answer. Saved replies are used again if you repeat it.",
            None,
            False,
        )
    if _still_permitted(log, run, plan) is None:
        return refused
    return "attached", None, proposed, False


def advise(log, run, permission, *, recover=False):
    """Run only the advice step of a job whose main review is saved."""
    require(permission, "A remote job needs --allow-upload on the worker.")
    if recover and log.status(run).get("advice", {}).get("manual_resume"):
        advice_run.reopen(log, run)
    row = log.record(run)
    plan = decode(row["plan"])
    started = len(log.status(run)["steps"])
    lease = advice_run.claim(log, run)
    if lease:
        try:
            require(
                digest(row["result"].encode()) == row["artifact"], "Missing receipt."
            )
            decision = decode(row["result"])["diversity"]
            state, reason, answer, final = _ask(log, run, lease, plan, decision)
        except (ValueError, TypeError, KeyError):
            state, reason, answer, final = (
                "failed",
                "The saved review couldn’t be read for the advice step.",
                None,
                True,
            )
        advice_run.finish(log, run, lease, state, reason, answer=answer, final=final)
    out = current(log, run)
    out.update(network=len(out["steps"]) > started, saved=bool(lease))
    return out


def process(log, run, permission, *, recover=False):
    row = log.record(run)
    plan = decode(row["plan"])
    if row["state"] == "completed":
        step = log.status(run).get("advice") if recover else None
        if advice_run.due(log, run) or (step and step["manual_resume"]):
            return advise(log, run, permission, recover=recover)
        # Say why the missing part can't be repeated. The review itself is still there.
        require(
            not step or step["state"] in ("attached", "running", "cancelled"),
            "Only the advice is missing and it can’t be repeated. "
            + ((step or {}).get("reason") or "Check harness status."),
        )
    if row["state"] in ("completed", "awaiting_reading", "reconciled"):
        return current(log, run)
    require(
        not plan["advanced"] or permission,
        "A remote job needs --allow-upload on the worker.",
    )
    require(
        not plan["advanced"] or not log.status()["cloud_closed"],
        "Cloud spending is closed.",
    )
    if plan["hermes"] and row["state"] in ("failed", "running") and log.core(run):
        require(
            plan["recipe"] == studio_read.recipe(),
            "The worker version changed. The original analysis is preserved.",
        )
    lease = log.claim(run, recover=recover, observe_busy=True)
    if not lease:
        return current(log, run)

    def before():
        return _sources(log, run, plan)

    try:
        job, rows = before()
    except (ValueError, OSError, KeyError, TypeError):
        if plan["hermes"] and log.core(run):
            log.advance(
                run,
                lease,
                "failed",
                "Check sources and permissions before resuming the original review.",
            )
        else:
            other = plan.get("recipe") != studio_read.recipe()
            log.advance(
                run,
                lease,
                "stale",
                OTHER_KIT if other else "The inputs changed or cannot be verified.",
            )
        raise ValueError("Recheck the source and preview a new revision.") from None
    cloud = studio_cloud.Cloud(log, run, lease, before)
    started = len(log.status(run)["steps"])
    try:
        data = log.core(run) if plan["hermes"] else None
        if not data:
            vectors = other = search = None
            labels = {}
            if plan["advanced"]:
                first, whole, labels, other, vectors = studio_read.automatic(
                    log, plan, job, rows, cloud
                )
                search = studio_read.look_up(log, plan, cloud, vectors)
            elif row["result"]:
                entry = decode(row["result"])
                first = entry["opening"]
                whole = entry["assessment"]
            else:
                log.advance(run, lease, "awaiting_reading")
                return current(log, run)
            from .benefit_cards import identity_guard

            creative_pair.validate(job, whole)
            whole = identity_guard(job, whole)
            evidence = creative_pair.validate(job, whole)
            decision = opening.resolve(
                job,
                first,
                full_message=whole["promise"],
                reader="gemini" if plan["advanced"] else "assistant",
                scope=plan["market"],
                testing=plan["testing"],
            )
            draft = dict(
                action=decision["next"],
                keep="Keep the same market, placement, offer and counting rule for a proposed test.",
                status="proposal",
                approved=False,
                prior="No result or causal explanation inferred from creative evidence.",
            )
            before()
            reviewed = now()
            ctx = snapshot(log, plan, as_of=reviewed[:10])
            data = dict(
                diversity=decision,
                assessment=whole,
                evidence=evidence,
                labels=labels,
                opinion=other,
                search=search,
                coordinator=None,
                reviewed_at=reviewed,
                scope=plan["scope"],
                draft=draft,
                memory=ctx,
                history_changed=False,
                commercial_approval=False,
                design_permission="private review only",
                vectors=vectors,
            )
        # The review is complete here, whatever happens to the advice after it.
        log.advance(
            run,
            lease,
            "completed",
            artifact=digest(data),
            result=data,
            advice=plan["hermes"],
        )
    except Exception as exc:
        try:
            log.advance(
                run,
                lease,
                "failed",
                "Inspect the last step. After correcting a local issue resume this same run. Saved replies are not re-sent.",
            )
        except (ValueError, OSError):
            pass
        raise ValueError(
            f"Job stopped ({type(exc).__name__}). Inspect its status. No automatic retry."
        ) from None
    if plan["hermes"]:
        try:
            advise(log, run, permission)
        except ValueError:
            pass  # Its own record says why. The saved review must still be returned.
    out = current(log, run)
    out.update(network=len(out["steps"]) > started, saved=True)
    return out


def queue(log, permission):
    ready, closed = log.pending()
    for run in ready:
        p = decode(log.record(run)["plan"])
        if p["advanced"] and (not permission or closed):
            continue
        if p["hermes"] and p["recipe"] != studio_read.recipe() and log.core(run):
            continue
        return process(log, run, permission)
    return dict(state="idle", network=False, saved=False)


def execute(a):
    w = Path(a.workspace).absolute()
    cmd = a.operation
    if cmd == "check-hermes":
        return adviser.check(Ledger(w) if (w / ".signal").is_dir() else None)
    if cmd == "capabilities":
        return capabilities(w)
    if cmd == "init":
        s = studio_read.settings(w.resolve())
        require(
            a.project or a.adviser != adviser.HERMES,
            "Hermes advice is part of Advanced. Easy needs no adviser setting.",
        )
        a.adviser = adviser.first_choice(
            a.adviser, decode((w / "workspace.json").read_bytes())
        )
        ledger = Ledger(w, studio_cloud.profile(a, s["workspace"]))
        return dict(created=True, **ledger.status(), **capabilities(w))
    log = Ledger(w)
    if cmd in settlement.COMMANDS:
        return settlement.run(log, a)
    if cmd == "advice":
        return advice_store.respond(log, a, current)
    if cmd == "health":
        from .watcher import health

        return health(log, capabilities(w))
    if cmd == "close-cloud":
        log.close_cloud()
        return dict(log.status(), network=False)
    if cmd == "status":
        if a.run:
            return current(log, a.run)
        view = log.status()
        for row in view["jobs"]:
            if row["state"] in (
                "completed",
                "awaiting_reading",
                "failed",
                "reconcile",
                "reconciled",
            ):
                active = current(log, row["run"])
                row.update(
                    state=active["state"],
                    reason=active["reason"],
                    core_ready=active.get("core_ready", False),
                    manual_resume=active["manual_resume"],
                    may_resume=active["may_resume"],
                )
                if "advisory_status" in active:
                    row["advisory_status"] = active["advisory_status"]
        ready = adviser.readiness(log, adviser.cloud_state(log))
        return dict(view, network=False, adviser=ready)
    if cmd in ("preview", "enqueue"):
        p = studio_read.plan_for(log, a)
        receipt = studio_read.preview(log, p)
        if p["hermes"]:
            # Its state can change before the job runs, so it isn’t part of the approval.
            ready = adviser.readiness(log, adviser.cloud_state(log))
            receipt["advice"].update(state=ready["state"], means=ready["means"])
        if cmd == "preview":
            return receipt
        require(
            not p["advanced"] or a.allow_upload,
            "Confirm the upload separately with --allow-upload.",
        )
        job = log.enqueue(p, a.confirm)
        return dict(
            log.status(job), network=False, saved=receipt["existing_run"] is None
        )
    if cmd == "worker":
        require(
            1 <= a.interval <= 86400,
            "Choose a polling interval from one second to one day.",
        )
        require(
            not a.check_hermes or a.watch,
            "Use --check-hermes with --watch or run harness check-hermes.",
        )
        if not a.watch:
            return queue(log, a.allow_upload)
        from .watcher import watch

        return watch(
            log,
            queue,
            a.interval,
            a.allow_upload,
            time.sleep,
            check_hermes=a.check_hermes,
        )
    if cmd == "board":
        from .studio_view import render

        target = log.root / "index.html"
        output(target, render(log, current))
        return dict(
            file=str(target),
            network=False,
            saved=True,
            scope="Private snapshot at review time. Refresh after changes.",
        )
    if cmd in ("cancel", "revoke"):
        (log.cancel if cmd == "cancel" else log.revoke)(a.run)
        target = log.root / "index.html"
        if target.exists():
            private(target)
            target.unlink()
        return current(log, a.run)
    if cmd == "answer":
        row = log.record(a.run)
        p = decode(row["plan"])
        require(not p["advanced"], "Choose a local task.")
        job, _ = studio_read.scope_view(log, p)
        require(a.opening or a.assessment, "Supply an opening or a full reading.")
        for f in filter(None, (a.opening, a.assessment)):
            require(
                ordinary(f.absolute().parent.resolve() / f.name)
                and f.stat().st_size <= 48000,
                "Use small regular JSON files.",
            )
        require(
            row["state"] == "awaiting_reading",
            "Resume this local task before attaching a reading.",
        )
        require(row["result"] or a.opening, "Supply an opening first.")
        view = (
            decode(a.opening.read_bytes())
            if a.opening
            else decode(row["result"])["opening"]
        )
        opening.resolve(job, view)
        if not a.assessment:
            log.opening(a.run, view)
            return current(log, a.run)
        whole = decode(a.assessment.read_bytes())
        creative_pair.validate(job, whole)
        opening.resolve(job, view, full_message=whole["promise"])
        log.submit(a.run, dict(opening=view, assessment=whole))
        return process(log, a.run, False)
    require(cmd == "resume", "Unknown task.")
    return process(log, a.run, a.allow_upload, recover=True)
