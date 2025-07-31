/** @odoo-module */

import { Order, Orderline, Payment } from "@point_of_sale/app/store/models";
import { patch } from "@web/core/utils/patch";
import { ErrorPopup } from "@point_of_sale/app/errors/popups/error_popup";
import { usePos } from "@point_of_sale/app/store/pos_hook";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { markRaw, reactive } from "@odoo/owl";

patch(Orderline.prototype, {
    setup() {
        super.setup(...arguments);
        this.all_tax = this.all_tax || 0.0;
        this.tax_string = this.tax_string || '';
        this.tax_id_include_base = this.tax_ids || [];
    },
    init_from_JSON(json) {
        super.init_from_JSON(...arguments);
        this.all_tax = json.all_tax;
        this.tax_string = json.tax_string;
        this.tax_id_include_base = json.tax_id_include_base;
    },
    set_all_tax(all_tax) {
        this.all_tax = all_tax;
    },
    get_all_tax() {
        return this.all_tax;
    },
    set_tax_string(tax_string) {
        this.tax_string = tax_string;
    },
    get_tax_string() {
        return this.tax_string;
    },
    set_tax_id_include_base(tax_id_include_base) {
        this.tax_id_include_base = tax_id_include_base;
    },
    get_tax_id_include_base() {
        return this.tax_id_include_base;
    },
    export_as_JSON() {
        const json = super.export_as_JSON(...arguments);
        json.all_tax = this.all_tax;
        json.tax_string = this.tax_string;
        json.tax_id_include_base = this.tax_id_include_base;
        return json;
    },
    export_for_printing() {
        const json = super.export_for_printing(...arguments);
        json.all_tax = this.get_all_tax();
        json.tax_string = this.get_tax_string();
        json.tax_id_include_base = this.get_tax_id_include_base();
        return json;
    },

    get_all_prices(qty = this.get_quantity()) {
        var price_unit = this.get_unit_price() * (1.0 - this.get_discount() / 100.0);
        var taxtotal = 0;

        var product = this.get_product();
        if (this.pos.config.modify_taxes_line) {
            var taxes_ids = this.tax_id_include_base || [];
        } else {
            var taxes_ids = this.tax_ids || product.taxes_id;
        }
        // var taxes_ids = this.tax_ids || product.taxes_id;
        taxes_ids = taxes_ids.filter((t) => t in this.pos.taxes_by_id);
        var taxdetail = {};
        var product_taxes = this.pos.get_taxes_after_fp(taxes_ids, this.order.fiscal_position);

        var all_taxes = this.compute_all(
            product_taxes,
            price_unit,
            qty,
            this.pos.currency.rounding
        );
        var all_taxes_before_discount = this.compute_all(
            product_taxes,
            this.get_unit_price(),
            qty,
            this.pos.currency.rounding
        );
        all_taxes.taxes.forEach(function (tax) {
            taxtotal += tax.amount;
            taxdetail[tax.id] = {
                amount: tax.amount,
                base: tax.base,
            };
        });

        return {
            priceWithTax: all_taxes.total_included,
            priceWithoutTax: all_taxes.total_excluded,
            priceWithTaxBeforeDiscount: all_taxes_before_discount.total_included,
            priceWithoutTaxBeforeDiscount: all_taxes_before_discount.total_excluded,
            tax: taxtotal,
            taxDetails: taxdetail,
        };
    },

    getDisplayData() {
        return {
            ...super.getDisplayData(),
            get_all_tax: this.get_all_tax(),
            get_string: this.get_tax_string(),
            get_tax_id_include_base : this.get_tax_id_include_base(),
            get_all_prices : this.get_all_prices(),
        };
    }
});

patch(Order.prototype, {
    setup(_defaultObj, options) {
        super.setup(...arguments);
            this.pos = options.pos;
    },
    async add_product(product, options) {
        if (
            this.pos.doNotAllowRefundAndSales() &&
            this._isRefundOrder() &&
            (!options.quantity || options.quantity > 0)
        ) {
            this.pos.popup.add(ErrorPopup, {
                title: _t("Refund and Sales not allowed"),
                body: _t("It is not allowed to mix refunds and sales"),
            });
            return;
        }
        if (this._printed) {
            // when adding product with a barcode while being in receipt screen
            this.pos.removeOrder(this);
            return this.pos.add_new_order().add_product(product, options);
        }
        this.assert_editable();
        options = options || {};
        const quantity = options.quantity ? options.quantity : 1;
        const line = new Orderline(
            { env: this.env },
            { pos: this.pos, order: this, product: product, quantity: quantity }
        );
        this.fix_tax_included_price(line);
        this.set_orderline_options(line, options);
        line.set_full_product_name();
        var to_merge_orderline;
        for (var i = 0; i < this.orderlines.length; i++) {
            if (this.orderlines.at(i).can_be_merged_with(line) && options.merge !== false) {
                to_merge_orderline = this.orderlines.at(i);
            }
        }
        if (to_merge_orderline) {
            to_merge_orderline.merge(line);
            this.select_orderline(to_merge_orderline);

            if (this.pos.config.modify_taxes_line) {
                var selected_orderline = to_merge_orderline;
                if(selected_orderline){
                    var tax = 0;
                    var tax_str = '';
                    for(var a of this.pos.taxes){
                        for(var b of selected_orderline.get_tax_id_include_base()){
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
                }
            }
        }
        else {
            this.add_orderline(line);
            this.select_orderline(this.get_last_orderline());
            if (this.pos.config.modify_taxes_line) {
                var all_selected_added = []
                var selected_orderline = line;
                var selected_orderline_taxes_id = line.product.taxes_id;
                selected_orderline_taxes_id.forEach(function(selected_ids_backend){
                    all_selected_added.push(selected_ids_backend);
                });

                var tax_include_base = selected_orderline.tax_id_include_base;
                tax_include_base.forEach(function(selected_ids){
                    all_selected_added.push(parseInt(selected_ids));
                });
                let unique = [];
                for (var i = 0; i < all_selected_added.length; i++) {
                    if (unique.indexOf(all_selected_added[i]) === -1) {
                        unique.push(all_selected_added[i]);
                    }
                }
                selected_orderline.set_tax_id_include_base(unique);
                if(selected_orderline){
                    var tax = 0;
                    var tax_str = '';
                    for(var a of this.pos.taxes){
                        for(var b of selected_orderline.tax_id_include_base){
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
                }
            }
        }
        if (options.draftPackLotLines) {
            this.selected_orderline.setPackLotLines({ ...options.draftPackLotLines, setQuantity: options.quantity === undefined });
        }

        if (options.comboLines?.length) {
            await this.addComboLines(line, options);
            // Make sure the combo parent is selected.
            this.select_orderline(line);
        }
    }
});
