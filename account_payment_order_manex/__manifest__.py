# -*- coding: utf-8 -*-
# Copyright 2025 Manexware S.A.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

{
    'name': "account_payment_order_manex",

    'summary': "Gestiona ordenes de pagos a proveedores",

    'description': """
        Facilita la gestión de ordenes de pagos a proveedores, permitiendo crear, 
        aprobar y realizar pagos de facturas de manera eficiente, con 
        control sobre el estado de las órdenes y la conciliación bancaria.
    """,

    "version": "17.0.1.0.1",
    'author': 'Manexware S.A.',
    'company': 'Manexware S.A.',
    'website': 'https://manexware.com',
    'category': 'Banking addons',
    'license': 'LGPL-3',
    'contributors': [
        'Enrique Pérez <enrique.perez@manexware.com>',
        'Manuel Vega <manuel.vega@manexware.com>',
    ],

    # any module necessary for this one to work correctly
    'depends': ['base', 'account_payment_order'],

    # always loaded
    'data': [
        # 'security/ir.model.access.csv',
        'views/account_payment_order_manex_views.xml',
    ],
    # only loaded in demonstration mode
    'demo': [
        'demo/demo.xml',
    ],
}

