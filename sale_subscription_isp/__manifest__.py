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
    'depends': ['sale_subscription', 'smartolt_connector', 'cablecaribe', 'industry_fsm', 'stock', 'queue_job'],
    'data': [
        'security/ir.model.access.csv',
        'data/cable_caribe_quintil_data.xml',
        'data/ir_sequence.xml',
        'data/cron_installment.xml',
        'views/account_journal_inherit_view.xml',
        'views/cable_caribe_quintil_views.xml',
        'views/smartolt_plan_views.xml',
        'views/sale_order_views.xml',
        'views/account_move_views.xml',
        'views/subscription_installment_views.xml',
        'views/subscription_promotion_view.xml',
        'views/res_partner.xml',
        'wizard/subscription_quick_create_views.xml',
        'views/subscription_menu.xml',
        'views/salespeople_views.xml',
        'views/salespeople_menu.xml',
        'views/product_view.xml',
        'views/res_config_settings_views.xml',
        'wizard/wizard_contracts_to_cut_views.xml',
        'wizard/wizard_aged_balance_views.xml',
        "wizard/wizard_contracts_inventory.xml",
        'wizard/mass_cut_config_wizard_views.xml',

    ],
    "assets": {
        "web.assets_backend": [],
    },
}
