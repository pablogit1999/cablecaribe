import json

import requests

from odoo.addons.sms.tools.sms_api import SmsApi


class SmsSngcrApi(SmsApi):
    SNGCR_ENDPOINT = "https://sms.sngcr.app/services/send.php"

    def _prepare_sngcr_params(self, account, number, message):
        # * @param string     $number      The mobile number where you want to send message.
        #  * @param string     $message     The message you want to send.
        #  * @param int|string $device      The ID of a device you want to use to send this message.
        #  * @param int        $schedule    Set it to timestamp when you want to send this message.
        #  * @param bool       $isMMS       Set it to true if you want to send MMS message instead of SMS.
        #  * @param string     $attachments Comma separated list of image links you want to attach to the message. Only works for MMS messages.
        #  * @param bool       $prioritize  Set it to true if you want to prioritize this message.
        return {
            "number": number,
            "message": message,
            "key": account.sms_sngcr_key,
            "devices": account.sms_sngcr_device_id,
            "type": "sms",
            "prioritize": 0,
        }

    def _get_sms_account(self):
        return self.env["iap.account"].get("sms")

    def _send_sms_with_sngcr(self, numbers, message, sms_id):
        account = self._get_sms_account()
        r = requests.post(
            self.SNGCR_ENDPOINT,
            params=self._prepare_sngcr_params(account, numbers, message),
        )
        response = json.loads(r.text)
        if response['success'] != True:
            self.env["sms.sms"].browse(sms_id).error_detail = response['error']
            return "server_error"
        return "delivered"

    def _is_sent_with_sngcr(self):
        return self._get_sms_account().provider == "sms_sngcr"

    def _send_sms_batch(self, messages, delivery_reports_url=False):
        if self._is_sent_with_sngcr():
            if len(messages) == 1:
                number = messages[0]['numbers'][0]['number']
                content = messages[0]['content']
                uuid = messages[0]['numbers'][0]['uuid']
                state = self._send_sms_with_sngcr(number, content, uuid)
                # state = 'delivered'
                return [{'uuid': uuid, 'state': state}]
            else:
                pass
        else:
            return super()._send_sms_batch(messages)
