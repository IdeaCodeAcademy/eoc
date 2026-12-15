"""Independent Odoo shell QA for the actual native asset register."""

import json
import os

from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import new_test_user
from odoo.tools import mute_logger
from psycopg2.errors import CheckViolation, UniqueViolation

MODULE = 'eoc_demo_asset_register'
ASSET = 'eoc.demo.asset'
CATEGORY = 'eoc.demo.asset.category'
GROUP = MODULE + '.group_asset_register_user'
EXPECTED_DB_PREFIX = 'eoc_p61f_asset_'
PREFIX = 'EOC-P61F-PERSIST'
BUSINESS = 'EOC-P61F-ORM'


def require(condition, description):
    if not condition:
        raise AssertionError(description)


def rejected(label, fn, errors):
    try:
        with env.cr.savepoint(), mute_logger('odoo.sql_db'):
            fn()
    except errors as error:
        return {'assertion': label, 'exception': type(error).__name__}
    raise AssertionError(f'Rejected operation succeeded: {label}')


def one(record, label):
    require(len(record) == 1, label)
    return record


def scoped(model, user, companies):
    return env[model].with_user(user).with_context(allowed_company_ids=[record.id for record in companies])


def seed_environment(prefix):
    companies = [
        env['res.company'].create({'name': f'{prefix} Company A', 'currency_id': env.ref('base.USD').id}),
        env['res.company'].create({'name': f'{prefix} Company B', 'currency_id': env.ref('base.EUR').id}),
    ]
    group = env.ref(GROUP)
    require(group._name == 'res.groups', 'The scoped asset user role XML ID does not identify a group')
    local_user = new_test_user(
        env, login=f'{prefix}-operator', groups=GROUP,
        company_id=companies[0].id, company_ids=[Command.set([c.id for c in companies])],
    )
    outsider = new_test_user(
        env, login=f'{prefix}-unassigned', groups='base.group_user',
        company_id=companies[0].id, company_ids=[Command.set([companies[0].id])],
    )
    categories = [
        env[CATEGORY].create({'name': f'{prefix} Category A', 'company_id': companies[0].id}),
        env[CATEGORY].create({'name': f'{prefix} Category B', 'company_id': companies[1].id}),
    ]
    return companies, local_user, outsider, categories


def responsible_field(model):
    fields = [field for field in ('responsible_id', 'responsible_user_id', 'user_id') if field in model._fields]
    require(bool(fields), 'No responsible-user field on the native model')
    field = fields[0]
    require(model._fields[field].comodel_name == 'res.users', 'Responsible user field has an unexpected relation')
    return field


def asset_values(company, category, responsible, reference, amount=128.25, **values):
    model = env[ASSET]
    require(model._fields['category_id'].comodel_name == CATEGORY, 'Asset category is not the approved relation')
    return {
        'name': reference + ' asset',
        'reference': reference,
        'category_id': category.id,
        'company_id': company.id,
        'currency_id': company.currency_id.id,
        responsible_field(model): responsible.id,
        'purchase_date': '2026-12-01',
        'purchase_amount': amount,
        **values,
    }


def inspect_views(models_a, outside):
    rows = env['ir.model.data'].search(
        [('module', '=', MODULE), ('model', 'in', ['ir.ui.view', 'ir.ui.menu', 'ir.actions.act_window'])],
    )
    views = []
    actions = []
    menus = []
    for row in rows:
        record = env[row.model].browse(row.res_id).exists()
        require(bool(record), f'Missing record for {row.complete_name}')
        if row.model == 'ir.ui.view' and record.model == ASSET:
            loaded = models_a.get_view(record.id, view_type=record.type)
            require(bool(loaded['arch']), f'Compiled view is empty: {row.complete_name}')
            views.append({'xml_id': row.complete_name, 'type': record.type, 'id': record.id})
        elif row.model == 'ir.actions.act_window' and record.res_model == ASSET:
            require('list' in record.view_mode.split(',') and 'form' in record.view_mode.split(','),
                    'Asset action does not link list and form')
            actions.append({'xml_id': row.complete_name, 'id': record.id})
        elif row.model == 'ir.ui.menu' and record.action and record.action._name == 'ir.actions.act_window':
            if record.action.res_model == ASSET:
                menus.append({'xml_id': row.complete_name, 'id': record.id})
    require({item['type'] for item in views} >= {'form', 'list', 'search'}, 'Expected asset views not found')
    require(bool(actions) and bool(menus), 'Expected asset menu/action registrations not found')
    expected_menus = {menu['id'] for menu in menus}
    visible_authorized = models_a.env['ir.ui.menu']._visible_menu_ids()
    visible_ungrouped = outside.env['ir.ui.menu']._visible_menu_ids()
    require(expected_menus <= visible_authorized, 'Asset menu hidden from the authorized asset operator')
    require(not expected_menus & visible_ungrouped, 'Asset menu exposed to an ungrouped internal user')
    return {'views': views, 'actions': actions, 'menus': menus,
            'authorized_operator_menu_ids': sorted(expected_menus & visible_authorized),
            'ungrouped_operator_menu_ids': sorted(expected_menus & visible_ungrouped),
            'scope': 'server-side compiled views, action references, and effective ordinary-user menu visibility'}


