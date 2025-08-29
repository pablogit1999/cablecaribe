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
    "depends": ["cr_electronic_invoice", "hr", "sale_subscription"],
    "data": [
        "views/res_partner.xml",
        "views/sale_order.xml"
    ],
    "cloc_exclude": [
        "./**/*",
    ],
}
