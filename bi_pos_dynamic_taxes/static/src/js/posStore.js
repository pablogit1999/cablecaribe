/** @odoo-module */

import { patch } from "@web/core/utils/patch";
import { PosStore } from "@point_of_sale/app/store/pos_store";
import { _t } from "@web/core/l10n/translation";

patch(PosStore.prototype, {
	 async _processData(loadedData) {
		await super._processData(loadedData);
		this.taxes = loadedData['account.tax'] || [];
		this.bi_taxes_data = [];
		for(var taxes of this.taxes){
			for(var bi_taxes of this.config.taxes_ids){
				if(taxes.id == bi_taxes){
					if(taxes.type_tax_use == 'sale'){
						this.bi_taxes_data.push(taxes);
					}
				}
			}
		}
		await this.loadTaxesTypeId();
	},
	loadTaxesTypeId(){
		this.bi_taxes_by_id = {};
		for(let type of this.bi_taxes_data){
			this.bi_taxes_by_id[type.id] = type;
		}
	}
});
