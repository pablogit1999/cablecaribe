# -*- coding: utf-8 -*-
{
    'name': "Cruce de Facturas",

    "license": "OPL-1",

    'author': "Manexware S.A.",
    'website': "https://www.manexware.com",
    "price": "19.99",
    "currency": "USD",
    "support": 'soporte@manexware.com',

    'category': 'Accounting/Accounting',
    "version": "17.0.1.0.0",

    'depends': ['account'],

    'data': [
        'security/ir.model.access.csv',
        'views/account_move.xml',
        'wizard/invoice_conciliation_wizard.xml'
    ],
    "installable": True,
    "application": False,
}
