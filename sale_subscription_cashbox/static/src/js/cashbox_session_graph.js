/** @odoo-module **/

import { registry } from "@web/core/registry";
import { Component } from "@odoo/owl";
import { loadJS } from "@web/core/assets";

export class CashboxSessionGraph extends Component {
    async setup() {
        await loadJS("https://cdn.jsdelivr.net/npm/chart.js");
    }

    mounted() {
        const data = JSON.parse(this.el.dataset.data);
        const paymentsData = data.payments_by_method || [];
        const difference = data.cashbox_difference || 0;

        // Gráfico de barras para pagos por método
        const ctxBar = this.el.querySelector(".o_cashbox_chart_bar");
        new Chart(ctxBar, {
            type: "bar",
            data: {
                labels: paymentsData.map(d => d.method),
                datasets: [{
                    label: "Pagos",
                    data: paymentsData.map(d => d.total),
                    backgroundColor: "#36A2EB",
                }]
            },
            options: {
                responsive: true,
                plugins: { legend: { display: false } }
            }
        });

        // Gráfico gauge tipo barra horizontal para diferencia
        const ctxGauge = this.el.querySelector(".o_cashbox_chart_gauge");
        const maxAbs = Math.max(Math.abs(difference), 100);
        const color = difference < 0 ? 'red' : (difference > 0 ? 'green' : 'gray');
        new Chart(ctxGauge, {
            type: 'bar',
            data: {
                labels: ['Diferencia'],
                datasets: [{
                    label: 'Diferencia',
                    data: [Math.abs(difference)],
                    backgroundColor: color,
                    borderRadius: 5,
                }]
            },
            options: {
                indexAxis: 'y',
                scales: {
                    x: {
                        min: 0,
                        max: maxAbs * 1.1,
                        display: false,
                    },
                    y: {
                        display: false,
                    }
                },
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        callbacks: {
                            label: () => `Diferencia: ${difference.toFixed(2)}`
                        }
                    }
                },
                responsive: true,
                animation: false,
            }
        });
    }
}

registry.category("fields").add("cashbox_session_graph", CashboxSessionGraph);