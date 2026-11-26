from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import base64
import os

key = AESGCM.generate_key(256)
aesgcm = AESGCM(key)
nonce = os.urandom(12)


with open('secret.key','wb') as f:
    f.write(base64.urlsafe_b64encode(key))


