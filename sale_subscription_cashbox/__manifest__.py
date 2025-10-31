{
    'name': 'Cashbox ISP',
    'version': '17.0.1.0.0',
    'summary': 'Caja Chica para cobros de planes ISP',
    'description': 'Caja Chica para cobros de planes ISP',
    'category': 'sales',
    'author': 'Manexware S.A.',
    'website': 'www.manexware.com',
    'license': 'GPL-3',
    'depends': ['base', 'payment', 'account', 'sale_subscription_isp'],
    'data': [
        'data/ir_sequence.xml',
        'security/security.xml',
        'security/ir.model.access.csv',
        'security/ir_rule.xml',
        'wizard/cashbox_close_wizard_view.xml',
        'wizard/cashbox_sale_wizard.xml',
        'wizard/subscription_installment_wizard_views.xml',
        'reports/cashbox_session_report.xml',
        'reports/cashbox_session_template.xml',
        'views/cashbox_session_views.xml',
        'views/cashier_journal_views.xml',
        'views/account_move_views.xml',
        'views/menus.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'sale_subscription_cashbox/static/src/css/cashbox.css',
            'cashbox_service/static/src/js/cashbox_session_graph.js',
            'cashbox_service/static/src/xml/cashbox_session_graph_widget.xml',
        ],
    },
    'demo': [''],
    'installable': True,
    'auto_install': False,
    'external_dependencies': {
        'python': [],
    }
}
