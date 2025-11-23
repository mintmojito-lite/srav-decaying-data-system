\# Contextual Data Decay Tool



A secure CLI for encrypting/decrypting files with contextual keys and TTL-based auto-expiry. Built for CSED project – protects sensitive data that "decays" after a set time.



\## Features

\- \*\*Contextual Encryption\*\*: Keys derived from filename (prevents reuse across files).

\- \*\*TTL Decay\*\*: Files auto-expire (e.g., 1hr) – decrypt fails post-TTL.

\- \*\*Batch/Single\*\*: Handle one file or globs (e.g., \*.txt).

\- \*\*Secure\*\*: PBKDF2 key derivation, Fernet cipher, HMAC integrity.



\## Setup

1\. Clone: `git clone <your-repo-url>`

2\. Venv: `python -m venv venv` > `venv\\Scripts\\activate` (Windows) or `source venv/bin/activate` (Linux/Mac).

3\. Install: `pip install cryptography`

4\. Secret: Set env `set DECAY\_SECRET=your\_passphrase` (optional).



\## Usage

\- Encrypt: `python main.py encrypt myfile.txt --ttl 3600 --output-dir encrypted`

\- Batch Encrypt: `python main.py encrypt \*.txt --ttl 20`

\- Decrypt: `python main.py decrypt encrypted/myfile.txt.enc --ttl 3600 --output-dir .`

\- Batch Decrypt: `python main.py decrypt encrypted/\*.enc --ttl 20`

\- Demo: `python main.py` (in-memory test).



\## Example Flow

1\. Create `echo "Secret" > secret.txt`

2\. Encrypt: Creates `secret.txt.enc` (TTL=20s).

3\. Decrypt immediate: Gets `secret.txt.decrypted` ("Secret").

4\. Wait 21s+: "Data decayed! Expired 1s ago" – no access.



\## Security Notes

\- Change default SECRET in code/env.

\- .enc files are tamper-proof (wrong context/secret → "HMAC failed").

\- For production: Use strong passphrase; short TTL for temp data.



\## Tech Stack

\- Python 3.8+

\- cryptography lib (Fernet, PBKDF2, HMAC)

\- No GUI – pure CLI for simplicity.



Questions? Check commits or contact \[kindaexample@gmail.com].

