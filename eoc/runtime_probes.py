"""Closed shell programs for newly created EOC matrix databases only.

Programs go through stdin to the source-verified Odoo shell. Keep stdin private.
Passwords and source documents are never included in the result envelope.
"""

import json

from .runtime_fixture import conventions, module_version

STAGES = ("seed", "upgrade", "transfer", "concurrency", "purchase", "browser")
_FIELDS = {"row_id", "reference", "name", "currency", "category", "state", "active", "amount", "company",
           "responsible", "category_pk", "responsible_pk", "currency_pk", "company_pk"}


def validate_records(rows):
    """Accept only the fixed synthetic population. Numeric IDs never select a target record."""
    if not isinstance(rows, list) or len(rows) != 3:
        raise ValueError("Expected the three seeded records.")
    for row in rows:
        if not isinstance(row, dict) or set(row) != _FIELDS:
            raise ValueError("Unmapped or missing asset fields.")
        if (any(type(v) is not int or v <= 0 for k, v in row.items() if k == "row_id" or k.endswith("_pk"))
                or type(row["active"]) is not bool or type(row["amount"]) not in (int, float)
                or row["category"] != "Matrix Tools" or row["currency"] != "USD"
                or row["responsible"] != "matrix.operator"):
            raise ValueError("Unexpected synthetic record values.")
    keys = ("company", "reference", "name", "amount", "state", "active")
    expected = [
        ("Matrix East", "MAT-01", "Matrix Drill", 125.75, "draft", True),
        ("Matrix East", "MAT-02", "Matrix Press", 200.25, "active", True),
        ("Matrix West", "MAT-01", "Matrix Lathe", 0.5, "retired", False),
    ]
    if ([tuple(row[k] for k in keys) for row in rows] != expected
            or len({row["row_id"] for row in rows}) != 3
            or rows[0]["company_pk"] != rows[1]["company_pk"] or rows[0]["company_pk"] == rows[2]["company_pk"]
            or any(len({row[k] for row in rows}) != 1 for k in ("category_pk", "currency_pk", "responsible_pk"))):
        raise ValueError("Duplicate identifiers or incomplete synthetic population.")