def business_checks():
    (company_a, company_b), user, outsider, (category_a, category_b) = seed_environment(BUSINESS)
    a = scoped(ASSET, user, [company_a])
    b = scoped(ASSET, user, [company_b])
    both = scoped(ASSET, user, [company_a, company_b])
    outside = scoped(ASSET, outsider, [company_a])
    require(not (a.env.su or b.env.su or outside.env.su), 'Business scenario requires ordinary users')
    local_values = asset_values(company_a, category_a, user, BUSINESS + '-SHARED')
    foreign_values = asset_values(company_b, category_b, user, BUSINESS + '-SHARED', amount=64.75)
    local = a.create(local_values)
    foreign = b.create(foreign_values)
    require(local.state == foreign.state == 'draft', 'A new asset did not start in Draft')
    require(len(both.search([('reference', '=', local.reference)])) == 2,
            'Company-specific duplicate references did not coexist')
    forbidden = (UserError,)
    uniqueness = (UniqueViolation, ValidationError)
    checks = [
        rejected('duplicate_reference_create', lambda: a.create(local_values), uniqueness),
        rejected('negative_amount_create',
                 lambda: a.create(dict(local_values, reference=BUSINESS + '-negative', purchase_amount=-10)),
                 (CheckViolation, ValidationError)),
        rejected('negative_amount_write', lambda: local.write({'purchase_amount': -10}), (CheckViolation, ValidationError)),
        rejected('draft_to_retired', lambda: local.write({'state': 'retired'}), forbidden),
        rejected('foreign_direct_read', lambda: a.browse(foreign.id).read(['name']), (AccessError,)),
        rejected('foreign_direct_write', lambda: a.browse(foreign.id).write({'name': BUSINESS + '-forbidden'}), (AccessError,)),
        rejected('foreign_direct_create', lambda: a.create(dict(foreign_values, reference=BUSINESS + '-forbidden')), (AccessError, ValidationError)),
        rejected('unassigned_read', lambda: outside.browse(local.id).read(['name']), (AccessError,)),
        rejected('operator_unlink', local.unlink, (AccessError,)),
        rejected('operator_reassignment', lambda: both.browse(local.id).write({'company_id': company_b.id}), forbidden),
    ]
    stored_default_attempts = [
        (a, 'reference', {key: value for key, value in
                          dict(local_values, reference=BUSINESS + '-stored-default').items() if key != 'company_id'}),
        (scoped(CATEGORY, user, [company_a]), 'name', {'name': BUSINESS + '-stored-default-category'}),
    ]
    for attempt_model, key, vals in stored_default_attempts:
        env['ir.default'].set(
            attempt_model._name, 'company_id', company_b.id, user_id=user.id, company_id=company_a.id,
        )
        observed = attempt_model.default_get(['company_id'])
        require(observed.get('company_id') == company_b.id,
                f'Stored default did not actually resolve to company B for {attempt_model._name}')
        outcome = rejected(
            f'foreign_company_from_stored_default:{attempt_model._name}',
            lambda: attempt_model.create(vals),
            (AccessError,),
        )
        require(not env[attempt_model._name].search_count([(key, '=', vals[key])]),
                f'Stored default attempt created a forbidden synthetic row: {attempt_model._name}')
        checks.append({**outcome, 'resolved_default_company': company_b.id, 'selected_company': company_a.id,
                       'forbidden_rows_found': 0})
    updated = BUSINESS + ' Renamed Asset'
    local.write({'state': 'active', 'purchase_amount': 132.50, 'name': updated})
    require(local.state == 'active' and local.purchase_amount == 132.50 and local.name == updated,
            'Allowed backend update failed')
    checks.append(rejected('active_to_draft', lambda: local.write({'state': 'draft'}), forbidden))
    local.write({'state': 'retired'})
    require(local.state == 'retired', 'Allowed backend retirement failed')
    checks.append(rejected('retired_to_active', lambda: local.write({'state': 'active'}), forbidden))
    second = a.create(dict(local_values, reference=BUSINESS + '-overwrite'))
    checks.append(rejected('duplicate_reference_write', lambda: second.write({'reference': local.reference}), uniqueness))
    require(set(a.search([('id', 'in', [local.id, foreign.id])]).ids) == {local.id}, 'Company A scope leaked a record')
    require(set(b.search([('id', 'in', [local.id, foreign.id])]).ids) == {foreign.id}, 'Company B scope leaked a record')
    return {
        'status': 'PASS',
        'installed_module': installed_module(),
        'business': 'direct ORM through authorized ordinary users',
        'rejections': checks,
        'allowed': ['create_draft', 'read_same_company', 'write_name_and_amount', 'activate', 'retire',
                    'same_reference_in_different_companies', 'company_isolated_search'],
        'ui': inspect_views(a, outside),
    }


