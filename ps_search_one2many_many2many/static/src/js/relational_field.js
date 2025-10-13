/** @odoo-module **/


import { registry } from "@web/core/registry";
import { X2ManyField, x2ManyField } from "@web/views/fields/x2many/x2many_field";

export class PsSearchOption extends X2ManyField {

    onInputKeyUp() {
        var value = $(event.currentTarget).val().toLowerCase();
        $(".o_list_table tr:not(:lt(1))").filter(function() {
            $(this).toggle($(this).text().toLowerCase().indexOf(value) > -1)
        });
    }
}
PsSearchOption.template = "PsSearchOptionTemplate";
export const SearchOption = {
    ...x2ManyField,
    component: PsSearchOption,
};
registry.category("fields").add("search_section_and_note_one2many", SearchOption);

