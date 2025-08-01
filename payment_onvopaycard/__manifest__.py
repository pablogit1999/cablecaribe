# -*- coding: utf-8 -*-
# Desarrollado por FacturaOdooCR.com

{
    'name': "ONVO PAY - Tarjetas (Costa Rica)",
    "version": "17.0.1.0.0",
    'summary': """
        Realice el cobro de sus ventas o pagos de facturas utilizando tarjetas Visa, Mastercard o American Express
    """,
    'license': "OPL-1",
    'currency': "USD",
    'price': 850.00,
    'support': "soporte@facturaodoocr.com",
    'description': """
Description
-----------
    - ONVOPAY - Tarjetas VISA, MasterCard y American Express 
    """,
    'author': "FacturaOdooCR.com <info@facturaodoocr.com>",
    'website': "https://facturaodoocr.com/",
    'live_test_url': "https://demo.facturaodoocr.com/",
    'category': 'Payment',
    'depends': ['l10n_cr','payment','website_sale'],
    'data': [
        'views/account_move_views.xml',
        'views/payment_acquirer_view.xml',
        'views/payment_transaction_view.xml',
        'views/payment_views.xml',
        'views/payment_token_views.xml',
        'views/report_invoice.xml',
        'views/res_company_views.xml',
        'data/email.xml',
        'data/ir_cron_data.xml',
        'data/mail_template_data.xml',
        'data/payment_acquirer_data.xml',
    ],
    'demo': [
    ],
    'images': ['static/description/icon.png'],
    'qweb': [],
    'installable': True,
    'auto_install': False,
    'application': False,
    'assets': {
        'web.assets_frontend': [
            'payment_onvopaycard/static/src/js/payment_form.js',
            'payment_onvopaycard/static/src/js/payment_portal.js',
        ],
    },
    'uninstall_hook': 'uninstall_hook',
}