def capture_snapshot():
    assets = env[ASSET].search([('reference', '=like', PREFIX + '%')], order='id')
    categories = env[CATEGORY].search([('name', '=like', PREFIX + '%')], order='id')
    users = env['res.users'].search([('login', '=like', PREFIX + '%')], order='id')
    companies = env['res.company'].search([('name', '=like', PREFIX + '%')], order='id')
    controls = env['ir.model.data'].search([
        ('module', '=', MODULE), ('model', 'in', [
            'res.groups', 'ir.access', 'ir.ui.view', 'ir.ui.menu', 'ir.actions.act_window',
        ]),
    ], order='model, name')
    require(len(assets) == 6 and len(categories) == 2 and len(companies) == 2 and len(users) == 2,
            'Nonempty synthetic record set or permissions fixtures are incomplete')
    role = env.ref(GROUP)
    scope_a, scope_b = companies
    operator = one(users.filtered(lambda u: u.login.endswith('-operator')), 'Operator identity not stable')
    outsider = one(users.filtered(lambda u: u.login.endswith('-unassigned')), 'Outsider identity not stable')
    models_a = scoped(ASSET, operator, [scope_a])
    models_b = scoped(ASSET, operator, [scope_b])
    ids_a = assets.filtered(lambda asset: asset.company_id == scope_a).ids
    ids_b = assets.filtered(lambda asset: asset.company_id == scope_b).ids
    exact_a = models_a.search([('id', 'in', assets.ids)], order='id').ids
    exact_b = models_b.search([('id', 'in', assets.ids)], order='id').ids
    require(ids_a == exact_a and ids_b == exact_b, 'Persisted records leaked to the other company')
    scoped_outsider = scoped(ASSET, outsider, [scope_a])
    sample_a = models_a.browse(ids_a[0])
    sample_b = models_b.browse(ids_b[0])
    denials = [
        rejected('persisted_unauthorized_read', lambda: scoped_outsider.browse(sample_a.id).read(['name']), (AccessError,)),
        rejected('persisted_unassigned_create', lambda: scoped_outsider.create(asset_values(
            sample_a.company_id, sample_a.category_id, operator, PREFIX + '-unassigned-probe')), (AccessError,)),
        rejected('persisted_other_company_read', lambda: models_a.browse(sample_b.id).read(['name']), (AccessError,)),
        rejected('persisted_unauthorized_delete', sample_a.unlink, (AccessError,)),
        rejected('persisted_duplicate_in_company', lambda: models_a.create(asset_values(
            sample_a.company_id, sample_a.category_id, operator, sample_a.reference)),
            (UniqueViolation, ValidationError)),
    ]
    writable = sample_a.has_access('write')
    readable = sample_a.has_access('read')
    creatable = models_a.has_access('create')
    require(writable and readable and creatable, 'Old asset user lost a permitted operation')
    require(sample_a.read(['name'])[0]['name'] == sample_a.name, 'Existing user cannot read a persisted asset')
    sample_a.write({'name': sample_a.name})

    class UndoPermittedCreateProbe(Exception):
        pass

    try:
        with env.cr.savepoint():
            probe = models_a.create(asset_values(sample_a.company_id, sample_a.category_id, operator,
                                                 PREFIX + '-permitted-probe'))
            require(probe.state == 'draft', 'Existing user cannot create a Draft asset')
            raise UndoPermittedCreateProbe()
    except UndoPermittedCreateProbe:
        pass
    require(not models_a.search_count([('reference', '=', PREFIX + '-permitted-probe')]),
            'Create-permission probe leaked into the persistence dataset')
    states = [rec.state for rec in assets]
    require(set(states) == {'draft', 'active', 'retired'} and states.count('draft') == 2 and
            states.count('active') == 2 and states.count('retired') == 2, 'Persistence test data does not cover all states')
    def asset_rows(rows):
        return [
            {
                'id': rec.id, 'name': rec.name, 'reference': rec.reference, 'state': rec.state,
                'company_id': rec.company_id.id, 'category_id': rec.category_id.id,
                'currency_id': rec.currency_id.id, 'purchase_date': str(rec.purchase_date),
                'purchase_amount': f'{rec.purchase_amount:.2f}',
                'responsible_user_id': rec[responsible_field(rec)].id,
            }
            for rec in rows
        ]

    def category_rows(rows):
        return [{'id': rec.id, 'name': rec.name, 'company_id': rec.company_id.id} for rec in rows]

    all_assets = env[ASSET].search([], order='id')
    all_categories = env[CATEGORY].search([], order='id')
    result = {
        'assets': asset_rows(assets),
        'all_module_rows': {
            'assets': asset_rows(all_assets),
            'categories': category_rows(all_categories),
        },
        'companies': [{'id': rec.id, 'name': rec.name, 'currency_id': rec.currency_id.id} for rec in companies],
        'categories': category_rows(categories),
        'users': [
            {'id': user.id, 'login': user.login, 'company_ids': sorted(user.company_ids.ids),
             'in_asset_group': user.has_group(GROUP)}
            for user in users
        ],
        'xml_ids': [
            {'xml_id': row.complete_name, 'model': row.model, 'database_id': row.res_id} for row in controls
        ],
        'permissions': {'group_id': role.id, 'operator_create': creatable, 'operator_read': readable,
                        'operator_write': writable, 'operator_create_probe_rolled_back': True,
                        'company_a_visible_ids': exact_a,
                        'company_b_visible_ids': exact_b, 'denials': denials},
    }
    require(any(row.model == 'ir.access' for row in controls), 'Runtime did not register asset access declarations')
    return {'status': 'PASS', 'installed_module': installed_module(), 'asset_count': len(assets),
            'category_count': len(categories), 'company_count': len(companies),
            'all_module_assets': len(all_assets), 'all_module_categories': len(all_categories),
            'user_count': len(users), 'snapshot': result}


