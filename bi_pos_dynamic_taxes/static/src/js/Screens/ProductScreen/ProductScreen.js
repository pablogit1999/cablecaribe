/** @odoo-module */

import { patch } from "@web/core/utils/patch";
import { ProductScreen } from "@point_of_sale/app/screens/product_screen/product_screen";
import { usePos } from "@point_of_sale/app/store/pos_hook";
import { useService } from "@web/core/utils/hooks";
import { ErrorPopup } from "@point_of_sale/app/errors/popups/error_popup";
import { Order, Orderline, Payment } from "@point_of_sale/app/store/models";
import { _t } from "@web/core/l10n/translation";

patch(ProductScreen.prototype, {
    setup() {
        super.setup();
        this.pos=usePos();
    },
    _setValue(val) {
        const { numpadMode } = this.pos;
        const selectedLine = this.pos.get_order().get_selected_orderline();
        if (selectedLine) {
            if (numpadMode === "quantity") {
                if (val === "remove") {
                    this.pos.get_order().removeOrderline(selectedLine);
                } else {
                    const result = selectedLine.set_quantity(val);
                    if (this.pos.config.modify_taxes_line) {
                        if(selectedLine){
                            var tax = 0;
                            var tax_str = '';
                            for(var a of this.pos.taxes){
                                for(var b of selectedLine.tax_id_include_base){
                                    if(b == a.id){
                                        tax_str = tax_str + a.name + '  , ';
                                        let percentage_tax = selectedLine.price * a.amount /100;
                                        let percentage_tax_qty = percentage_tax * selectedLine.quantity;
                                        tax = tax + percentage_tax_qty;
                                    }
                                }
                            }
                            selectedLine.set_all_tax(tax);
                            selectedLine.set_tax_string(tax_str);
                        }
                    }
                    if (!result) {
                        this.numberBuffer.reset();
                    }
                }
            } else if (numpadMode === "discount") {
                selectedLine.set_discount(val);
            } else if (numpadMode === "price") {
                selectedLine.price_type = "manual";
                selectedLine.set_unit_price(val);
                if (this.pos.config.modify_taxes_line) {
                    if(selectedLine){
                        var tax = 0;
                        var tax_str = '';
                        for(var a of this.pos.taxes){
                            for(var b of selectedLine.tax_id_include_base){
                                if(b == a.id){
                                    tax_str = tax_str + a.name + '  , ';
                                    let percentage_tax = selectedLine.price * a.amount /100;
                                    let percentage_tax_qty = percentage_tax * selectedLine.quantity;
                                    tax = tax + percentage_tax_qty;
                                }
                            }
                        }
                        selectedLine.set_all_tax(tax);
                        selectedLine.set_tax_string(tax_str);
                    }
                }
            }
        }
    }
});
