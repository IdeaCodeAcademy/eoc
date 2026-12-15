"""Seed browser-only records after verified disposable native-addon runtime QA."""

import json
from odoo import Command

db = env.cr.dbname
assert db == UI_SETUP["database"] and db.startswith("eoc_p61f_asset_")
mod = "eoc_demo_asset_register"
model = "eoc.demo.asset"
prefix = UI_SETUP["prefix"]
company = env["res.company"].create({"name": prefix, "currency_id": env.ref("base.USD").id})
group = env.ref(f"{mod}.group_asset_register_user")
internal = env.ref("base.group_user")
user, outsider = env["res.users"].with_context(no_reset_password=True).create([
    {"name": prefix + " operator", "login": UI_SETUP["operator"]["login"], "lang": "en_US",
     "password": UI_SETUP["operator"]["password"], "group_ids": [Command.set((group | internal).ids)],
     "company_id": company.id, "company_ids": [Command.set(company.ids)]},
    {"name": prefix + " outsider", "login": UI_SETUP["outsider"]["login"], "lang": "en_US",
     "password": UI_SETUP["outsider"]["password"], "group_ids": [Command.set(internal.ids)],
     "company_id": company.id, "company_ids": [Command.set(company.ids)]},
])
category = env["eoc.demo.asset.category"].with_user(user).with_context(allowed_company_ids=company.ids).create({
    "name": prefix + " Category",
    "company_id": company.id,
})
assets = env[model].with_user(user).with_context(allowed_company_ids=company.ids)
responsible = next(field for field in ("responsible_id", "responsible_user_id") if field in assets._fields)
records = {}
for suffix, state in zip("DAR", ("draft", "active", "retired")):
    name = prefix + f" name-{suffix}"
    reference = prefix.replace(" ", "") + f"-ref-{suffix}"
    asset = assets.create({
        "name": name, "reference": reference, "category_id": category.id, "purchase_amount": 12.5,
        "company_id": company.id, "currency_id": company.currency_id.id, responsible: user.id,
        "purchase_date": "2026-12-15",
    })
    if state in ("active", "retired"):
        asset.action_activate()
    if state == "retired":
        asset.action_retire()
    assert asset.state == state
    records[state] = {"id": asset.id, "name": name, "reference": reference}
env.cr.commit()
print("EOC_BROWSER_SEED=" + json.dumps({
    "records": records,
    "menu_xml_id": f"{mod}.menu_asset_register",
    "action_id": env.ref(f"{mod}.action_asset_register").id,
    "company_id": company.id,
}))
