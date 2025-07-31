/** @odoo-module **/

import { _t } from "@web/core/l10n/translation";
import { ProductScreen } from "@point_of_sale/app/screens/product_screen/product_screen";
import { useService } from "@web/core/utils/hooks";
import { useRef, useState, onWillStart, Component } from "@odoo/owl";
import { TaxesTypePopup } from "@bi_pos_dynamic_taxes/js/Popups/TaxesTypePopup";
import { usePos } from "@point_of_sale/app/store/pos_hook";

export class AddTaxesButton extends Component {
    static template = "bi_pos_dynamic_taxes.AddTaxesButton";
    setup() {
        this.pos = usePos();
        this.popup = useService("popup");
    }
    async onClick() {
        if(this.pos.get_order().get_orderlines().length > 0){
            const { confirmed , payload } = await this.popup.add(TaxesTypePopup, {
                                                title: _t('Select Taxes Need To Apply')});
        } else {
             alert("Please Select The Product First ");
        }
    }
}
ProductScreen.addControlButton({
    component: AddTaxesButton,
    condition: function() {
            if(this.pos.config.modify_taxes_line){
                return true;
            } else {
                return false;
            }
        },
});
