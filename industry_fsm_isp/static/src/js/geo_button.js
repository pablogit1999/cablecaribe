/** @odoo-module **/

import { registry } from "@web/core/registry";
import { Component } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";

export class GeoButton extends Component {
    setup() {
        this.rpc = useService("rpc");
        this.notification = useService("notification");
    }

    async onClick() {
        if (!navigator.geolocation) {
            this.notification.add(
                "Tu navegador no soporta geolocalización.",
                { type: "danger" }
            );
            return;
        }

        const record = this.props.record;
        const taskId = record.resId;

        navigator.geolocation.getCurrentPosition(
            async (position) => {
                const lat = position.coords.latitude;
                const lng = position.coords.longitude;

                // ⬇⬇⬇ AQUÍ se escriben los campos de project.task ⬇⬇⬇
                await this.rpc("/web/dataset/call_kw", {
                    model: record.resModel,      // "project.task"
                    method: "write",
                    args: [[taskId], {
                        subs_partner_latitude: lat,
                        subs_partner_longitude: lng,
                    }],
                    kwargs: {},
                });

                this.notification.add(
                    "Coordenadas guardadas en la tarea.",
                    { type: "success" }
                );

                await record.load();  // refresca el formulario
            },
            (error) => {
                this.notification.add(
                    "No se pudo obtener la ubicación: " + error.message,
                    { type: "danger" }
                );
            }
        );
    }
}

GeoButton.template = "industry_fsm_isp.GeoButton";
export const GeoButtonWidget = {
    component: GeoButton,
};
registry.category("view_widgets").add("geo_button", GeoButtonWidget);

export class NewGeoButton extends Component {
    setup() {
        this.rpc = useService("rpc");
        this.notification = useService("notification");
    }

    async onClick() {
        if (!navigator.geolocation) {
            this.notification.add(
                "Tu navegador no soporta geolocalización.",
                { type: "danger" }
            );
            return;
        }

        const record = this.props.record;
        const taskId = record.resId;

        navigator.geolocation.getCurrentPosition(
            async (position) => {
                const lat = position.coords.latitude;
                const lng = position.coords.longitude;

                // ⬇⬇⬇ AQUÍ se escriben los campos de project.task ⬇⬇⬇
                await this.rpc("/web/dataset/call_kw", {
                    model: record.resModel,      // "project.task"
                    method: "write",
                    args: [[taskId], {
                        new_partner_latitude: lat,
                        new_partner_longitude: lng,
                    }],
                    kwargs: {},
                });

                this.notification.add(
                    "Coordenadas guardadas en la tarea.",
                    { type: "success" }
                );

                await record.load();  // refresca el formulario
            },
            (error) => {
                this.notification.add(
                    "No se pudo obtener la ubicación: " + error.message,
                    { type: "danger" }
                );
            }
        );
    }
}

NewGeoButton.template = "industry_fsm_isp.GeoButton";
export const NewGeoButtonWidget = {
    component: NewGeoButton,
};
registry.category("view_widgets").add("new_geo_button", NewGeoButtonWidget);