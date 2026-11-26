# Computer Statistics Tracker

Purpose: To allow those with networks of computers to keep track of their statistics in realtime

## Files

### Client.py

Requires: dotenv, cryptography, requests, psutil
Description: This is the little guy that you stick on your servers, you need a .env file in the same directory as its deployed who stores the API url and the computer_id (Note: Must be unique)
Notes: Encrypts the data sent to the main node.

### keygen.py

Requires: cryptography
Description Generates a key (and key file) for both sides of the api, note: does not refresh keys, must do that manually.

### server.py

Requires: FastAPI, cryptography, mypysql,pydantic

Description: Runs the server for the API, decrypts the data from POST /request and serves it to /dashboard
