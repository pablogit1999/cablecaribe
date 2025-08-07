# Copyright 2025 Manexware S.A.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

{
    "name": "Cashbox management",
    "summary": "Introduces concept cashbox and accounting journal sessions",
    "version": "17.0.1.0.0",
    "category": "Accounting",
    "website": "www.manexware.com",
    "author": "Manuel Vega",
    "license": "AGPL-3",
    "depends": ["account_payment_group",],
    "demo": [
        'demo/cashbox_demo.xml',
    ],
    "data": [
        'security/cashbox_security.xml',
        'security/ir.model.access.csv',
        'views/account_cashbox_session.xml',
        'views/account_cashbox.xml',
        'views/res_users_views.xml',
        'views/account_payment.xml',
        'views/cashbox_menu.xml',
        'wizards/account_cashbox_payment_import.xml',
        'wizards/cashbox_wizards_views.xml',
        ],
    "installable": True,
    "application": False,
}
