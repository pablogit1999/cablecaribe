
/** @odoo-module **/

import { Component } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { KPICard } from "./card_kpis";
import { NetworkStatusCard } from "./card_network_status";
import { ONUAuthorizationsCard } from "./card_onu_authorizations";
import { OLTStatusCard } from "./card_olt_status";
import { InfoFeedCard } from "./card_info_feed";
import { PONOutageCard } from "./card_pon_outage";

export class SmartOLTDashboard extends Component {
    static components = { KPICard, NetworkStatusCard, ONUAuthorizationsCard, OLTStatusCard, InfoFeedCard, PONOutageCard };
    static props = { action: Object, actionId: { type: Number, optional: true }, className: { type: String, optional: true } };
}

SmartOLTDashboard.template = "smartolt_connector.DashboardMain";
registry.category("actions").add("smartolt_connector.client_action", SmartOLTDashboard);
