# -*- coding: utf-8 -*-
{
    'name': "Conciliación Bancaria",
    'summary': """
        Solución integral para una gestión financiera precisa y eficiente.
    """,
    'description': """
        Optimización del proceso financiero en Odoo mediante la automatización de la comparación de registros, 
        identificación de discrepancias, ajustes e integración con múltiples cuentas bancarias, junto con 
        reportes detallados.
    """,
    'author': 'Manexware S.A.',
    'company': 'Manexware S.A.',
    'website': 'https://www.manexware.com',
    "license": "OPL-1",
    "price": "29.99",
    "currency": "USD",
    "support": 'soporte@manexware.com',
    'category': 'Accounting/Accounting',
    "version": "17.0.1.0.0",
    'depends': ['account', 'report_xlsx'],
    'data': [
        'security/ir.model.access.csv',
        'views/account_reconciliation_views.xml',
        'views/res_config_settings_views.xml',
        'views/account_payment_views.xml',
        'wizard/account_payment_register_views.xml',
        'reports/report_account_reconciliation.xml',
        'reports/report_unidentified_account.xml',
        'reports/reports.xml',
    ],
    "installable": True,
    "application": False,
    "cloc_exclude": [
        "./**/*",
    ],
}
