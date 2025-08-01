/** @odoo-module **/
/* global Razorpay */

import {_t} from "@web/core/l10n/translation";
import {loadJS} from "@web/core/assets";
import paymentForm from '@payment/js/payment_form';
import {jsonrpc, RPCError} from "@web/core/network/rpc_service";


paymentForm.include({

    // #=== DOM MANIPULATION ===#

    /**
     * Update the payment context to set the flow to 'direct'.
     *
     * @override method from @payment/js/payment_form
     * @private
     * @param {number} providerId - The id of the selected payment option's provider.
     * @param {string} providerCode - The code of the selected payment option's provider.
     * @param {number} paymentOptionId - The id of the selected payment option
     * @param {string} paymentMethodCode - The code of the selected payment method, if any.
     * @param {string} flow - The online payment flow of the selected payment option.
     * @return {void}
     */
    async _prepareInlineForm(providerId, providerCode, paymentOptionId, paymentMethodCode, flow) {
        if (providerCode !== 'onvopaycard') {
            this._super(...arguments);
            return;
        }

        if (flow === 'token') {
            return; // No need to update the flow for tokens.
        }

        // Overwrite the flow of the select payment method.
        this._setPaymentFlow('direct');
    },

    // #=== PAYMENT FLOW ===#

    async _processDirectFlow(providerCode, paymentOptionId, paymentMethodCode, processingValues) {
        if (providerCode !== 'onvopaycard') {
            this._super(...arguments);
            return;
        }
        const cliente = processingValues.partner_id;

        const cc_number = document.getElementById('cc_number').value;
        const cc_brand = document.getElementById('cc_brand').value;
        const cc_holder_name = document.getElementById('cc_holder_name').value;
        const cc_expiry = document.getElementById('cc_expiry').value;
        const cc_cvc = document.getElementById('cc_cvc').value;
        // const autopay = document.getElementById('autopay').value;

        if (!cc_number || cc_brand || cc_holder_name || cc_expiry || cc_cvc) {
            if (!cc_number) {
                $('input#cc_number').addClass('is-invalid o_has_error');
                $('input#cc_number').removeClass('o_has_success is-valid');
            }
            if (!cc_brand) {
                $('input#cc_brand').addClass('is-invalid o_has_error');
                $('input#cc_brand').removeClass('o_has_success is-valid');
            }
            if (!cc_holder_name) {
                $('input#cc_holder_name').addClass('is-invalid o_has_error');
                $('input#cc_holder_name').removeClass('o_has_success is-valid');
            }
            if (!cc_expiry) {
                $('input#cc_expiry').addClass('is-invalid o_has_error');
                $('input#cc_expiry').removeClass('o_has_success is-valid');
            }
            if (!cc_cvc) {
                $('input#cc_cvc').addClass('is-invalid o_has_error');
                $('input#cc_cvc').removeClass('o_has_success is-valid');
            }
        }

        if (cc_number != '' & cc_holder_name != '' & cc_expiry != '' & cc_cvc != '') {
            jsonrpc('/payment/onvopaycard/s2s/create_json_3ds', {
                'reference': processingValues.reference,
                'acquirer_id': processingValues.provider_id,
                'partner_id': processingValues.partner_id,
                'cc_number': cc_number,
                'cc_brand': cc_brand,
                'cc_holder_name': cc_holder_name,
                'cc_expiry': cc_expiry,
                'cc_cvc': cc_cvc,
                // 'autopay': autopay,
            }).then(paymentResponse => {
                if (paymentResponse && paymentResponse.error) {
                    this._displayErrorDialog(
                        _t("En estos momentos no se puede procesar su pago."),
                        paymentResponse.error
                    );
                     this._enableButton?.();
                } else { // The payment reached a final state, redirect to the status page
                    window.location = '/payment/status';
                }
            }).catch(error => {
                if (error instanceof RPCError) {
                    this._displayErrorDialog(_t("Error procesando el pago"), error.data.message);
                    this._enableButton?.(); // This method doesn't exists in Express Checkout form.
                } else {
                    return Promise.reject(error);
                }

            });


        } else {
            return this._displayError(
                _t("Error"),
                _t("Verifique que datos sean correctos"),
            );
        }
    },

});
