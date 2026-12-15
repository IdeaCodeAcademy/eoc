"""Independent ORM race coverage for the disposable EOC Phase 6.1 database."""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from queue import Queue
from threading import Event
from time import monotonic
from uuid import uuid4

from odoo import Command, api
from odoo.exceptions import AccessError, ConcurrencyError, LockError, MissingError, UserError


MODEL = "eoc.demo.asset"
EVENT_TIMEOUT = 15
LOCK_OBSERVATION_SECONDS = 3
RETRYABLE = {"40001", "55P03"}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def connection_info(cr):
    cr.execute("SET LOCAL statement_timeout = '12s'")
    cr.execute("SET LOCAL lock_timeout = '9s'")
    cr.execute("SELECT pg_backend_pid(), txid_current(), current_setting('transaction_isolation')")
    pid, xid, isolation = cr.fetchone()
    return {"backend_pid": pid, "xid": xid, "isolation": isolation}


def capture_error(exc):
    sql_error = exc if getattr(exc, "pgcode", None) else exc.__cause__
    return {
        "status": "REJECTED",
        "error_type": type(exc).__name__,
        "sqlstate": getattr(sql_error, "pgcode", None),
        "constraint": getattr(getattr(sql_error, "diag", None), "constraint_name", None),
        "message": str(exc).splitlines()[0] if str(exc) else "",
        "business_error": isinstance(exc, UserError) and not isinstance(exc, (AccessError, MissingError, LockError)),
        "framework_lock_conflict": isinstance(exc, (ConcurrencyError, LockError)),
    }


def is_conflict(result):
    return result["sqlstate"] in RETRYABLE or result["framework_lock_conflict"]


def scoped_model(cr, user_id, company_id):
    model = api.Environment(cr, user_id, {"allowed_company_ids": [company_id]})[MODEL]
    require(not model.env.su, "Races must use the authorized ordinary user")
    return model


def fresh(registry, user_id, company_id, operation):
    with registry.cursor() as cr:
        model = scoped_model(cr, user_id, company_id)
        try:
            value = operation(model)
            model.env.flush_all()
            cr.commit()
        except Exception as exc:  # Capture runtime-specific ORM and SQL rejections in the report.
            cr.rollback()
            return capture_error(exc)
        return {"status": "COMMITTED", "result": value}


def observe_blocking(registry, winner_pid, contender_pid, done):
    """Use PostgreSQL's blocker graph to prove real overlapping SQL operations."""
    limit = monotonic() + LOCK_OBSERVATION_SECONDS
    with registry.cursor() as cr:
        while monotonic() < limit:
            cr.execute("SELECT pg_blocking_pids(%s)", [contender_pid])
            if winner_pid in cr.fetchone()[0]:
                return True
            if done.wait(0.02):
                return False
    return False


def race(registry, user_id, company_id, incumbent, contender, initial):
    """Start both snapshots before the first write and hold it open during the second call."""
    begin_contender = Event()
    allow_contender = Event()
    done = Event()
    contender_snapshot = Queue(maxsize=1)
    worker_entered = Event()

    def second_worker():
        try:
            with registry.cursor() as cr:
                actual = connection_info(cr)
                model = scoped_model(cr, user_id, company_id)
                actual["snapshot"] = initial(model)
                contender_snapshot.put(actual)
                require(begin_contender.wait(EVENT_TIMEOUT), "Incumbent never signaled the contender")
                require(allow_contender.is_set(), "Incumbent work failed before the contender could run")
                worker_entered.set()
                try:
                    result = contender(model)
                    model.env.flush_all()
                    cr.commit()
                except Exception as exc:
                    cr.rollback()
                    return capture_error(exc)
                return {"status": "COMMITTED", "result": result}
        finally:
            done.set()

    with ThreadPoolExecutor(max_workers=1) as pool:
        try:
            with registry.cursor() as cr:
                first_conn = connection_info(cr)
                model = scoped_model(cr, user_id, company_id)
                first_conn["snapshot"] = initial(model)
                future = pool.submit(second_worker)
                second_conn = contender_snapshot.get(timeout=EVENT_TIMEOUT)
                require(first_conn["backend_pid"] != second_conn["backend_pid"], "Race reused a backend")
                require(first_conn["xid"] != second_conn["xid"], "Race reused a transaction")
                require(first_conn["isolation"] == second_conn["isolation"] == "repeatable read",
                        "Unexpected Odoo transaction isolation")
                first_result = incumbent(model)
                model.env.flush_all()
                allow_contender.set()
                begin_contender.set()
                require(worker_entered.wait(EVENT_TIMEOUT), "Contender did not enter before incumbent commit")
                blocked = observe_blocking(registry, first_conn["backend_pid"], second_conn["backend_pid"], done)
                contender_finished_while_open = done.is_set()
                cr.commit()
        finally:
            begin_contender.set()
        outcome = future.result(timeout=EVENT_TIMEOUT)
    require(blocked or contender_finished_while_open,
            "Contender neither reached the PostgreSQL lock graph nor completed during the held write")

    return {
        "incumbent_connection": first_conn,
        "contender_connection": second_conn,
        "incumbent_result": {"status": "COMMITTED", "result": first_result},
        "contender_result": outcome,
        "observed_postgresql_blocker": blocked,
        "contender_finished_before_first_commit": contender_finished_while_open,
    }