_HEADER = '''import json
import re
import time
import odoo
from odoo import Command, fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tools import mute_logger
from psycopg2 import IntegrityError

database = env.cr.dbname
version = ".".join(map(str, odoo.release.version_info[:2]))
if not re.fullmatch("eoc11c_[0-9a-f]{32}_db", database) or version != EXPECTED:
    raise ValueError("Refusing a non-matrix database or another runtime series.")
start = time.monotonic()
checks = {}
observations = {}
out = {"stage": STAGE, "database": database, "version": version, "checks": checks, "observations": observations}
model = "eoc.matrix.asset"
module = env["ir.module.module"].search([("name", "=", "eoc_matrix_asset")])
checks["module_installed"] = len(module) == 1 and module.state == "installed"
checks["module_version"] = module.latest_version == RELEASE and module.installed_version == RELEASE
out["addon_version"] = module.latest_version
if not all(checks.values()):
    raise ValueError("Wrong module installation state or revision.")
checks["model_registered"] = model in env
assets = env[model]
checks["fields_registered"] = set("reference name category_id purchase_amount currency_id company_id responsible_id state active".split()).issubset(assets._fields)
checks["revision_field"] = ("review_note" in assets._fields) == (STAGE != "seed")
def ref(name):
    return env.ref("eoc_matrix_asset." + name)

observations.update({
    "security.model": ref("asset_user")._name,
    "security.user_groups": next(key for key in ("group_ids", "groups_id") if key in env["res.users"]._fields),
    "views.list": ref("view_asset_list").type,
    "views.form": ref("view_asset_form").type,
    "views.search": ref("view_asset_search").type,
    "views.action": ref("action_assets").view_mode,
})
checks["views_registered"] = all(ref("view_asset_" + key).model == model for key in ("list", "form", "search"))
checks["menu_registered"] = ref("menu_assets").action == ref("action_assets") and ref("action_assets").res_model == model
def user(login, companies, groups):
    group_ids = [env.ref("base.group_user").id] + [env.ref(g).id for g in groups]
    return env["res.users"].with_context(no_reset_password=True, tracking_disable=True).create({
        "name": login, "login": login, "company_id": companies[0].id,
        "company_ids": [Command.set(companies.ids)], GROUPS: [Command.set(group_ids)],
    })

def denied(exception, fn):
    try:
        with mute_logger("odoo.sql_db"), env.cr.savepoint():
            fn()
            env.flush_all()
    except exception:
        return True
    return False

if STAGE == "seed":
    east, west = env["res.company"].create([{"name": "Matrix " + name, "currency_id": env.ref("base.USD").id}
                                            for name in ("East", "West")])
    operator = user("matrix.operator", east | west, ["eoc_matrix_asset.group_asset"])
    outsider = user("matrix.denied", east, [])
    category = env["res.partner.category"].create({"name": "Matrix Tools"})
else:
    east, west = [env["res.company"].search([("name", "=", "Matrix " + name)]).ensure_one() for name in ("East", "West")]
    operator, outsider = [env["res.users"].search([("login", "=", login)]).ensure_one()
                          for login in ("matrix.operator", "matrix.denied")]
    category = env["res.partner.category"].search([("name", "=", "Matrix Tools")]).ensure_one()
a = assets.with_user(operator).with_context(allowed_company_ids=east.ids)
b = assets.with_user(operator).with_context(allowed_company_ids=west.ids)
both = assets.with_user(operator).with_context(allowed_company_ids=[east.id, west.id], active_test=False)
checks["ordinary_user"] = not both.env.su and not a.with_user(outsider).env.su
def snapshot(rows):
    return [{"row_id": x.id, "name": x.name, "reference": x.reference, "amount": x.purchase_amount,
             "currency": x.currency_id.name, "currency_pk": x.currency_id.id,
             "company": x.company_id.name, "company_pk": x.company_id.id, "active": x.active,
             "category": x.category_id.name, "category_pk": x.category_id.id,
             "responsible": x.responsible_id.login, "responsible_pk": x.responsible_id.id,
             "state": x.state} for x in rows.sorted("id")]
'''

_FOOTER = '''
env.flush_all()
if not checks or any(type(result) is not bool for result in checks.values()):
    raise ValueError("Incomplete matrix assertions.")
out["status"] = "PASS" if all(checks.values()) else "FAIL"
if out["status"] == "PASS":
    env.cr.commit()
else:
    env.cr.rollback()
out["elapsed_ms"] = round((time.monotonic() - start) * 1000, 2)
out["memory_scope"] = "ORM probe container cgroup through " + STAGE + " observation"
try:
    with open("/sys/fs/cgroup/memory.peak", encoding="ascii") as memory:
        peak = int(memory.read(64))
except (OSError, ValueError):
    peak = None
out["peak_memory_bytes"] = peak
print("EOC_PROBE " + json.dumps(out, sort_keys=True, allow_nan=False))
'''

