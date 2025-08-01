# Copyright 2025 Manexware S.A. (https://www.manexware.com).
# @author Manuel vega Ulloa <manuel.vega@manexware.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

{
    "name": "Sms SNGCR",
    "summary": "Send sms using SNGCR",
    "version": "17.0.1.0.0",
    "category": "SMS",
    "website": "https://manexware.com",
    "author": "Manexware S.A.",
    "maintainers": ["mangrovex"],
    "license": "AGPL-3",
    "application": False,
    "installable": True,
    "depends": ["sms", "iap_alternative_provider"],
    "data": [
        "views/iap_account_view.xml",
        # "views/sms_sms_view.xml",
    ],
    "demo": [],
    "qweb": [],
}
