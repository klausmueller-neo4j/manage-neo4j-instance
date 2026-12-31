import os
import requests
import json
import sys

def get_access_token(user, pwd):
    response = requests.post(
        'https://api.neo4j.io/oauth/token',
        auth=(user, pwd),
        headers={'Content-Type': 'application/x-www-form-urlencoded'},
        data={'grant_type': 'client_credentials'}
    )
    response.raise_for_status()
    return response.json()['access_token']

def get_instances(access_token, tenant_id):
    try:
        response = requests.get(
            f"https://api.neo4j.io/v1/instances?tenantId={tenant_id}",
            headers={
                "Authorization": f"Bearer {access_token}",
                'Content-Type': 'application/json'
            }
        )
    except requests.RequestException as e:
        # requests errors include the URL, which contains the tenant ID
        raise RuntimeError(f"Failed to list instances: {type(e).__name__}") from None
    if not response.ok:
        # Used instead of raise_for_status(), whose message includes the URL with the tenant ID
        raise RuntimeError(f"Failed to list instances: HTTP {response.status_code}")
    return response.json()['data']

def post_instance_action(access_token, dbid, name, action, **kwargs):
    try:
        return requests.post(
            f"https://api.neo4j.io/v1/instances/{dbid}/{action}",
            headers={
                "Authorization": f"Bearer {access_token}",
                'Content-Type': 'application/json'
            },
            **kwargs
        )
    except requests.RequestException as e:
        # requests errors include the URL, which contains the dbid
        raise RuntimeError(f"Failed to {action} instance {name}: {type(e).__name__}") from None

def raise_action_error(response, name, action):
    # Used instead of raise_for_status(), whose message includes the URL with the dbid
    raise RuntimeError(f"Failed to {action} instance {name}: HTTP {response.status_code}")

def pause_instance(access_token, dbid, name):
    response = post_instance_action(access_token, dbid, name, "pause", json={})
    if response.ok:
        print(f"Paused instance {name}")
    else:
        print(response.text.replace(dbid, name))
        raise_action_error(response, name, "pause")

def resume_instance(access_token, dbid, name):
    response = post_instance_action(access_token, dbid, name, "resume")

    if response.ok:
        print(f"Resumed instance {name}")
    elif response.status_code == 400:
        error_response = response.json()
        if "errors" in error_response:
            for error in error_response["errors"]:
                if error.get("reason") == "db-not-running":
                    print(f"Database {name} is not running. Skipping...")
                    return
        raise_action_error(response, name, "resume")
    else:
        raise_action_error(response, name, "resume")

def main(action):
    user = os.getenv('CLIENT_ID')
    pwd = os.getenv('CLIENT_PWD')
    tenant_id = os.getenv('TENANT_ID')
    instance_names_comma = os.getenv('INSTANCE_NAMES_COMMA').split(",")

    if not action in ['start', 'stop']:
        print("Invalid action. Use 'start' or 'stop'.")
        sys.exit(1)

    access_token = get_access_token(user, pwd)
    instances = get_instances(access_token, tenant_id)

    instance_names_to_manage = instance_names_comma

    for instance in instances:
        if instance['name'] in instance_names_to_manage:
            dbid = instance['id']
            if action == 'stop':
                pause_instance(access_token, dbid, instance['name'])
            elif action == 'start':
                resume_instance(access_token, dbid, instance['name'])

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python manage_instances.py [start|stop]")
        sys.exit(1)
    action = sys.argv[1].lower()
    main(action)