_ASSET = '''
if STAGE == "seed":
    for scope, name, code, value, state in (
        (a, "Matrix Drill", "MAT-01", 125.75, "draft"),
        (a, "Matrix Press", "MAT-02", 200.25, "active"),
        (b, "Matrix Lathe", "MAT-01", 0.5, "retired"),
    ):
        row = scope.create({"name": name, "reference": code, "purchase_amount": value, "category_id": category.id})
        if state != "draft":
            row.action_activate()
        if state == "retired":
            row.action_retire()
            row.write({"active": False})
env.flush_all()
population = both.search([("reference", "in", ["MAT-01", "MAT-02"])], order="id")
rows = snapshot(population)
out["records"] = rows
out["record_count"] = len(rows)
checks["population"] = len(rows) == 3 and sum(r["active"] for r in rows) == 2
checks["relationships"] = all(r["category_pk"] == category.id and r["responsible_pk"] == operator.id
                              and r["currency"] == "USD" for r in rows)
checks["cross_company_duplicate"] = {r["company"] for r in rows if r["reference"] == "MAT-01"} == {east.name, west.name}
checks["draft_active_retired"] = [r["state"] for r in rows] == ["draft", "active", "retired"]
checks["company_visibility"] = set(a.search([("id", "in", population.ids)]).ids) == set(population.ids[:2])
checks["company_switch"] = b.env.company == west and b.with_context(active_test=False).search(
    [("id", "in", population.ids)]).ids == population.ids[2:]
checks["cross_company_read"] = denied(AccessError, lambda: a.browse(population[-1].id).read(["name"]))
checks["immutable_company"] = denied(ValidationError, lambda: population[0].write({"company_id": west.id}))
checks["deny_reactivation"] = denied(ValidationError, lambda: population[-1].action_activate())
checks["negative_amount"] = denied(ValidationError, lambda: population[0].write({"purchase_amount": -0.01}))
checks["duplicate_reference"] = denied(IntegrityError, lambda: a.create({"name": "Duplicate", "reference": "MAT-01"}))
blocked = a.with_user(outsider)
checks["deny_read"] = denied(AccessError, lambda: blocked.browse(population[0].id).read(["name"]))
checks["deny_create"] = denied(AccessError, lambda: blocked.create({"name": "Denied", "reference": "BLOCKED"}))
checks["deny_update"] = denied(AccessError, lambda: blocked.browse(population[0].id).write({"name": "Denied"}))
checks["deny_delete"] = denied(AccessError, lambda: population[0].unlink())
# Roll back the independent permission check even when it succeeds.
class TrialComplete(Exception):
    pass

try:
    with env.cr.savepoint():
        trial = a.create({"name": "Trial", "reference": "CHECK"})
        checks["authorized_create"] = trial.company_id == east
        trial.write({"name": "Revised"})
        trial.action_activate()
        trial.action_retire()
        checks["authorized_update"] = trial.name == "Revised" and trial.state == "retired"
        raise TrialComplete()
except TrialComplete:
    pass
if STAGE == "upgrade":
    checks["data_preserved"] = rows == payload
    population[0].write({"review_note": "Verified after update"})
    checks["functionality"] = population[0].review_note == "Verified after update"
env.flush_all()
population.invalidate_recordset()
checks["unchanged_after_denials"] = rows == snapshot(population)
'''

_BROWSER = '''
browser = user("matrix.browser", east | west, ["eoc_matrix_asset.group_asset", "base.group_multi_company"])
for principal in (browser, outsider):
    principal.with_context(no_reset_password=True).write({"password": payload["password"]})
checks["browser_ready"] = browser.active and outsider.active and not assets.with_user(browser).env.su
gauge = b.create({"name": "Matrix Gauge", "reference": "WEB-WEST", "category_id": category.id})
domain = [("id", "=", gauge.id)]
checks["browser_company_fixture"] = (
    b.with_user(browser).search_count(domain) == 1 and a.with_user(browser).search_count(domain) == 0
)
out.update(action_id=ref("action_assets").id, menu_id=ref("menu_assets").id,
           west_asset=gauge.name,
           company_ids=[east.id, west.id], user_id=browser.id,
           login="matrix.browser", denied_login="matrix.denied", companies=[east.name, west.name])
'''


