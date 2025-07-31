 /** @odoo-module */

import { usePos } from "@point_of_sale/app/store/pos_hook";
import { useService } from "@web/core/utils/hooks";
import { useRef, useState, onWillStart, Component, onMounted } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { AbstractAwaitablePopup } from "@point_of_sale/app/popup/abstract_awaitable_popup";
import { ProductScreen } from "@point_of_sale/app/screens/product_screen/product_screen";
import { ErrorPopup } from "@point_of_sale/app/errors/popups/error_popup";

export class TaxesTypePopup extends AbstractAwaitablePopup {
    static template = "bi_pos_dynamic_taxes.TaxesTypePopup";
    static defaultProps = {
        confirmText: _t("Ok"),
        cancelText: _t("Cancel"),
        title: _t("Confirm?"),
        body: "",
    };
    setup() {
        super.setup(...arguments);
        this.pos = usePos();
        this.popup = useService("popup");
        let order = this.pos.get_order();
        this.state = useState({ highlighted_tax: []});
        // onMounted(() => this._mounted());
        onMounted(() => this.enter());
    }
    enter(){
        var selected_orderline = this.pos.get_order().get_selected_orderline();
        var tax_include_base = selected_orderline.get_tax_id_include_base();
        tax_include_base.forEach(function(selected_tax_id_include_base){
            $(".child").each(function(tax_data){
                if($(".child")[tax_data].getAttribute("data-id") == selected_tax_id_include_base){
                    $(".child")[tax_data].classList.add('highlight')

                    // $(tax_data).addClass('highlight');
                }
            });
        });
    }
    async highlight_tax(event) {
        if ($(event.currentTarget).hasClass("highlight")) {
            $(event.currentTarget).removeClass("highlight");
        } else {
            $(event.currentTarget).addClass("highlight");
        }
    }
    async set_tax(){
        var order = this.pos.selectedOrder;
        var orderline = order.get_selected_orderline()
        await this.save_tax();
        this.props.close({ confirmed: true, payload: null });
    }
    save_tax(){
        var self = this;
        var current_order = self.pos.get_order();
        var selected_orderline = current_order.get_selected_orderline()
        var data = current_order.export_as_JSON();
        var all_selected_added = []
        var all_selected_added_base = []
        var selected_orderline_taxes_id = selected_orderline.product.taxes_id;
        selected_orderline_taxes_id.forEach(function(selected_ids_backend){
            all_selected_added.push(parseInt(selected_ids_backend));
            all_selected_added_base.push(parseInt(selected_ids_backend));
        });
        var highlight_data = []
        $("div.highlight").each(function(selected_tax) {
            all_selected_added.push($("div.highlight")[selected_tax].getAttribute("data-value"));
            highlight_data.push($("div.highlight")[selected_tax].getAttribute("data-value"));
        });
        let unique = [];
        for (var i = 0; i < all_selected_added.length; i++) {
            if (unique.indexOf(all_selected_added[i]) === -1) {
                unique.push(parseInt(all_selected_added[i]));
            }
        }
        var all_selected_added_config = []
        for(var config_data of  this.pos.bi_taxes_data){
            all_selected_added_config.push(config_data.id)
        }
        for(var a of unique){
            if(all_selected_added_base.indexOf(a) !== -1 && all_selected_added_config.indexOf(a) !== -1 && highlight_data.indexOf(a) === -1){
                 for( var i = 0; i < unique.length; i++){
                    if ( unique[i] === a) {
                        unique.splice(i, 1);
                    }
                 }
            }
        }
        var tax = 0;
        var tax_str = '';
        for(var a of this.pos.taxes){
            for(var b of unique){
                if(b == a.id){
                    tax_str = tax_str + a.name + '  , ';
                    let percentage_tax = selected_orderline.price * a.amount /100;
                    let percentage_tax_qty = percentage_tax * selected_orderline.quantity;
                    tax = tax + percentage_tax_qty;
                }
            }
        }
        selected_orderline.set_all_tax(tax);
        selected_orderline.set_tax_string(tax_str);
        selected_orderline.set_tax_id_include_base(unique);
    }

};
