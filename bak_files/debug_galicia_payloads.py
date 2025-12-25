import requests, json
url = 'https://www.galicia.ar/services/plazofijo'
payloads = [
    {"currencyCode":"01","channel":"HB","amount":1000000,"term":30},
    {"currencyCode":"01","channel":"HB","amount":1000000,"term":30,"option":"INDIVIDUAL"},
    {"currencyCode":"01","channel":"HB","amount":1000000,"term":30,"option":"simular"},
    {"currencyCode":"01","channel":"HB","amount":1000000,"term":30,"option":"plazoFijo"},
    {"currencyCode":"01","channel":"HB","amount":1000000,"term":30,"product":"plazofijo"},
    {"currencyCode":"01","channel":"HB","amount":1000000,"term":30,"tipo":"INDIVIDUAL"}
]
for p in payloads:
    try:
        r = requests.post(url, json=p, timeout=10)
        print('PAYLOAD:', json.dumps(p, ensure_ascii=False))
        print('STATUS', r.status_code)
        print('BODY', r.text)
    except Exception as e:
        print('ERROR', e)
    print('-'*60)