def probe(version, stage, payload=None):
    """Render a fixed, guarded stdin program. The caller keeps stdin out of all receipts."""
    profile = conventions(version)
    if stage not in STAGES:
        raise ValueError("Unknown matrix stage.")
    if stage in ("upgrade", "transfer"):
        validate_records(payload)
    elif stage == "browser":
        if not isinstance(payload, dict) or set(payload) != {"password"} or (
                not isinstance(payload["password"], str) or not 12 <= len(payload["password"]) <= 128
                or not payload["password"].isprintable()):
            raise ValueError("Expected a disposable login credential.")
    elif payload is not None:
        raise ValueError("This stage takes no user input.")
    settings = (f"EXPECTED = {version!r}\nSTAGE = {stage!r}\nGROUPS = {profile['groups']!r}\n"
                f"RELEASE = {module_version(version, 1 if stage == 'seed' else 2)!r}\n"
                f"import json\npayload = json.loads({json.dumps(payload, allow_nan=False)!r})\n")
    if stage == "browser":
        body = _BROWSER
    elif stage == "concurrency":
        body = _CONCURRENCY
    elif stage == "transfer":
        body = _TRANSFER
    elif stage == "purchase":
        body = _PURCHASE
    else:
        body = _ASSET
    return settings + _HEADER + body + _FOOTER


_CONCURRENCY = '''
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from odoo import api
from psycopg2 import Error as DatabaseError
if int(EXPECTED[:2]) >= 19:
    from odoo.exceptions import LockError
else:
    class LockError(Exception):
        """Older row locks signal driver errors instead."""

registry = env.registry
uid, company_pk = operator.id, east.id
out["transactions"] = []
prefix = "RACE-%03d-" % (a.search_count([("reference", "=like", "RACE-%")]) + 1)
for scenario in ("activation", "duplicate", "lifecycle", "update"):
    code = prefix + scenario
    values = {"reference": code, "name": "Original", "purchase_amount": 0}
    row_id = a.create(values).id if scenario != "duplicate" else None
    env.cr.commit()
    barrier = Barrier(2, timeout=15)
    def worker(number):
        with registry.cursor() as cursor:
            local = api.Environment(cursor, uid, {"allowed_company_ids": [company_pk]})[model]
            cursor.execute("SET LOCAL lock_timeout = '6s'")
            cursor.execute("SET LOCAL statement_timeout = '12s'")
            cursor.execute("SELECT pg_backend_pid(), txid_current()")
            backend, tx = cursor.fetchone()
            row = local.browse(row_id) if row_id else None
            prior = row.state if row else local.search_count([("reference", "=", code)])
            result = {"worker": number, "transaction": tx, "backend": backend, "prior": prior,
                      "start": time.monotonic()}
            barrier.wait()
            try:
                if scenario == "duplicate":
                    local.create(dict(values, name="Creator " + str(number)))
                elif scenario == "update":
                    row.write({"name": "Writer " + str(number), "purchase_amount": 10 + number})
                elif scenario == "lifecycle" and number == 2:
                    row.action_retire()
                else:
                    row.action_activate()
                cursor.commit()
            except (DatabaseError, ValidationError) as error:
                cursor.rollback()
                result["outcome"] = type(error).__name__
                result["code"] = getattr(error, "pgcode", None)
            except LockError:
                cursor.rollback()
                result["outcome"] = "LockError"
            else:
                result["outcome"] = "committed"
            result["end"] = time.monotonic()
            return result

    # This handler is process-global. Never restore it while the peer is
    # exercising its intentional constraint conflict. Outcomes are checked below.
    with mute_logger("odoo.sql_db"), ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(worker, (1, 2)))
    overlap = min(r["end"] for r in results) - max(r["start"] for r in results)
    separate = len({r["backend"] for r in results}) == len({r["transaction"] for r in results}) == 2
    checks[scenario + "_overlap"] = separate and overlap > 0
    winners = [r["worker"] for r in results if r["outcome"] == "committed"]
    losers = [r for r in results if r["outcome"] != "committed"]
    expected = len(winners) == len(losers) == 1
    if expected:
        loser = losers[0]
        if scenario == "duplicate":
            expected = loser.get("code") == "23505"
        else:
            expected = (loser.get("code") == "40001" or loser["outcome"] == "LockError"
                        or scenario == "lifecycle" and loser["outcome"] == "ValidationError")
    # SKIP LOCKED can reject the valid activation while its invalid competitor
    # holds the lock. Admit only the observed pair of failures and a clean row.
    retry = None
    if (scenario == "lifecycle" and not winners and
            [r["outcome"] for r in results] == ["LockError", "ValidationError"]):
        with registry.cursor() as retry_cr:
            retry_cr.execute("SET LOCAL statement_timeout = '12s'")
            retry_cr.execute("SELECT txid_current()")
            retry_tx = retry_cr.fetchone()[0]
            asset = api.Environment(retry_cr, uid, {"allowed_company_ids": [company_pk]})[model].browse(row_id)
            if asset.state == "draft" and asset.name == "Original" and asset.purchase_amount == 0:
                asset.action_activate()
                retry_cr.commit()
                retry = {"worker": 1, "transaction": retry_tx, "prior": "draft", "outcome": "committed"}
                expected = retry_tx not in {r["transaction"] for r in results}
    with registry.cursor() as check_cr:
        check_env = api.Environment(check_cr, uid, {"allowed_company_ids": [company_pk]})
        current = check_env[model].search([("reference", "=", code)])
        final = current.read(["name", "state", "purchase_amount"])
    valid = len(final) == 1 and expected
    if valid:
        value = final[0]
        winner = retry["worker"] if retry else winners[0]
        if scenario == "update":
            valid = (value["state"] == "draft" and value["name"] == "Writer " + str(winner)
                     and value["purchase_amount"] == 10 + winner)
        elif scenario == "duplicate":
            valid = value["name"] == "Creator " + str(winner) and value["state"] == "draft"
        else:
            valid = value["state"] == "active" and (scenario != "lifecycle" or winner == 1)
    checks[scenario] = valid
    for record in results:
        record["elapsed_ms"] = round(1000 * (record.pop("end") - record.pop("start")), 2)
    out["transactions"].append({"name": scenario, "workers": results, "overlap_ms": round(overlap*1000, 3),
                                "count": len(final), "final": final, "retry": retry})
'''

