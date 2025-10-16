
/** @odoo-module **/

import { Component, useState } from "@odoo/owl";

export class KPICard extends Component {
    static template = "smartolt_connector.CardKPIs";
    static props = {};
    setup() {
        this.state = useState({ waiting: 0, online: 0, offline: 0, low_signals: 0 });
    }
}
