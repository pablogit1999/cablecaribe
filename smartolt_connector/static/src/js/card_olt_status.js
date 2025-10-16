/** @odoo-module **/

import { Component, useState, onWillStart } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";

export class OLTStatusCard extends Component {
    static template = "smartolt_connector.CardOLTStatus";
    static props = {};

    setup() {
        this.orm = useService("orm");
        this.rpc = useService("rpc");
        this.state = useState({
            selectedOLT: null,
            olts: [],
            data: null,
            loading: false,
        });

        onWillStart(async () => {
            await this.loadOLTs();
        });
    }

    async loadOLTs() {
        try {
            // Consultamos el modelo 'smartolt.olt' con los campos deseados
            const olts = await this.orm.searchRead(
                "smartolt.olt",
                [], // dominio: vacío = todos
                ["id", "name", "ip", "olt_hardware_version","image_url"] // campos a traer
            );
            this.state.olts = olts;
        } catch (error) {
            console.error("Error cargando OLTs:", error);
        }
    }

    async fetchOLTData() {
        if (!this.state.selectedOLT) return;
        this.state.loading = true;
        try {
            const result = await this.rpc("/smartolt/dashboard/data", {});
            this.state.data = Array.isArray(result)
                ? result[0]
                : result;
        } finally {
            this.state.loading = false;
        }
    }

    onChangeOLT(ev) {
        const id = parseInt(ev.target.value);
        this.state.selectedOLT = this.state.olts.find(o => o.id === id);
        this.fetchOLTData();
    }
}


