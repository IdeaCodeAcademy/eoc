{
    'name': 'EOC Demo Asset Register',
    'summary': 'Register synthetic assets and exercise their lifecycle',
    'description': 'Synthetic asset lifecycle and multi-company evaluation fixture for Everything Odoo Code.',
    'version': '20.0.1.0.0',
    'category': 'Operations',
    'author': 'Everything Odoo Code',
    'license': 'LGPL-3',
    'depends': ['base'],
    'data': [
        'security/asset_register_groups.xml',
        'security/ir.access.csv',
        'views/asset_views.xml',
    ],
    'application': True,
}
