import requests

subdomain = "cablecaribe.concable.com.mx"
onu_external_id = "HWTCCF664FBB"
api_key = "ffb27189cbf641708d898e46a3b0977c"

url = f"https://{subdomain}/api/onu/update_onu_speed_profiles/{onu_external_id}"

payload={'upload_speed_profile_name': '175M',
'download_speed_profile_name': '175M'}
files=[

]
headers = {
  'X-Token': f'{api_key}'
}

response = requests.request("POST", url, headers=headers, data=payload, files=files)

print(response.text)