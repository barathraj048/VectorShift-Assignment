# hubspot.py
import json
import secrets
from fastapi import Request, HTTPException
from fastapi.responses import HTMLResponse
import httpx
import asyncio
import base64
import requests
import urllib
from integrations.contact_integration_item import ContactIntegrationItem
from redis_client import add_key_value_redis, get_value_redis, delete_key_redis

CLIENT_ID = 'c1c148ba-257e-4b13-b45c-a8270eb1485f'
CLIENT_SECRET = '5140b992-1502-46dd-84ef-24cfe1570514'
REDIRECT_URI = 'http://localhost:8000/integrations/hubspot/oauth2callback'
AUTHORIZATION_URL = 'https://app.hubspot.com/oauth/authorize'
SCOPE = 'crm.objects.contacts.read crm.objects.contacts.write oauth'


async def authorize_hubspot(user_id, org_id):
    state_data = {
        'state': secrets.token_urlsafe(32),
        'user_id': user_id,
        'org_id': org_id,
    }
    encoded_state = base64.urlsafe_b64encode(json.dumps(state_data).encode('utf-8')).decode('utf-8')
    
    auth_url = (
        f'{AUTHORIZATION_URL}' f'?client_id={urllib.parse.quote(CLIENT_ID)}' f'&scope={urllib.parse.quote(SCOPE)}' f'&redirect_uri={urllib.parse.quote(REDIRECT_URI)}' f'&state={urllib.parse.quote(encoded_state)}')
    await add_key_value_redis(f'hubspot_state:{org_id}:{user_id}', json.dumps(state_data), expire=600)
    return auth_url


async def oauth2callback_hubspot(request: Request):
    if request.query_params.get('error'):
        raise HTTPException(status_code=400, detail=request.query_params.get('error'))
    
    code = request.query_params.get('code')
    encoded_state = request.query_params.get('state')
    state_data = json.loads(base64.urlsafe_b64decode(encoded_state).decode('utf-8'))
    original_state = state_data.get('state')
    user_id = state_data.get('user_id')
    org_id = state_data.get('org_id')
    
    saved_state = await get_value_redis(f'hubspot_state:{org_id}:{user_id}')
    
    if not saved_state or original_state != json.loads(saved_state).get('state'):
        raise HTTPException(status_code=400, detail='State does not match.')
    
    async with httpx.AsyncClient() as client:
        response, _ = await asyncio.gather(
            client.post(
                'https://api.hubapi.com/oauth/v1/token',
                data={
                    'grant_type': 'authorization_code',
                    'client_id': CLIENT_ID,
                    'client_secret': CLIENT_SECRET,
                    'redirect_uri': REDIRECT_URI,
                    'code': code,
                }
            ),
            delete_key_redis(f'hubspot_state:{org_id}:{user_id}'),
        )
    
    await add_key_value_redis(
        f'hubspot_credentials:{org_id}:{user_id}',
        json.dumps(response.json()),
        expire=600
    )
    
    close_window_script = """
    <html>
        <script>
            window.close();
        </script>
    </html>
    """
    return HTMLResponse(content=close_window_script)


async def get_hubspot_credentials(user_id, org_id):
    credentials = await get_value_redis(f'hubspot_credentials:{org_id}:{user_id}')
    
    if not credentials:
        raise HTTPException(status_code=400, detail='No credentials found.')
    
    credentials = json.loads(credentials)
    
    if not credentials:
        raise HTTPException(status_code=400, detail='No credentials found.')
    
    await delete_key_redis(f'hubspot_credentials:{org_id}:{user_id}')
    
    return credentials


def create_integration_item_metadata_object(
    response_json: dict,
) -> ContactIntegrationItem:
    """Creates a contact integration metadata object from the response"""
    properties = response_json.get('properties', {})
    
    contact_integration_item_metadata = ContactIntegrationItem(
        id=response_json.get('id'),
        createdAt=response_json.get('createdAt'),
        updatedAt=response_json.get('updatedAt'),
        firstName=properties.get('firstname'),
        lastName=properties.get('lastname'),
        email=properties.get('email'),
        archived=response_json.get('archived'),
    )
    
    return contact_integration_item_metadata

async def get_items_hubspot(credentials) -> list[dict]:
    """Aggregates all contact metadata relevant for a HubSpot integration"""
    credentials = json.loads(credentials)
    
    response = requests.get(
        'https://api.hubapi.com/crm/v3/objects/contacts',
        headers={
            'Authorization': f'Bearer {credentials.get("access_token")}',
        },
    )
    
    if response.status_code == 200:
        results = response.json().get('results', [])
        list_of_contact_integration_items_metadata = []
        
        for result in results:
            contact_item = create_integration_item_metadata_object(result)
            list_of_contact_integration_items_metadata.append(contact_item.to_dict())
        
        print(f"Returning {len(list_of_contact_integration_items_metadata)} contacts")
        print(list_of_contact_integration_items_metadata)
        return list_of_contact_integration_items_metadata
    
    raise HTTPException(
        status_code=response.status_code,
        detail=f"Failed to fetch contacts from HubSpot: {response.text}")