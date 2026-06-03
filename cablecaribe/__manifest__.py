{

    "name": "Cable Caribe customizations",

    "summary": """""",

    "description": """

Personalizaciones para la integración de Cable Caribe con Odoo.

""",

    "author": "Manexware S.A",

    "website": "https://www.manexware.com/",

    "support": "soporte@manexware.com",

    "license": "OPL-1",

    "category": "Other",

    "version": "17.0.1.0.1",

    "depends": ["cr_electronic_invoice", "hr", "queue_job", 'industry_fsm'],

    "data": [

        "security/group_cablecaribe_tecnicos.xml",

        "security/ir.model.access.csv",

        "security/ir_rule_tecnicos.xml",

        "data/ir_cron.xml",

        "views/res_partner.xml",

        "views/account_move.xml",

        "views/res_partner_zone_views.xml",

        "report/sale_report_internet_contract.xml",

        "report/sale_report_actions.xml",

    ],

    "cloc_exclude": [

        "./**/*",

    ],

}