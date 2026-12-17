"""Short-lived Maps credentials held only in memory; never print signing material."""
import time
from pathlib import Path

import httpx
import jwt


class MapsTokenProvider:
    def __init__(self, team_id: str, key_id: str, key_path: Path):
        self.team_id, self.key_id, self.key_path = team_id, key_id, key_path
        self._token = ''
        self._expires_at = 0

    def access_token(self) -> str:
        if self._token and time.time() < self._expires_at - 120:
            return self._token
        now = int(time.time())
        auth = jwt.encode({'iss': self.team_id, 'iat': now - 30, 'exp': now + 3600, 'scope': 'server_api'},
                          self.key_path.read_bytes(), algorithm='ES256',
                          headers={'kid': self.key_id, 'typ': 'JWT'})
        with httpx.Client(timeout=30) as client:
            response = client.get('https://maps-api.apple.com/v1/token',
                                  headers={'Authorization': 'Bearer ' + auth})
        if response.status_code != 200:
            raise RuntimeError(f'Maps token exchange failed: HTTP {response.status_code}')
        body = response.json()
        if not isinstance(body.get('accessToken'), str) or not body['accessToken']:
            raise RuntimeError('Maps token exchange returned no access token')
        self._token = body['accessToken']
        self._expires_at = time.time() + int(body['expiresInSeconds'])
        return self._token
