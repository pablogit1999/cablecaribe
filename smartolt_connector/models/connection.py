# Copyright 2025 Manexware S.A.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import json
import logging

from requests import request as rq
from requests.exceptions import HTTPError, RequestException
from requests.models import PreparedRequest

_logger = logging.getLogger(__name__)


class ConnectionSmartoltApi:
    """Main conversation handling with RIA API v2."""

    def __init__(self, url, smartolt_api_key):
        """Construction Connection and setup."""
        self.smartolt_api_key = smartolt_api_key
        self.url = url

    def get_headers(self):
        headers = {'X-Token': self.smartolt_api_key,"Content-Type": "application/x-www-form-urlencoded"}
        return headers

    def get_smartolt_url(self):
        return self.url

    def _make_smartolt_request(self, endpoint, method='GET', payload=None, files=None, params=None):
        result = {
            'status': False,
            'status_code': 400,
            'response_code': 'unsuccessful',
        }
        headers = self.get_headers()
        url = ''
        try:
            url = self.get_smartolt_url() + endpoint
            if params:
                req = PreparedRequest()
                req.prepare_url(url, params)
                url = req.url
            payload = payload
            _logger.info("Payload %s", payload)
            data_received = rq(
                method=method,
                url=url,
                headers=headers,
                data=payload,
                files=files
            )
            if data_received.status_code == 200:
                try:
                    json_data = json.loads(data_received.content.decode('utf-8'))
                    result.update({
                        'status': json_data['status'],
                        'status_code': data_received.status_code,
                        'response_code': json_data['response_code'],
                        'data': json_data
                    })
                except KeyError as e:
                    result.update({
                        'message': "Error:  %s" % e
                    })
            else:
                json_data = json.loads(data_received.content.decode('utf-8'))
                result.update({
                    'status': json_data['status'],
                    'status_code': data_received.status_code,
                    'error': json_data['error'],
                    'message': json_data['error_code'],
                })
        except HTTPError as e:
            result.update({
                'message': f"Failed to establish a new connection: {e}"
            })
        except RequestException:
            result.update({
                'message': f"Connection to {url} timed out.",
            })
        return result

    def get_olts(self):
        return self._make_smartolt_request('/api/system/get_olts')

    def get_olts_uptime(self):
        return self._make_smartolt_request('/api/olt/get_olts_uptime_and_env_temperature')

    def get_olt_cards(self, olt_id):
        return self._make_smartolt_request(f'/api/system/get_olt_cards_details/{olt_id}')

    def get_olt_pon_port(self, olt_id):
        return self._make_smartolt_request(f'/api/system/get_olt_pon_ports_details/{olt_id}')

    def get_outage_pons(self, olt_id):
        return self._make_smartolt_request(f'/api/system/get_outage_pons/{olt_id}')

    def get_olt_uplink(self, olt_id):
        return self._make_smartolt_request(f'/api/system/get_olt_uplink_ports_details/{olt_id}')

    def get_onu_types(self):
        return self._make_smartolt_request('/api/system/get_onu_types')

    def get_onu_types_by_pon_type(self, pon_type):
        return self._make_smartolt_request(f'/api/system/get_onu_types_by_pon_type/{pon_type}')

    def get_oun_type_image(self, onu_type_unique_id):
        return self._make_smartolt_request(f'/api/system/get_onu_type_image/{onu_type_unique_id}')

    def add_oun_type(self, name, pon_type, ports, wifi, voip, catv, profile, capability):
        payload = json.dumps({
            'name': name,
            'pon_type': pon_type,
            'ethernet_ports_nr': ports,
            'wifi_ssids_nr': wifi,
            'voip_ports_nr': voip,
            'catv': catv,
            'allow_custom_profiles': profile,
            'capability': capability
        })
        return self._make_smartolt_request(
            endpoint='/api/system/add_onu_type',
            method='POST',
            payload=payload,
            files=[]
        )

    def get_zone_list(self):
        return self._make_smartolt_request('/api/system/get_zones')

    def add_zone(self, zone):
        payload = json.dumps({'zone': zone})
        return self._make_smartolt_request(
            endpoint='/api/system/add_zone',
            method='POST',
            payload=payload,
            files=[]
        )

    def get_odbs(self, zone_id):
        return self._make_smartolt_request(f'/api/system/get_odbs/{zone_id}')

    def add_odb(self, zone, name, ports, latitude=None, longitude=None):
        payload = json.dumps(
            {'zone': zone,
             'name': name,
             'nr_of_ports': ports,
             'latitude': latitude,
             'longitude': longitude
             })
        return self._make_smartolt_request(
            endpoint='/api/system/add_odb',
            method='POST',
            payload=payload,
            files=[]
        )

    def get_speed_profiles(self):
        return self._make_smartolt_request('/api/system/get_speed_profiles')

    def get_vlans(self, olt_id):
        return self._make_smartolt_request(f'/api/olt/get_vlans/{olt_id}')

    def add_vlan(self, vlan, description, iptv, voip, dhcp, to_lan):
        payload = json.dumps({
            'vlan': vlan,
            'description': description,
            'for_iptv': iptv,
            'for_mgnt_voip': voip,
            'dhcp_snooping': dhcp,
            'lan_to_lan': to_lan
        })
        return self._make_smartolt_request(
            endpoint='/api/olt/add_vlan/{olt_id}',
            method='POST',
            payload=payload,
        )

    def get_billing_details(self):
        return self._make_smartolt_request('/api/system/get_billing_details')

    def unconfigured_onus(self):
        return self._make_smartolt_request(
            endpoint='/api/onu/unconfigured_onus',
            method='GET',
            payload={}
        )

    def unconfigured_onus_for_olt(self, olt_id, sn=None):
        return self._make_smartolt_request(
            endpoint=f'/api/onu/unconfigured_onus_for_olt/{olt_id}',
            method='GET',
            payload={}
        )

    def get_onus_statuses(self, params=None):
        # url = "https://{{subdomain}}.smartolt.com/api/onu/get_onus_statuses?olt_id=1&board=2&port=3&zone=City Centre"
        return self._make_smartolt_request(
            endpoint='/api/onu/get_onus_statuses',
            method='GET',
            payload={},
            params=params
        )

    def get_onus_administrative_statuses(self, params=None):
        # url = "https://{{subdomain}}.smartolt.com/api/onu/get_onus_administrative_statuses?olt_id=1&board=2&port=3&zone=City Centre"
        return self._make_smartolt_request(
            endpoint='/api/onu/get_onus_administrative_statuses',
            method='GET',
            payload={},
            params=params
        )

    def get_onus_catv_statuses(self, params=None):
        # url = "https://{{subdomain}}.smartolt.com/api/onu/get_onus_catv_statuses?olt_id=1&board=2&port=3&zone=City Centre"
        return self._make_smartolt_request(
            endpoint='/api/onu/get_onus_catv_statuses',
            method='GET',
            payload={},
            params=params
        )

    def get_onus_signals(self, params=None):
        # url = "https://{{subdomain}}.smartolt.com/api/onu/get_onus_signals?olt_id=1&board=2&port=3&zone=City Centre"
        return self._make_smartolt_request(
            endpoint='/api/onu/get_onus_signals',
            method='GET',
            payload={},
            params=params
        )

    def get_all_onus_details(self, params):
        # url = "https://{{subdomain}}.smartolt.com/api/onu/get_all_onus_details?olt_id=1&board=2&port=3&zone=City Centre"
        return self._make_smartolt_request(
            endpoint='/api/onu/get_all_onus_details',
            method='GET',
            payload={},
            params=params
        )

    def get_all_onus_gps_coordinates(self):
        # url = "https://{{subdomain}}.smartolt.com/api/onu/get_all_onus_gps_coordinates"
        return self._make_smartolt_request(
            endpoint=f'/api/onu/get_all_onus_gps_coordinates?olt_id=2&board=4&port=7&zone=SAN&odb=siquirres prueba'
        )

    def get_onu_status(self, onu_external_id):
        # url = "https://{{subdomain}}.smartolt.com/api/onu/get_onu_status/{{onu_external_id}}"
        return self._make_smartolt_request(
            endpoint=f'/api/onu/get_onu_status/{onu_external_id}',
        )

    def get_onu_administrative_status(self, onu_external_id):
        # url = "https://{{subdomain}}.smartolt.com/api/onu/get_onu_administrative_status/{{onu_external_id}}"
        return self._make_smartolt_request(f'/api/onu/get_onu_administrative_status/{onu_external_id}')

    def get_onu_catv_status(self, onu_external_id):
        # url = "https://{{subdomain}}.smartolt.com/api/onu/get_onu_catv_status/{{onu_external_id}}"
        return self._make_smartolt_request(f'/api/onu/get_onu_catv_status/{onu_external_id}')

    def get_onu_signal(self, onu_external_id):
        # url = "https://{{subdomain}}.smartolt.com/api/onu/get_onu_signal/{{onu_external_id}}"
        return self._make_smartolt_request(f'/api/onu/get_onu_signal/{onu_external_id}')

    def get_onu_details(self, onu_external_id):
        # url = "https://{{subdomain}}.smartolt.com/api/onu/get_onu_details/{{onu_external_id}}"
        return self._make_smartolt_request(f'/api/onu/get_onu_details/{onu_external_id}')

    def get_onus_details_by_sn(self, onu_sn):
        # url = "https://{{subdomain}}.smartolt.com/api/onu/get_onus_details_by_sn/ZTEGC1D48C98"
        return self._make_smartolt_request(f'/api/onu/get_onus_details_by_sn/{onu_sn}')

    def get_onu_full_status_info(self, onu_external_id):
        # url = "https://{{subdomain}}.smartolt.com/api/onu/get_onu_full_status_info/{{onu_external_id}}"
        return self._make_smartolt_request(f'/api/onu/get_onu_full_status_info/{onu_external_id}')

    def get_running_config(self, onu_external_id):
        # url = "https://{{subdomain}}.smartolt.com/api/onu/get_running_config/{{onu_external_id}}"
        return self._make_smartolt_request(f'/api/onu/get_running_config/{onu_external_id}')

    def get_onu_signal_graph(self, onu_external_id, graph_type):
        result = {
            'status': False,
            'status_code': 400,
            'response_code': 'unsuccessful',
        }
        headers = self.get_headers()
        endpoint = f'/api/onu/get_onu_signal_graph/{onu_external_id}/{graph_type}'
        try:
            url = self.get_smartolt_url() + endpoint
            data_received = rq(
                method='GET',
                url=url,
                headers=headers,
                data={},
                files=[]
            )
            if data_received.status_code == 200:
                try:
                    data = data_received.content
                    result.update({
                        'status': data_received.reason,
                        'status_code': data_received.status_code,
                        'response_code': data_received.status_code,
                        'data': data
                    })
                except KeyError as e:
                    result.update({
                        'message': "Error:  %s" % e
                    })
            else:
                json_data = json.loads(data_received.content.decode('utf-8'))
                result.update({
                    'status': json_data['status'],
                    'status_code': data_received.status_code,
                    'error': json_data['error'],
                    'message': json_data['error_code'],
                })
        except HTTPError as e:
            result.update({
                'message': f"Failed to establish a new connection: {e}"
            })
        except RequestException:
            result.update({
                'message': f"Connection to {url} timed out.",
            })
        return result

    def get_onu_traffic_graph(self, onu_external_id, graph_type):
        result = {
            'status': False,
            'status_code': 400,
            'response_code': 'unsuccessful',
        }
        headers = self.get_headers()
        endpoint = f'/api/onu/get_onu_traffic_graph/{onu_external_id}/{graph_type}'
        try:
            url = self.get_smartolt_url() + endpoint
            data_received = rq(
                method='GET',
                url=url,
                headers=headers,
                data={},
                files=[]
            )
            if data_received.status_code == 200:
                try:
                    data = data_received.content
                    result.update({
                        'status': data_received.reason,
                        'status_code': data_received.status_code,
                        'response_code': data_received.status_code,
                        'data': data
                    })
                except KeyError as e:
                    result.update({
                        'message': "Error:  %s" % e
                    })
            else:
                json_data = json.loads(data_received.content.decode('utf-8'))
                result.update({
                    'status': json_data['status'],
                    'status_code': data_received.status_code,
                    'error': json_data['error'],
                    'message': json_data['error_code'],
                })
        except HTTPError as e:
            result.update({
                'message': f"Failed to establish a new connection: {e}"
            })
        except RequestException:
            result.update({
                'message': f"Connection to {url} timed out.",
            })
        return result

    def get_onu_speed_profiles(self, onu_external_id):
        # url = "https://{{subdomain}}.smartolt.com/api/onu/get_onu_speed_profiles/{{onu_external_id}}"
        return self._make_smartolt_request(f'/api/onu/get_onu_speed_profiles/{onu_external_id}')

    def save_config(self):
        # url = "https://{{subdomain}}.smartolt.com/api/system/save_config"
        return self._make_smartolt_request(
            endpoint=f'/api/system/save_config',
            method='POST',
        )

    def authorize_onu(self, payload_authorize=None):
        payload = payload_authorize
        return self._make_smartolt_request(
            endpoint=f'/api/onu/authorize_onu',
            method='POST',
            payload=payload,
        )

    def move_onu(self, onu_external_id, olt_id, board, port):
        payload = json.dumps({
            'olt_id': olt_id,
            'board': board,
            'port': port
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/move/{onu_external_id}',
            method='POST',
            payload=payload,
        )

    def update_sn(self, onu_external_id, new_sn):
        payload = json.dumps({
            'new_sn': new_sn
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/update_sn/{onu_external_id}',
            method='POST',
            payload=payload,
        )

    def change_onu_type(self, onu_external_id, onu_type):
        payload = json.dumps({
            'onu_type': onu_type
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/change_onu_type/{onu_external_id}',
            method='POST',
            payload=payload,
        )

    def change_custom_profile(self, onu_external_id, custom_profile):
        payload = json.dumps({
            'custom_profile': custom_profile
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/change_custom_profile/{onu_external_id}',
            method='POST',
            payload=payload,
        )

    def update_location_details(self, onu_external_id, zone, odb, name, address_or_comment, contact, latitude,
                                longitude):
        payload = json.dumps({
            'zone': zone,
            'odb': odb,
            'name': name,
            'address_or_comment': address_or_comment,
            'contact': contact,
            'latitude': latitude,
            'longitude': longitude,
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/update_location_details/{onu_external_id}',
            method='POST',
            payload=payload,
        )

    def update_unique_external_id(self, onu_external_id):
        payload = json.dumps({
            'onu_external_id': onu_external_id,
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/update_unique_external_id/{onu_external_id}',
            method='POST',
            payload=payload,
        )

    def update_unique_external_id_by_board_port_onu(self, olt_id, board, port, onu_number, onu_external_id):
        payload = json.dumps({
            'olt_id': olt_id,
            'board': board,
            'port': port,
            'onu_number': onu_number,
            'onu_external_id': onu_external_id,
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/update_unique_external_id_by_board_port_onu',
            method='POST',
            payload=payload,
        )

    def update_unique_external_id_by_sn(self, olt_id, sn, onu_external_id):
        payload = json.dumps({
            'olt_id': olt_id,
            'sn': sn,
            'onu_external_id': onu_external_id,
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/update_unique_external_id_by_sn',
            method='POST',
            payload=payload,
        )

    def update_attached_vlans(self, add_vlans, remove_vlans, onu_external_id):
        payload = json.dumps({
            'add_vlans': add_vlans,
            'remove_vlans': remove_vlans
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/update_attached_vlans/{onu_external_id}',
            method='POST',
            payload=payload,
        )

    def update_main_vlan(self, vlan, onu_external_id):
        payload = json.dumps({
            'vlan': vlan
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/update_main_vlan/{onu_external_id}',
            method='POST',
            payload=payload,
        )

    def update_onu_mode(self, onu_mode, onu_external_id):
        payload = json.dumps({
            'onu_mode': onu_mode
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/update_onu_mode/{onu_external_id}',
            method='POST',
            payload=payload,
        )

    def set_onu_mgmt_ip_inactive(self, onu_external_id):
        return self._make_smartolt_request(
            endpoint=f'/api/onu/set_onu_mgmt_ip_inactive/{onu_external_id}',
            method='POST'
        )

    def set_onu_mgmt_ip_static_ip(self, onu_external_id, vlan, ipv4_address, subnet_mask, gateway, dns1, dns2,
                                  cvlan=None, svlan=None, tag_transform_mode=None):
        payload = json.dumps({
            'vlan': vlan,
            'cvlan': cvlan,
            'svlan': svlan,
            'tag_transform_mode': tag_transform_mode,
            'ipv4_address': ipv4_address,
            'subnet_mask': subnet_mask,
            'gateway': gateway,
            'dns1': dns1,
            'dns2': dns2
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/set_onu_mgmt_ip_static_ip/{onu_external_id}',
            method='POST',
            payload=payload,
        )

    def set_onu_mgmt_ip_dhcp(self, onu_external_id, vlan, cvlan=None, svlan=None, tag_transform_mode=None):
        payload = json.dumps({
            'vlan': vlan,
            'cvlan': cvlan,
            'svlan': svlan,
            'tag_transform_mode': tag_transform_mode
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/set_onu_mgmt_ip_dhcp/{onu_external_id}',
            method='POST',
            payload=payload,
        )

    def enable_tr069(self, onu_external_id, tr069_profile):
        payload = json.dumps({
            'tr069_profile': tr069_profile
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/enable_tr069/{onu_external_id}',
            method='POST',
            payload=payload,
        )

    def disable_tr069(self, onu_external_id):
        return self._make_smartolt_request(
            endpoint=f'/api/onu/disable_tr069/{onu_external_id}',
            method='POST',
        )

    def set_onu_voip_disabled(self, onu_external_id):
        return self._make_smartolt_request(
            endpoint=f'/api/onu/set_onu_voip_disabled/{onu_external_id}',
            method='POST'
        )

    def set_onu_voip_enabled(self, onu_external_id, voip_attach_to):
        payload = json.dumps({
            'voip_attach_to': voip_attach_to
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/set_onu_voip_enabled/{onu_external_id}',
            method='POST',
            payload=payload,
        )

    def enable_onu_voip_port(self, onu_external_id, voip_port, phone_number, password, voip_profile_name=None,
                             sip_userid=None):
        payload = json.dumps({
            'voip_port': voip_port,
            'voip_profile_name': voip_profile_name,
            'sip_userid': sip_userid,
            'phone_number': phone_number,
            'password': password
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/enable_onu_voip_port/{onu_external_id}',
            method='POST',
            payload=payload,
        )

    def disable_onu_voip_port(self, onu_external_id, voip_port):
        payload = json.dumps({
            'voip_port': voip_port
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/disable_onu_voip_port/{onu_external_id}',
            method='POST',
            payload=payload,
        )

    def set_onu_wan_mode_setup_via_onu_webpage(self, onu_external_id):
        return self._make_smartolt_request(
            endpoint=f'/api/onu/set_onu_wan_mode_setup_via_onu_webpage/{onu_external_id}',
            method='POST',
        )

    def set_onu_wan_mode_dhcp(self, onu_external_id, configuration_method, ip_protocol, ipv6_address_mode, ipv6_address,
                              ipv6_gateway, ipv6_prefix_delegation_mode, ipv6_prefix_address):
        payload = json.dumps({
            'configuration_method': configuration_method,
            'ip_protocol': ip_protocol,
            'ipv6_address_mode': ipv6_address_mode,
            'ipv6_address': ipv6_address,
            'ipv6_gateway': ipv6_gateway,
            'ipv6_prefix_delegation_mode': ipv6_prefix_delegation_mode,
            'ipv6_prefix_address': ipv6_prefix_address
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/set_onu_wan_mode_dhcp/{onu_external_id}',
            method='POST',
            payload=payload,
        )

    def set_onu_wan_mode_static_ip(self, onu_external_id, ipv4_address, subnet_mask, gateway, dns1, dns2,
                                   configuration_method=None, ip_protocol=None, ipv6_address_mode=None,
                                   ipv6_address=None, ipv6_gateway=None, ipv6_prefix_delegation_mode=None,
                                   ipv6_prefix_address=None):
        payload = json.dumps({
            'ipv4_address': ipv4_address,
            'subnet_mask': subnet_mask,
            'gateway': gateway,
            'configuration_method': configuration_method,
            'ip_protocol': ip_protocol,
            'ipv6_address_mode': ipv6_address_mode,
            'ipv6_address': ipv6_address,
            'ipv6_gateway': ipv6_gateway,
            'ipv6_prefix_delegation_mode': ipv6_prefix_delegation_mode,
            'ipv6_prefix_address': ipv6_prefix_address,
            'dns1': dns1,
            'dns2': dns2})
        return self._make_smartolt_request(
            endpoint=f'/api/onu/set_onu_wan_mode_static_ip/{onu_external_id}',
            method='POST',
            payload=payload,
        )

    def set_onu_wan_mode_pppoe(self, onu_external_id, username, password,
                               configuration_method=None, ip_protocol=None, ipv6_address_mode=None,
                               ipv6_address=None, ipv6_gateway=None, ipv6_prefix_delegation_mode=None,
                               ipv6_prefix_address=None):
        payload = json.dumps({
            'username': username,
            'password': password,
            'configuration_method': configuration_method,
            'ip_protocol': ip_protocol,
            'ipv6_address_mode': ipv6_address_mode,
            'ipv6_address': ipv6_address,
            'ipv6_gateway': ipv6_gateway,
            'ipv6_prefix_delegation_mode': ipv6_prefix_delegation_mode,
            'ipv6_prefix_address': ipv6_prefix_address
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/set_onu_wan_mode_pppoe/{onu_external_id}',
            method='POST',
            payload=payload,
        )

    def set_onu_wan_configuration_method(self, onu_external_id, configuration_method):
        payload = json.dumps({
            'configuration_method': configuration_method
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/set_onu_wan_configuration_method/{onu_external_id}',
            method='POST',
            payload=payload
        )

    def set_onu_wan_ip_version(self, onu_external_id, configuration_method, ip_protocol, ipv6_address_mode,
                               ipv6_address, ipv6_gateway, ipv6_prefix_delegation_mode, ipv6_prefix_address):
        payload = json.dumps({
            'configuration_method': configuration_method,
            'ip_protocol': ip_protocol,
            'ipv6_address_mode': ipv6_address_mode,
            'ipv6_address': ipv6_address,
            'ipv6_gateway': ipv6_gateway,
            'ipv6_prefix_delegation_mode': ipv6_prefix_delegation_mode,
            'ipv6_prefix_address': ipv6_prefix_address
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/set_onu_wan_ip_version/{onu_external_id}',
            method='POST',
            payload=payload,
        )

    def update_max_mac_learn(self, onu_external_id, enable_max_mac_learn, max_mac_learn):
        payload = json.dumps({
            'enable_max_mac_learn': enable_max_mac_learn,
            'max_mac_learn': max_mac_learn
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/update_max_mac_learn/{onu_external_id}',
            method='POST',
            payload=payload
        )

    def enable_ip_dhcp_snooping(self, onu_external_id):
        return self._make_smartolt_request(
            endpoint=f'/api/onu/enable_ip_dhcp_snooping/{onu_external_id}',
            method='POST'
        )

    def disable_ip_dhcp_snooping(self, onu_external_id):
        return self._make_smartolt_request(
            endpoint=f'/api/onu/disable_ip_dhcp_snooping/{onu_external_id}',
            method='POST'
        )

    def enable_dhcp_option82(self, onu_external_id):
        return self._make_smartolt_request(
            endpoint=f'/api/onu/enable_dhcp_option82/{onu_external_id}',
            method='POST'
        )

    def disable_dhcp_option82(self, onu_external_id):
        return self._make_smartolt_request(
            endpoint=f'/api/onu/disable_dhcp_option82/{onu_external_id}',
            method='POST'
        )

    def enable_ip_source_guard(self, onu_external_id):
        return self._make_smartolt_request(
            endpoint=f'/api/onu/enable_ip_source_guard/{onu_external_id}',
            method='POST'
        )

    def disable_ip_source_guard(self, onu_external_id):
        return self._make_smartolt_request(
            endpoint=f'/api/onu/disable_ip_source_guard/{onu_external_id}',
            method='POST'
        )

    def enable_allow_remote_access_to_wan_ip(self, onu_external_id, allow_access_from):
        payload = json.dumps({
            'allow_access_from': allow_access_from
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/enable_allow_remote_access_to_wan_ip/{onu_external_id}',
            method='POST',
            payload=payload
        )

    def disable_allow_remote_access_to_wan_ip(self, onu_external_id):
        return self._make_smartolt_request(
            endpoint=f'/api/onu/disable_allow_remote_access_to_wan_ip/{onu_external_id}',
            method='POST',
        )

    def update_onu_speed_profiles(self, onu_external_id, upload_speed_profile_name, download_speed_profile_name):
        payload = {
            'upload_speed_profile_name': upload_speed_profile_name,
            'download_speed_profile_name': download_speed_profile_name
        }
        return self._make_smartolt_request(
            endpoint=f'/api/onu/update_onu_speed_profiles/{onu_external_id}',
            method='POST',
            payload=payload
        )

    def bulk_update_speed_profiles(self, onus_external_ids, upload_speed_profile_name, download_speed_profile_name):
        payload = json.dumps({
            'onus_external_ids': onus_external_ids,
            'upload_speed_profile_name': upload_speed_profile_name,
            'download_speed_profile_name': download_speed_profile_name
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/bulk_update_speed_profiles',
            method='POST',
            payload=payload
        )

    def update_service_port(self, onu_external_id, service_port, cvlan=None, tag_transform_mode=None,
                            use_other_all_tls_vlan=None,
                            vlan=None, upload_speed_profile_name=None, download_speed_profile_name=None):

        payload = json.dumps({
            'service_port': service_port,
            'cvlan': cvlan,
            'tag_transform_mode': tag_transform_mode,
            'use_other_all_tls_vlan': use_other_all_tls_vlan,
            'vlan': vlan,
            'upload_speed_profile_name': upload_speed_profile_name,
            'download_speed_profile_name': download_speed_profile_name
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/update_service_port/{onu_external_id}',
            method='POST',
            payload=payload
        )

    def set_ethernet_port_lan(self, onu_external_id, ethernet_port, dhcp):

        payload = json.dumps({
            'ethernet_port': ethernet_port,
            'dhcp': dhcp
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/update_service_port/{onu_external_id}',
            method='POST',
            payload=payload
        )

    def set_ethernet_port_iptv(self, onu_external_id, ethernet_port, dhcp):
        payload = json.dumps({
            'ethernet_port': ethernet_port,
            'dhcp': dhcp
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/set_ethernet_port_iptv/{onu_external_id}',
            method='POST',
            payload=payload
        )

    def set_ethernet_port_access(self, onu_external_id, ethernet_port, vlan, dhcp):
        payload = json.dumps({
            'ethernet_port': ethernet_port,
            'vlan': vlan,
            'dhcp': dhcp
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/set_ethernet_port_access/{onu_external_id}',
            method='POST',
            payload=payload
        )

    def set_ethernet_port_hybrid(self, onu_external_id, ethernet_port, vlan, allowed_vlans, dhcp):
        payload = json.dumps({
            'ethernet_port': ethernet_port,
            'vlan': vlan,
            'allowed_vlans': allowed_vlans,
            'dhcp': dhcp
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/set_ethernet_port_hybrid/{onu_external_id}',
            method='POST',
            payload=payload
        )

    def set_ethernet_port_trunk(self, onu_external_id, ethernet_port, allowed_vlans, dhcp):
        payload = json.dumps({
            'ethernet_port': ethernet_port,
            'allowed_vlans': allowed_vlans,
            'dhcp': dhcp
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/set_ethernet_port_trunk/{onu_external_id}',
            method='POST',
            payload=payload
        )

    def set_ethernet_port_transparent(self, onu_external_id, ethernet_port, dhcp):
        payload = json.dumps({
            'ethernet_port': ethernet_port,
            'dhcp': dhcp
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/set_ethernet_port_transparent/{onu_external_id}',
            method='POST',
            payload=payload
        )

    def shutdown_ethernet_port(self, onu_external_id, ethernet_port):
        payload = json.dumps({
            'ethernet_port': ethernet_port
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/shutdown_ethernet_port/{onu_external_id}',
            method='POST',
            payload=payload
        )

    def set_wifi_port_lan(self, onu_external_id, wifi_port, dhcp, ssid, password, authentication_mode):
        payload = json.dumps({
            'wifi_port': wifi_port,
            'dhcp': dhcp,
            'ssid': ssid,
            'password': password,
            'authentication_mode': authentication_mode
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/set_wifi_port_lan/{onu_external_id}',
            method='POST',
            payload=payload
        )

    def set_wifi_port_iptv(self, onu_external_id, wifi_port, dhcp, ssid, password, authentication_mode):
        payload = json.dumps({
            'wifi_port': wifi_port,
            'dhcp': dhcp,
            'ssid': ssid,
            'password': password,
            'authentication_mode': authentication_mode
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/set_wifi_port_iptv/{onu_external_id}',
            method='POST',
            payload=payload
        )

    def set_wifi_port_access(self, onu_external_id, wifi_port, vlan, dhcp, ssid, password, authentication_mode):
        payload = json.dumps({
            'wifi_port': wifi_port,
            'vlan': vlan,
            'dhcp': dhcp,
            'ssid': ssid,
            'password': password,
            'authentication_mode': authentication_mode
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/set_wifi_port_access/{onu_external_id}',
            method='POST',
            payload=payload
        )

    def set_wifi_port_hybrid(self, onu_external_id, wifi_port, vlan, allowed_vlans, dhcp, ssid, password,
                             authentication_mode):
        payload = json.dumps({
            'wifi_port': wifi_port,
            'vlan': vlan,
            'allowed_vlans': allowed_vlans,
            'dhcp': dhcp,
            'ssid': ssid,
            'password': password,
            'authentication_mode': authentication_mode
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/set_wifi_port_hybrid/{onu_external_id}',
            method='POST',
            payload=payload
        )

    def set_wifi_port_trunk(self, onu_external_id, wifi_port, allowed_vlans, dhcp, ssid, password, authentication_mode):
        payload = json.dumps({
            'wifi_port': wifi_port,
            'allowed_vlans': allowed_vlans,
            'dhcp': dhcp,
            'ssid': ssid,
            'password': password,
            'authentication_mode': authentication_mode
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/set_wifi_port_trunk/{onu_external_id}',
            method='POST',
            payload=payload
        )

    def set_wifi_port_transparent(self, onu_external_id, wifi_port, dhcp, ssid, password, authentication_mode):
        payload = json.dumps({
            'wifi_port': wifi_port,
            'dhcp': dhcp,
            'ssid': ssid,
            'password': password,
            'authentication_mode': authentication_mode
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/set_wifi_port_transparent/{onu_external_id}',
            method='POST',
            payload=payload
        )

    def shutdown_wifi_port(self, onu_external_id, wifi_port):
        payload = json.dumps({
            'wifi_port': wifi_port
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/shutdown_wifi_port/{onu_external_id}',
            method='POST',
            payload=payload
        )

    def enable_iptv(self, onu_external_id, vlan, cvlan, svlan, tag_transform_mode, upload_speed_profile_name,
                    download_speed_profile_name, allowed_macs, filtered_macs):
        payload = json.dumps({
            'vlan': vlan,
            'cvlan': cvlan,
            'svlan': svlan,
            'tag_transform_mode': tag_transform_mode,
            'upload_speed_profile_name': upload_speed_profile_name,
            'download_speed_profile_name': download_speed_profile_name,
            'allowed_macs': allowed_macs,
            'filtered_macs': filtered_macs
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/enable_iptv/{onu_external_id}',
            method='POST',
            payload=payload
        )

    def disable_iptv(self, onu_external_id):
        return self._make_smartolt_request(
            endpoint=f'/api/onu/disable_iptv/{onu_external_id}',
            method='POST'
        )

    def enable_catv(self, onu_external_id):
        return self._make_smartolt_request(
            endpoint=f'/api/onu/enable_catv/{onu_external_id}',
            method='POST'
        )

    def bulk_enable_catv(self, onu_external_ids):
        payload = json.dumps({
            'onu_external_ids': onu_external_ids
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/bulk_enable_catv',
            method='POST',
            payload=payload
        )

    def disable_catv(self, onu_external_id):
        return self._make_smartolt_request(
            endpoint=f'/api/onu/disable_catv/{onu_external_id}',
            method='POST'
        )

    def bulk_disable_catv(self, onu_external_ids):
        payload = json.dumps({
            'onu_external_ids': onu_external_ids
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/bulk_disable_catv',
            method='POST',
            payload=payload
        )

    def reboot(self, onu_external_id):
        return self._make_smartolt_request(
            endpoint=f'/api/onu/reboot/{onu_external_id}',
            method='POST'
        )

    def resync_config(self, onu_external_id):
        return self._make_smartolt_request(
            endpoint=f'/api/onu/resync_config/{onu_external_id}',
            method='POST'
        )

    def restore_factory_defaults(self, onu_external_id):
        return self._make_smartolt_request(
            endpoint=f'/api/onu/restore_factory_defaults/{onu_external_id}',
            method='POST'
        )

    def disable_onu(self, onu_external_id):
        return self._make_smartolt_request(
            endpoint=f'/api/onu/disable/{onu_external_id}',
            method='POST'
        )

    def bulk_disable(self, onu_external_ids):
        payload = json.dumps({
            'onu_external_ids': onu_external_ids
        })
        return self._make_smartolt_request(
            endpoint=f'/api/onu/bulk_disable',
            method='POST',
            payload=payload
        )

    def enable_onu(self, onu_external_id):
        return self._make_smartolt_request(
            endpoint=f'/api/onu/enable/{onu_external_id}',
            method='POST'
        )

    def bulk_enable(self, onu_external_ids):
        payload = json.dumps({
            'onu_external_ids': onu_external_ids
        })
        return self._make_smartolt_request(
            endpoint='/api/onu/bulk_enable',
            method='POST',
            payload=payload
        )

    def delete_onu(self, onu_external_id):
        return self._make_smartolt_request(
            endpoint=f'/api/onu/delete/{onu_external_id}',
            method='POST'
        )


    def action_authorize_onu(self, onu_id, zone, onu_mode='Routing', upload_speed='300M',
                             download_speed='300M', contract_number='12345'):
        authorize = {
            'state': False,
            'message': ''
        }
        try:
            if onu_id:
                olt_id = onu_id['olt_id']
                json_data_vlan = self.get_vlans(olt_id)
                if json_data_vlan.get('status') and json_data_vlan.get('response_code') == 'success':
                    vlans = json_data_vlan['data']['response']
                    # _logger.info("vlans: %s", vlans)
                    vlan_dict = next((item for item in vlans if item["scope"] == 'internet'), None)
                    # _logger.info("vlan_dict: %s", vlan_dict)
                    vlan = vlan_dict['vlan']
                    payload_authorize = {
                        'olt_id': olt_id,
                        'pon_type': onu_id['pon_type'],
                        'board': str(onu_id['board']),
                        'port': str(onu_id['port']),
                        'sn': onu_id['sn'],
                        'onu_type': onu_id['onu_type_name'],
                        'onu_mode': onu_mode,
                        'vlan': vlan,
                        'zone': zone,
                        #'odb': 'none',
                        'name': contract_number,
                        #'address_or_comment': partner_street,
                        #'onu_external_id': onu_id['sn'],
                        #'upload_speed_profile_name': upload_speed_profile_name,
                        #'download_speed_profile_name': download_speed_profile_name
                    }
                    json_data_authorize = self.authorize_onu(payload_authorize)
                    _logger.info("Respuesta authorize_onu: %s", json_data_authorize)
                    if json_data_authorize.get('status') and json_data.get('response_code') == 'success':
                        authorize.update({'state': True})
                    else:
                        authorize.update({'state': False})
        except Exception as e:
            _logger.exception("Exception authorize_onu: %s", str(e))
            authorize.update({'state': False, 'message': str(e)})
        return authorize