def installed_module():
    module = one(env['ir.module.module'].search([('name', '=', MODULE)]), 'Native addon metadata is incomplete')
    require(module.state == 'installed', 'Native addon is not installed')
    return {'name': module.name, 'state': module.state, 'latest_version': module.latest_version}


def persistence_seed():
    require(not env[ASSET].search_count([('reference', '=like', PREFIX + '%')]), 'Unexpected previous synthetic upgrade data')
    companies, operator, _, categories = seed_environment(PREFIX)
    for company_no, (company, category) in enumerate(zip(companies, categories)):
        model = scoped(ASSET, operator, [company])
        for idx, state in enumerate(['draft', 'active', 'retired']):
            values = asset_values(company, category, operator, f'{PREFIX}-{idx}', amount=100 * (company_no + 1) + .25 * (idx + 1))
            asset = model.create(values)
            if state != 'draft':
                asset.write({'state': 'active'})
            if state == 'retired':
                asset.write({'state': 'retired'})
    result = capture_snapshot()
    env.cr.commit()
    return result


def main():
    require(env.cr.dbname.startswith(EXPECTED_DB_PREFIX), 'Refusing to test outside the dedicated Phase 6.1 database')
    operate = {'business': business_checks, 'seed': persistence_seed, 'after': capture_snapshot}
    mode = os.environ['EOC_QA_OPER']
    result = operate[mode]()
    print('EOC_QA_EVIDENCE=' + json.dumps(result, sort_keys=True), flush=True)


main()