_TRANSFER = '''
# Assign a fresh namespace per rehearsal. Never interpret source IDs as target IDs.
existing = both.search_count([("reference", "=like", "MAP-%")])
prefix = "MAP-%03d-" % (existing + 1)
companies = {east.name: east, west.name: west}
created = both.browse()
for source in payload:
    owner = companies[source["company"]]
    currency = env["res.currency"].search([("name", "=", source["currency"])]).ensure_one()
    local = both.with_context(allowed_company_ids=owner.ids)
    row = local.create({"reference": prefix + source["reference"], "name": source["name"],
                        "company_id": owner.id, "purchase_amount": source["amount"],
                        "currency_id": currency.id, "responsible_id": operator.id,
                        "category_id": category.id})
    if source["state"] in ("active", "retired"):
        row.action_activate()
    if source["state"] == "retired":
        row.action_retire()
    if not source["active"]:
        row.write({"active": False})
    created |= row.with_env(both.env)
env.flush_all()
created.invalidate_recordset()
target = snapshot(both.search([("reference", "=like", prefix + "%")]))
out["source_count"], out["target_count"] = len(payload), len(target)
out["records"] = target
out["reference_prefix"] = prefix
out["scope"] = "Synthetic ORM transfer only"
mapped = ("name", "reference", "company", "amount", "currency", "category", "responsible", "active", "state")
identity = {"row_id", "category_pk", "responsible_pk", "company_pk", "currency_pk"}
out["unmapped"] = sorted(set().union(*(row.keys() for row in payload)) - set(mapped) - identity)
checks["complete_mapping"] = not out["unmapped"]
checks["target_default"] = all(not record.review_note for record in created)
checks["counts"] = len(target) == len(payload) == 3
checks["unique_ids"] = len(set(created.ids)) == len(payload)
checks["required"] = all(item["name"] and item["reference"] and item["company"] for item in target)
checks["archived"] = sum(not r["active"] for r in target) == 1
checks["relations"] = all(r["category_pk"] == category.id and r["company_pk"] == companies[r["company"]].id
                          and r["responsible_pk"] == operator.id and r["currency_pk"] == env.ref("base.USD").id
                          for r in target)
for key in mapped:
    checks[key] = checks["counts"] and all(
        before[key] == (after[key].removeprefix(prefix) if key == "reference" else after[key])
        for before, after in zip(payload, target)
    )
def totals(records):
    column = {}
    for r in records:
        unit = r["company"] + "/" + r["currency"]
        column[unit] = round(column.get(unit, 0) + r["amount"], 2)
    return column
out["source_totals"], out["target_totals"] = totals(payload), totals(target)
checks["totals"] = out["source_totals"] == out["target_totals"]
out["id_map"] = [{"source": left["row_id"], "target": right["row_id"]} for left, right in zip(payload, target)]
out["exceptions"] = sorted(key for key, passed in checks.items() if not passed)
'''


