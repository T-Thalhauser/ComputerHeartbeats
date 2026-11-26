from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import base64
import os
import hashlib,hmac,secrets
def mk_encrypt():
    key = AESGCM.generate_key(256)
    with open('secret.key','wb') as f:
        f.write(base64.urlsafe_b64encode(key))
def mk_api(prefix = 'heartbeat_live'):
    raw_token = secrets.token_urlsafe(64)
    full_key = f"{prefix}_{raw_token}"
    key_hash = hashlib.sha256(full_key.encode('UTF-8')).hexdigest()
    with open('api.key','w') as f:
        f.write(full_key)
        f.write("\n=====================================\n")
        f.write(key_hash)

if __name__ == '__main__':
    mode = int(input("Enter 0 for Encryption Key, 1 for API_Key"))
    if mode == 0:
        mk_encrypt()
    elif mode == 1:
        mk_api()
    else:
        print("Error - Invalid Input")
