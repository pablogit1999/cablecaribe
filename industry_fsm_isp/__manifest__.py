{
    "name": "Field Service ISP",
    "version": "17.0.0.2.0",
    "summary": "Gestiona ONUs instaladas en FSM y movimientos de stock",
    "category": "Services/Field Service",
    'description':"""
                   Extiende FSM (Field Service) para:
                   - Seleccionar ONUs instaladas por número de serie.
                   - Restringir selección a bodega asignada al técnico.
                   - Permitir que varios usuarios compartan la misma bodega.
                   - Al terminar el servicio, trasladar ONUs a bodega del cliente y registrar el contrato.
                      """,
    "author": "Manexware S.A.",
    "website": "https://www.manexware.com",
    "license": "LGPL-3",
    "depends": [
        'industry_fsm',
        'industry_fsm_sale',
        'sale_project',
        "incrementing_sequence_mixin",
        'sale_subscription_isp',
        "smartolt_connector",
        "stock",
    ],
    "data": [
        "data/sequence.xml",
        'data/ir_cron.xml',
        "security/ir.model.access.csv",
        'wizards/fsm_add_material.xml',
        "views/project_task_views.xml",
        "views/res_config_settings_views.xml",
        "views/task_reason_views.xml",
        "views/task_solution_views.xml",
        "views/stock_location_views.xml",
        "views/project_project_views.xml",
        "views/stock_picking_views.xml"
    ],
    "assets": {
        "web.assets_backend": [
            "industry_fsm_isp/static/src/js/geo_button.js",
            "industry_fsm_isp/static/src/xml/geo_button.xml",
        ],
    },
    "installable": True,
    "auto_install": False,
}