_PURCHASE = '''
from odoo.exceptions import UserError
observations["models.declaration"] = env["purchase.order"]._name
currencies = env["res.currency"].with_context(active_test=False)
mmk = currencies.search([("name", "=", "MMK")]).ensure_one()
foreign = currencies.search([("name", "=", "EUR")]).ensure_one()
(mmk | foreign).write({"active": True})
primary, secondary = env["res.company"].create([
    {"name": "Matrix Purchase A", "currency_id": mmk.id},
    {"name": "Matrix Purchase B", "currency_id": mmk.id},
])
receipt_types = {}
if "picking_type_id" in env["purchase.order"]._fields:
    for seq, company in enumerate((primary, secondary), 1):
        warehouses = env["stock.warehouse"].with_company(company)
        warehouse = warehouses.search([("company_id", "=", company.id)], limit=1)
        if not warehouse:
            warehouse = warehouses.create({"name": company.name, "company_id": company.id, "code": "MTX" + str(seq)})
        if not warehouse.in_type_id or warehouse.in_type_id.company_id != company:
            raise ValueError("Missing company-specific receipt operation.")
        receipt_types[company.id] = warehouse.in_type_id.id
out["receipt_companies"] = len(receipt_types)
buyer = user("matrix.buyer", primary | secondary, ["purchase.group_purchase_user"])
manager = user("matrix.manager", primary | secondary, ["purchase.group_purchase_manager"])
checks["buyer_role"] = not buyer.with_user(buyer).has_group("purchase.group_purchase_manager")
checks["manager_role"] = manager.with_user(manager).has_group("purchase.group_purchase_manager")
vendor = env["res.partner"].create({"name": "Matrix Supplier"})
product_model = env["product.product"]
product_kind = "detailed_type" if "detailed_type" in product_model._fields else "type"
product = product_model.create({"name": "Synthetic service", product_kind: "service", "supplier_taxes_id": [Command.clear()]})
line_fields = env["purchase.order.line"]._fields
unit_key = next(k for k in ("uom_id", "product_uom_id", "product_uom") if k in line_fields)
tax_key = next(k for k in ("tax_ids", "taxes_id") if k in line_fields)
out["cases"] = []
out["line_fields"] = {"unit": unit_key, "tax": tax_key}
threshold = 5000000
def purchase(label, company, actor, price, expected, currency):
    scope = env["purchase.order"].with_user(actor).with_context(
        allowed_company_ids=company.ids, tracking_disable=True, mail_create_nosubscribe=True,
        mail_notify_force_send=False,
    )
    line = {"name": "Synthetic service", "product_id": product.id, "product_qty": 1,
            unit_key: product.uom_id.id, tax_key: [Command.clear()], "date_planned": fields.Datetime.now(),
            "price_unit": price}
    values = {"company_id": company.id, "partner_id": vendor.id, "currency_id": currency.id,
              "order_line": [Command.create(line)]}
    if receipt_types:
        values["picking_type_id"] = receipt_types[company.id]
    order = scope.create(values)
    # Explicit buyer input after dependency recomputations, as in a manually priced purchase.
    order.order_line.write({"price_unit": price, tax_key: [Command.clear()]})
    env.flush_all()
    actual_limit = company.currency_id._convert(company.po_double_validation_amount, order.currency_id, company, order.date_order)
    allowed = order._approval_allowed()
    order.button_confirm()
    observed = order.state
    case = {"name": label, "company": company.name, "mode": company.po_double_validation,
            "threshold": company.po_double_validation_amount, "threshold_currency": company.currency_id.name,
            "converted_threshold": actual_limit, "currency": order.currency_id.name,
            "amount": order.amount_total, "role": "manager" if actor == manager else "buyer",
            "expected": expected, "observed": observed, "approval_allowed": allowed}
    valid = (not scope.env.su and scope.env.company == company and order.currency_id == currency
             and order.amount_total == price and observed == expected and allowed == (expected == "purchase"))
    if observed == "to approve":
        order.button_approve()
        case["buyer_after_attempt"] = order.state
        case["direct_write_refused"] = denied(UserError, lambda: order.write({"state": "purchase"}))
        valid = valid and case["buyer_after_attempt"] == "to approve" and case["direct_write_refused"]
        order.with_user(manager).button_approve()
        case["manager_after_approval"] = order.state
        valid = valid and order.state == "purchase"
    checks[label] = bool(valid)
    out["cases"].append(case)
    return order

primary.write({"po_double_validation": "one_step", "po_double_validation_amount": threshold})
purchase("single_step", primary, buyer, threshold + 1, "purchase", mmk)
primary.write({"po_double_validation": "two_step", "po_double_validation_amount": threshold})
secondary.write({"po_double_validation": "two_step", "po_double_validation_amount": threshold * 2})
purchase("below", primary, buyer, threshold - 1, "purchase", mmk)
purchase("equal", primary, buyer, threshold, "to approve", mmk)
purchase("above", primary, buyer, threshold + 1, "to approve", mmk)
purchase("manager", primary, manager, threshold + 1, "purchase", mmk)
purchase("company_specific", secondary, buyer, threshold + 1, "purchase", mmk)
env["res.currency.rate"].create({"name": fields.Date.today(), "currency_id": foreign.id,
                                 "company_id": primary.id, "rate": 0.5})
converted = mmk._convert(threshold, foreign, primary, fields.Date.today())
purchase("currency_conversion", primary, buyer, converted, "to approve", foreign)
purchase("currency_below", primary, buyer, converted - 1, "purchase", foreign)
checks["non_identity_rate"] = converted == 2500000 and out["cases"][-1]["converted_threshold"] == converted

if EXPECTED == "20.0":
    purchase("secondary_equal", secondary, buyer, threshold * 2, "to approve", mmk)
    purchase("secondary_manager", secondary, manager, threshold * 2, "purchase", mmk)
    primary.write({"po_double_validation_amount": threshold + 1})
    purchase("raised_limit", primary, buyer, threshold, "purchase", mmk)
    purchase("raised_equal", primary, buyer, threshold + 1, "to approve", mmk)
    purchase("secondary_unchanged", secondary, buyer, threshold + 1, "purchase", mmk)
    primary.write({"po_double_validation_amount": threshold})
    order = purchase("restored_limit", primary, buyer, threshold, "to approve", mmk)
    restricted = user("matrix.restricted", secondary, ["purchase.group_purchase_user"])
    isolated = order.with_user(restricted).with_context(allowed_company_ids=secondary.ids)
    checks["foreign_company_hidden"] = not isolated.search([("id", "=", order.id)])
    checks["foreign_company_denied"] = denied(AccessError, lambda: isolated.read(["amount_total"]))
'''
