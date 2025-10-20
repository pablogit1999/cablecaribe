{
    'name': 'Manexware Odoo API GTI Subscription Installment',
    'version': '17.0.1.0.0',
    'license': 'LGPL-3',
    'category': 'Extra Tools',

    'author': 'Manexware S.A.',
    'website': 'https://manexware.com/',

    'images': [
        'static/description/cover.png',
        'static/description/icon.png',
    ],

    'depends': ['mail', 'product', 'cr_electronic_invoice',
                'sale_subscription', 'account', 'smartolt_connector',
                'sale_subscription_isp'],

    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
    ],

    'installable': True,
}
