# Copyright 2025 Manexware S.A.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

{
    'name': 'ISP Subscription Automation',
    'summary': """Automatiza activación y suspensión de servicios para ISP vía SmartOLT.
        Módulo para definir planes de ventas, con esta información se genera las lineas del pedido""",
    'version': '17.0.1.0.0',
    'license': 'AGPL-3',
    'author': 'Manexware S.A.',
    'category': 'Subscription',
    'website': 'www.manexware.com',
    'depends': ['sale', 'sale_subscription', 'smartolt_connector', 'account'],
    'data': [
        'security/ir.model.access.csv',
        'data/cc_isp_quintil_data.xml',
        'data/ir_sequence.xml',
        'data/cron_installment.xml',
        'views/account_journal_inherit_view.xml',
        'views/cc_isp_quintil_views.xml',
        'views/cc_isp_plan_views.xml',
        'views/sale_order_views.xml',
        'views/subscription_installment_views.xml',
        'views/subscription_quick_create_views.xml',
        'views/subscription_promotion_view.xml',
        'views/cc_isp_menu.xml',
        'views/res_partner.xml',
    ],
    'demo': [
    ],
}
