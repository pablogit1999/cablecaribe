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
    "depends": ["cr_electronic_invoice", "hr", "queue_job"],
    "data": [
        "data/ir_cron.xml",
        "views/res_partner.xml",
        "report/sale_report_internet_contract.xml",
        "report/sale_report_actions.xml",
    ],
    "cloc_exclude": [
        "./**/*",
    ],
}
