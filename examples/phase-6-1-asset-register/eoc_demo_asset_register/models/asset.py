from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError


_ALLOWED_TRANSITIONS = (('draft', 'active'), ('active', 'retired'))


class DemoAsset(models.Model):
    _name = 'eoc.demo.asset'
    _description = 'Demo Registered Asset'
    _order = 'reference, id'
    _check_company_auto = True

    name = fields.Char(string='Asset Name', required=True)
    reference = fields.Char(string='Asset Reference', required=True, copy=False)
    category = fields.Char(string='Asset Category', required=True)
    responsible_id = fields.Many2one(
        'res.users', string='Responsible User', required=True, check_company=True,
        default=lambda self: self.env.user, ondelete='restrict',
    )
    purchase_date = fields.Date(required=True)
    purchase_amount = fields.Monetary(required=True, default=0.0)
    currency_id = fields.Many2one(
        'res.currency', required=True, compute='_compute_currency_id', store=True,
        readonly=False, precompute=True, ondelete='restrict',
    )
    company_id = fields.Many2one(
        'res.company', required=True, default=lambda self: self.env.company,
        ondelete='restrict', index=True,
    )
    state = fields.Selection(
        [('draft', 'Draft'), ('active', 'Active'), ('retired', 'Retired')],
        string='Status', required=True, default='draft', readonly=True, copy=False,
    )

    _unique_company_reference = models.Constraint(
        'UNIQUE (company_id, reference)',
        'The asset reference must be unique within its company.',
    )
    _nonnegative_purchase_amount = models.Constraint(
        'CHECK (purchase_amount >= 0)',
        'The purchase amount cannot be negative.',
    )

    @api.depends('company_id')
    def _compute_currency_id(self):
        for asset in self:
            asset.currency_id = asset.company_id.currency_id

    def _prepare_create_values(self, vals_list):
        prepared_values = super()._prepare_create_values(vals_list)
        allowed_companies = set(self.env.companies.ids)
        for values in prepared_values:
            if values.get('company_id') not in allowed_companies:
                raise AccessError(self.env._('Select an allowed company for the new asset.'))
            if values['state'] != 'draft':
                raise ValidationError(self.env._('New assets must start in Draft.'))
            self._validate_unrounded_purchase_amount(values.get('purchase_amount'))
        return prepared_values

    def _validate_unrounded_purchase_amount(self, amount):
        if float(amount or 0) < 0:
            raise ValidationError(self.env._('The purchase amount cannot be negative.'))

    def write(self, vals):
        if self and vals.keys() & {'state', 'company_id', 'purchase_amount'}:
            self.check_access('write')
            if 'company_id' in vals and any(asset.company_id.id != vals['company_id'] for asset in self):
                raise UserError(self.env._('A registered asset must stay in its original company.'))
            if 'state' in vals:
                self.lock_for_update()
                self.invalidate_recordset(['state'])
                if any((asset.state, vals['state']) not in _ALLOWED_TRANSITIONS for asset in self):
                    raise UserError(self.env._('Use Draft to Active or Active to Retired.'))
            if 'purchase_amount' in vals:
                self._validate_unrounded_purchase_amount(vals['purchase_amount'])
        return super().write(vals)

    def action_activate(self):
        return self.write({'state': 'active'})

    def action_retire(self):
        return self.write({'state': 'retired'})
