from psycopg2.errors import UniqueViolation

from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged
from odoo.tools import mute_logger


@tagged('post_install', '-at_install')
class TestAssetRegister(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company_a = cls.env['res.company'].create({
            'name': 'Fixture Company A', 'currency_id': cls.env.ref('base.USD').id,
        })
        cls.company_b = cls.env['res.company'].create({
            'name': 'Fixture Company B', 'currency_id': cls.env.ref('base.EUR').id,
        })
        cls.operator = new_test_user(
            cls.env, login='eoc_asset_operator',
            groups='eoc_demo_asset_register.group_asset_register_user',
            company_id=cls.company_a.id, company_ids=[Command.set([cls.company_a.id, cls.company_b.id])],
        )
        cls.unassigned_user = new_test_user(
            cls.env, login='eoc_asset_unassigned', groups='base.group_user',
            company_id=cls.company_a.id, company_ids=[Command.set([cls.company_a.id])],
        )
        cls.foreign_user = new_test_user(
            cls.env, login='eoc_asset_foreign', groups='base.group_user',
            company_id=cls.company_b.id, company_ids=[Command.set([cls.company_b.id])],
        )
        cls.Asset = cls.env['eoc.demo.asset'].with_user(cls.operator)
        cls.assets_a = cls.Asset.with_context(allowed_company_ids=[cls.company_a.id])
        cls.assets_b = cls.Asset.with_context(allowed_company_ids=[cls.company_b.id])
        cls.assets_both = cls.Asset.with_context(allowed_company_ids=[cls.company_a.id, cls.company_b.id])

    def _values(self, reference, **overrides):
        return {
            'name': 'Fixture Test Equipment',
            'reference': reference,
            'category': 'Equipment',
            'purchase_date': '2026-12-01',
            'purchase_amount': 123.45,
            **overrides,
        }

    def test_create_draft(self):
        asset = self.assets_a.create(self._values('CREATE'))
        self.assertEqual(asset.state, 'draft')
        self.assertEqual(asset.company_id, self.company_a)
        self.assertEqual(asset.responsible_id, self.operator)
        self.assertEqual(asset.currency_id, self.company_a.currency_id)
        self.assertEqual(asset.purchase_amount, 123.45)

    def test_currency_default_uses_the_asset_company(self):
        asset = self.assets_both.create(self._values('FOREIGN-CURRENCY', company_id=self.company_b.id))
        self.assertEqual(asset.currency_id, self.company_b.currency_id)
        asset.currency_id = self.company_a.currency_id
        self.assertEqual(asset.currency_id, self.company_a.currency_id)

    def test_require_draft_on_create(self):
        with self.assertRaises(ValidationError):
            self.assets_a.create(self._values('CREATE-ACTIVE', state='active'))
        with self.assertRaises(ValidationError):
            self.assets_a.with_context(default_state='retired').create(self._values('CREATE-RETIRED'))
        self.assertFalse(self.assets_a.search([('reference', 'in', ['CREATE-ACTIVE', 'CREATE-RETIRED'])]))

    def test_state_transitions(self):
        asset = self.assets_a.create(self._values('LIFECYCLE'))
        with self.assertRaises(UserError):
            asset.action_retire()
        self.assertEqual(asset.state, 'draft')
        asset.action_activate()
        self.assertEqual(asset.state, 'active')
        with self.assertRaises(UserError):
            asset.action_activate()
        asset.action_retire()
        self.assertEqual(asset.state, 'retired')
        with self.assertRaises(UserError):
            asset.action_activate()
        with self.assertRaises(UserError):
            asset.write({'state': 'draft'})
        self.assertEqual(asset.state, 'retired')

    def test_direct_and_batch_state_writes(self):
        first, second = self.assets_a.create([self._values('BATCH-1'), self._values('BATCH-2')])
        first.write({'state': 'active'})
        with self.assertRaises(UserError):
            (first | second).write({'state': 'retired'})
        self.assertEqual(first.state, 'active')
        self.assertEqual(second.state, 'draft')

    def test_nonnegative_amount_on_create_and_write(self):
        asset = self.assets_a.create(self._values('ZERO', purchase_amount=0))
        for amount in (-10, -0.0001):
            with self.subTest(amount=amount):
                with self.assertRaises(ValidationError):
                    self.assets_a.create(self._values('NEGATIVE', purchase_amount=amount))
                with self.assertRaises(ValidationError):
                    asset.write({'purchase_amount': amount})
        self.assertEqual(asset.purchase_amount, 0)

    def test_reference_unique_per_company(self):
        first = self.assets_a.create(self._values('SHARED'))
        second = self.assets_b.create(self._values('SHARED'))
        self.assertNotEqual(first.id, second.id)
        with self.assertRaises(UniqueViolation), self.cr.savepoint(), mute_logger('odoo.sql_db'):
            self.assets_a.create(self._values('SHARED'))
        other = self.assets_a.create(self._values('OTHER'))
        with self.assertRaises(UniqueViolation), self.cr.savepoint(), mute_logger('odoo.sql_db'):
            other.write({'reference': 'SHARED'})
            other.flush_recordset(['reference'])
        self.assertEqual(other.reference, 'OTHER')
        self.assertEqual(len(self.assets_both.search([('reference', '=', 'SHARED')])), 2)

    def test_company_scope_applies_to_reads_writes_and_creation(self):
        local = self.assets_a.create(self._values('VISIBLE'))
        foreign = self.assets_b.create(self._values('HIDDEN'))
        self.assertEqual(self.assets_a.search([('id', 'in', [local.id, foreign.id])]), local)
        remote_id_in_a = self.assets_a.browse(foreign.id)
        with self.assertRaises(AccessError):
            remote_id_in_a.read(['name'])
        with self.assertRaises(AccessError):
            remote_id_in_a.write({'name': 'Outside permitted company'})
        with self.assertRaises(AccessError):
            remote_id_in_a.action_activate()
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.assets_a.create(self._values('CREATE-FOREIGN', company_id=self.company_b.id))
        self.assertFalse(self.assets_b.search([('reference', '=', 'CREATE-FOREIGN')]))
        with self.assertRaises(UserError):
            local.with_context(allowed_company_ids=[self.company_a.id, self.company_b.id]).write({
                'company_id': self.company_b.id,
            })
        self.assertEqual(local.company_id, self.company_a)

    def test_responsible_user_company_consistency(self):
        with self.assertRaises(UserError), self.cr.savepoint():
            self.assets_a.create(self._values('INELIGIBLE-RESPONSIBLE', responsible_id=self.foreign_user.id))
        self.assertFalse(self.assets_a.search([('reference', '=', 'INELIGIBLE-RESPONSIBLE')]))

    def test_access_rights_require_group_and_do_not_grant_unlink(self):
        asset = self.assets_a.create(self._values('ROLE'))
        unassigned_assets = self.assets_a.with_user(self.unassigned_user)
        with self.assertRaises(AccessError):
            unassigned_assets.search([])
        with self.assertRaises(AccessError):
            unassigned_assets.create(self._values('ROLE-DENIED'))
        with self.assertRaises(AccessError):
            asset.unlink()

    def test_views_action_and_menu_load(self):
        for mode in ('list', 'form', 'search'):
            with self.subTest(mode=mode):
                view = self.env.ref(f'eoc_demo_asset_register.view_asset_{mode}')
                self.assertEqual(view.type, mode)
                self.assertTrue(self.assets_a.get_view(view.id, view_type=mode)['arch'])
        action = self.env.ref('eoc_demo_asset_register.action_asset_register')
        menu = self.env.ref('eoc_demo_asset_register.menu_asset_register')
        self.assertEqual(action.res_model, self.Asset._name)
        self.assertEqual(action.view_mode, 'list,form')
        self.assertEqual(menu.action, action)
