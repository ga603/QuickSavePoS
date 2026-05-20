import requests
import base64
from datetime import datetime

def get_access_token():
    # Helper to get the Safaricom Token
    consumer_key = "oiMLP2WZ1spPE2iBTvhkuGeoPc9dXyDvfWILx5x6Q5ohFcU8"
    consumer_secret = "gUu7o7YFkcmRGIepiy1QcrgXBpexkGL5L3zYJCZQoUzOm6lvWYlXw7pFEf5sGGZq"
    api_URL = "https://sandbox.safaricom.co.ke/oauth/v1/generate?grant_type=client_credentials"
    r = requests.get(api_URL, auth=(consumer_key, consumer_secret))
    return r.json().get('access_token')

def trigger_stk_push(amount, phone_number):
    business_short_code = "174379"
    passkey = "bfb279f9aa9bdbcf158e97dd71a467cd2e0c893059b10f78e6b72ada1ed2c919"
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    password = base64.b64encode((business_short_code + passkey + timestamp).encode()).decode()
    
    # FOR THE DEMO: We use KES 1
    test_amount = 1 
    
    payload = {    
        "BusinessShortCode": business_short_code,    
        "Password": password,    
        "Timestamp": timestamp,    
        "TransactionType": "CustomerPayBillOnline",    
        "Amount": test_amount,    
        "PartyA": "254791226457", # YOUR PHONE NUMBER
        "PartyB": business_short_code,    
        "PhoneNumber": "254791226457", # YOUR PHONE NUMBER
        "CallBackURL": "https://mydomain.com/path",    
        "AccountReference": "QuickSaveMart",    
        "TransactionDesc": "Demo Payment"
    }
    
    headers = {"Authorization": f"Bearer {get_access_token()}"}
    response = requests.post(
        "https://sandbox.safaricom.co.ke/mpesa/stkpush/v1/processrequest",
        json=payload,
        headers=headers
    )
    return response.json()