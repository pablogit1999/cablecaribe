# -*- coding: utf-8 -*-
{
    'name': "Smart OLT Connector",
    'summary': """Integración completa de SmartOLT con Odoo""",
    'description': """Integración completa de SmartOLT con Odoo (OLT, Cards, PON, Uplinks, ONUs, Zonas, VLANs, ODBs,
                        CATV, IPTV, Speed Profiles, Billing, WAN/WiFi/Ethernet, TR-069/VoIP)
                        Integración SmartOLT con OCA Field Service (FSM): órdenes de instalación, migración, corte, 
                        reconexión y soporte""",
    'author': "Manexware S.A.",
    'website': "https://www.manexware.com",
    'category': 'Telecom/ISP',
    "version": "17.0.1.0.0",
    'license': 'LGPL-3',
    'depends': ['base', 'web', 'mail', 'web_field_json'],
    'data': [
        # "data/ir_cron.xml",

        'security/ir.model.access.csv',

        'views/res_company_views.xml',
        'views/olt_views.xml',
        "views/vlan_views.xml",
        "views/zone_views.xml",
        "views/odb_views.xml",
        'views/onu_type_views.xml',
        "views/pon_port_views.xml",
        "views/onu_views.xml",
        "views/card_views.xml",
        "views/uplink_views.xml",
        "views/ethernet_views.xml",
        "views/catv_views.xml",
        "views/iptv_views.xml",
        "views/speed_profile_views.xml",
        "views/billing_views.xml",

        'wizards/wizard_unconfigured_onu.xml',
        'wizards/wizard_configured_onu.xml',

        'views/smartolt_menu.xml',
    ],
    'demo': [],
    "assets": {
        "web.assets_backend": [
            "smartolt_connector/static/src/js/dashboard_main.js",
            "smartolt_connector/static/src/js/card_kpis.js",
            "smartolt_connector/static/src/js/card_network_status.js",
            "smartolt_connector/static/src/js/card_onu_authorizations.js",
            "smartolt_connector/static/src/js/card_olt_status.js",
            "smartolt_connector/static/src/js/card_info_feed.js",
            "smartolt_connector/static/src/js/card_pon_outage.js",
            "smartolt_connector/static/src/xml/dashboard_main.xml",
            "smartolt_connector/static/src/xml/*.xml",
            "smartolt_connector/static/src/css/dashboard.css"
        ],
    },
    'installable': True,
    'application': True,
}