def field_values(model, name, reference, company_id, user_id, category):
    values = {
        "name": name,
        "reference": reference,
        "company_id": company_id,
        "purchase_date": "2026-12-15",
        "purchase_amount": 125.50,
    }
    if "category_id" in model._fields:
        values["category_id"] = category
    elif "category" in model._fields:
        values["category"] = category
    else:
        raise AssertionError("Native asset model has no supported category field")
    responsible = next(
        (field for field in ("responsible_id", "responsible_user_id", "user_id") if field in model._fields), None
    )
    require(responsible is not None, "Native asset model has no supported responsible-user field")
    values[responsible] = user_id
    return values


def fixture(registry, token):
    with registry.cursor() as cr:
        setup = api.Environment(cr, api.SUPERUSER_ID, {})
        asset = setup[MODEL]
        companies = setup["res.company"].create([
            {"name": f"EOC concurrency {token} A", "currency_id": setup.ref("base.USD").id},
            {"name": f"EOC concurrency {token} B", "currency_id": setup.ref("base.EUR").id},
        ])
        company_a, company_b = companies
        grants = setup["ir.access"].search([
            ("model_id.model", "=", MODEL), ("operation", "=", "cru"), ("group_id", "!=", False)
        ])
        require(len(grants) == 1, "Expected one explicit asset-role grant with cru operations")
        role = grants.group_id
        user = setup["res.users"].create({
            "name": f"EOC concurrency {token}",
            "login": f"eoc_concurrency_{token}",
            "company_id": company_a.id,
            "company_ids": [Command.set(companies.ids)],
            "group_ids": [Command.set((setup.ref("base.group_user") | role).ids)],
        })
        categories = {}
        for company in companies:
            category_field = asset._fields.get("category_id")
            if category_field and category_field.type == "many2one":
                category_model = setup[category_field.comodel_name]
                params = {"name": f"Race {token} ({company.name[-1]})"}
                if "company_id" in category_model._fields:
                    params["company_id"] = company.id
                categories[company.id] = category_model.with_company(company).create(params).id
            else:
                categories[company.id] = f"Race {token}"
        cr.commit()
        return user.id, company_a.id, company_b.id, categories


def require_value(result, message):
    require(result["status"] == "COMMITTED", f"{message}: {result}")
    return result["result"]


