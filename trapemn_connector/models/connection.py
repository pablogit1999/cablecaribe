# Copyright 2025 Manexware S.A.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import json
import logging

import requests
import urllib3
from requests.exceptions import Timeout, TooManyRedirects, RequestException

_logger = logging.getLogger(__name__)


class ConnectionTrapemn:
    """Main conversation handling with TRAPEMN API v2."""

    def __init__(self, url, api_token):
        self.url = url
        self.apiToken = api_token
        urllib3.disable_warnings()

    def _post(self, endpoint, payload=None, include_token=True, verify_ssl=False):
        """Realiza una solicitud POST genérica con manejo de errores."""
        result = {
            'status': False,
            'data': '',
            'response_code': '',
            'message': 'OK',
            'errors': ''
        }
        headers = {'Content-Type': 'application/json'}
        data = json.dumps(payload or {})
        token_suffix = f"?token={self.apiToken}" if include_token else ""
        full_url = f"{self.url}{endpoint}{token_suffix}"

        try:
            response = requests.post(
                url=full_url,
                headers=headers,
                data=data,
                verify=verify_ssl
            )
            if response.status_code == 200:
                try:
                    json_data = response.json()
                    for key in [
                        'error', 'message', 'code', 'messages', 'clients',
                        'enabled', 'macs', 'credenciales'
                    ]:
                        if key in json_data:
                            result[key] = json_data[key]
                    result['status'] = 200
                except ValueError as e:
                    result['message'] = f"Error: {e}"
            else:
                result.update({
                    'status': response.status_code,
                    'message': response.content
                })
            return result
        except Timeout:
            result['message'] = "Connection timed out."
        except TooManyRedirects:
            result['message'] = "Too many redirects."
        except RequestException as e:
            result['message'] = f"Failed to establish a new connection: {e}"
        return result

    # Métodos públicos

    def post_register_client(self, payload):
        return self._post('/register-client', payload, include_token=True)

    def post_disable_client(self, payload):
        return self._post('/disable-client', payload)

    def post_enable_client(self, payload):
        return self._post('/enable-client', payload)

    def post_modify_client(self, payload):
        return self._post('/modify-client', payload)

    def post_delete_client(self, payload):
        return self._post('/delete-client', payload)

    def post_desvincular_dispositivo(self, payload):
        return self._post('/vincular-desvincular', payload)

    def post_crear_mac(self, payload):
        return self._post('/crear-mac', payload)

    def post_delete_mac(self, payload):
        return self._post('/eliminar-mac', payload)

    def post_get_clients(self, payload):
        return self._post('/get-clients', payload, verify_ssl=False)