def run_concurrency(root_env, results):
    database = root_env.cr.dbname
    expected = os.environ.get("EOC_QA_DB_NAME")
    require(
        database == expected if expected else database.startswith(("eoc_p61f_", "eoc_phase61_", "eoc_p61_")),
        "Refusing to create committed test rows outside the dedicated EOC database",
    )
    registry = root_env.registry
    token = uuid4().hex[:12]
    user_id, company_a, company_b, categories = fixture(registry, token)
    results.update({
        "database": database,
        "fixture_namespace": f"EOC-RACE-{token}",
        "authorized_actor": {"user_id": user_id, "company_ids": [company_a, company_b], "superuser": False},
        "scenarios": [],
    })

    def scoped_read(operation, company=company_a):
        return require_value(fresh(registry, user_id, company, operation), "Fresh transaction failed")

    def reference(label):
        return f"EOC-RACE-{token}-{label}"

    def create(model, label, company=company_a):
        name = f"Race asset {label}"
        return model.create(field_values(model, name, reference(label), company, user_id, categories[company])).id

    def committed(label):
        return scoped_read(lambda model: create(model, label))

    def read_asset(model, asset_id):
        [row] = model.browse(asset_id).read(["state", "name", "purchase_amount", "company_id", "reference"])
        return {"state": row["state"], "name": row["name"], "purchase_amount": row["purchase_amount"],
                "company_id": row["company_id"][0], "reference": row["reference"]}

    def state_action(model, asset_id, action):
        asset = model.browse(asset_id)
        getattr(asset, action)()
        return asset.state

    def total_entries(model, label):
        return model.search_count([("reference", "=", reference(label))])

    def transition_race(label, other_action):
        asset_id = committed(label)
        data = race(
            registry, user_id, company_a,
            lambda model: state_action(model, asset_id, "action_activate"),
            lambda model: state_action(model, asset_id, other_action),
            lambda model: read_asset(model, asset_id),
        )
        results["scenarios"].append({"id": label, **data})
        require(data["incumbent_connection"]["snapshot"]["state"] ==
                data["contender_connection"]["snapshot"]["state"] == "draft",
                f"{label}: both transactions must establish a draft snapshot before the first write")
        require(data["incumbent_result"]["result"] == "active", f"{label}: activation did not return active")
        return asset_id, results["scenarios"][-1]

    duplicate_id, duplicate = transition_race("simultaneous_activation", "action_activate")
    second = duplicate["contender_result"]
    require(second["status"] == "REJECTED" and (is_conflict(second) or second["business_error"]),
            f"Second activation was not rejected by concurrency or state enforcement: {second}")
    repeated = fresh(registry, user_id, company_a, lambda model: state_action(model, duplicate_id, "action_activate"))
    require(repeated["status"] == "REJECTED" and repeated["business_error"],
            f"Fresh activation of an active asset was not rejected: {repeated}")
    duplicate["fresh_duplicate_replay"] = repeated
    duplicate["final"] = scoped_read(lambda model: read_asset(model, duplicate_id))
    require(duplicate["final"]["state"] == "active", "Dual activation did not leave an active asset")
    require(scoped_read(lambda model: total_entries(model, "simultaneous_activation")) == 1,
            "Dual activation produced more than one asset")
    duplicate["status"] = "PASS"

    label = "simultaneous_reference_create"
    reference_race = race(
        registry, user_id, company_a, lambda model: create(model, label), lambda model: create(model, label),
        lambda model: total_entries(model, label),
    )
    reference_race = {"id": label, **reference_race}
    results["scenarios"].append(reference_race)
    require(reference_race["incumbent_connection"]["snapshot"] ==
            reference_race["contender_connection"]["snapshot"] == 0, "Reference already existed at race start")
    rejected = reference_race["contender_result"]
    duplicate_reference_report = rejected["business_error"] and any(
        term in rejected["message"].lower() for term in ("duplicate", "unique", "reference")
    )
    require(rejected["status"] == "REJECTED" and (rejected["sqlstate"] == "23505" or duplicate_reference_report),
            f"Concurrent duplicate create was not rejected: {rejected}")
    require(scoped_read(lambda model: total_entries(model, label)) == 1, "Expected one committed company reference")
    cross_company_id = scoped_read(lambda model: create(model, label, company_b), company=company_b)
    require(cross_company_id != reference_race["incumbent_result"]["result"] and
            scoped_read(lambda model: total_entries(model, label), company=company_b) == 1,
            "The same reference must remain valid in a second company")
    reference_race["final"] = {"company_a_reference_count": 1, "company_b_reference_count": 1,
                               "company_b_record_id": cross_company_id}
    reference_race["status"] = "PASS"

    mixed_id, mixed = transition_race("activation_then_retirement", "action_retire")
    observed_after_race = scoped_read(lambda model: read_asset(model, mixed_id))
    attempt = mixed["contender_result"]
    if attempt["status"] == "COMMITTED":
        require(attempt["result"] == observed_after_race["state"] == "retired",
                "Concurrent retirement reported success without a valid final state")
    else:
        require(attempt["business_error"] or is_conflict(attempt),
                f"Concurrent retirement failed for an unexpected reason: {attempt}")
        require(observed_after_race["state"] == "active", "Rejected retirement changed state")
        fresh_retirement = scoped_read(lambda model: state_action(model, mixed_id, "action_retire"))
        require(fresh_retirement == "retired", "Retirement retry after committed activation must succeed")
        mixed["explicit_retry_after_serialized_race"] = fresh_retirement
    mixed["after_race"] = observed_after_race
    mixed["final"] = scoped_read(lambda model: read_asset(model, mixed_id))
    require(mixed["final"]["state"] == "retired", "Final retirement is missing")
    forbidden = fresh(registry, user_id, company_a, lambda model: state_action(model, mixed_id, "action_activate"))
    require(forbidden["status"] == "REJECTED" and forbidden["business_error"],
            "Retired state was not terminal on a fresh transaction")
    mixed["forbidden_reactivation"] = forbidden
    mixed["status"] = "PASS"

    label = "concurrent_disjoint_update"
    update_id = committed(label)

    def update(model, field, value):
        model.browse(update_id).write({field: value})
        return value

    update_name, update_amount = "Concurrent updated name", 876.50
    updates = race(
        registry, user_id, company_a,
        lambda model: update(model, "name", update_name),
        lambda model: update(model, "purchase_amount", update_amount),
        lambda model: read_asset(model, update_id),
    )
    updates = {"id": label, **updates}
    results["scenarios"].append(updates)
    require(updates["incumbent_connection"]["snapshot"] == updates["contender_connection"]["snapshot"],
            "Ordinary updates must establish the same initial snapshot")
    contender_update = updates["contender_result"]
    if contender_update["status"] == "REJECTED":
        require(is_conflict(contender_update),
                f"Concurrent write had an unexpected rejection: {contender_update}")
        updates["explicit_retry_after_serialization"] = scoped_read(
            lambda model: update(model, "purchase_amount", update_amount)
        )
    updates["final"] = scoped_read(lambda model: read_asset(model, update_id))
    require(updates["final"] == {"name": update_name, "purchase_amount": update_amount, "state": "draft",
                                 "company_id": company_a, "reference": reference(label)},
            "The concurrent updates lost data or modified protected fields")
    updates["status"] = "PASS"

    results["status"] = "PASS"
    results["scenario_count"] = len(results["scenarios"])
    return results


report = {"status": "STARTED", "scenarios": []}
try:
    run_concurrency(env, report)
except Exception as exc:
    report["status"] = "FAIL"
    report["failure"] = capture_error(exc)
    raise
finally:
    print("EOC_CONCURRENCY_EVIDENCE=" + json.dumps(report, sort_keys=True))
