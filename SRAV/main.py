import os
import base64
import time
import argparse
import glob
from pathlib import Path
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hmac

# Default secret passphrase (keep secure – override with --secret or env var!)
SECRET = os.getenv('DECAY_SECRET', 'your_secret_passphrase_here_change_me').encode('utf-8')

def derive_key(secret, salt, iterations=100000):
    """
    Derive a Fernet-compatible key using PBKDF2.
    """
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=iterations,
    )
    key = kdf.derive(secret)
    return base64.urlsafe_b64encode(key)

def encrypt_data(data, filename, secret=SECRET):
    """
    Encrypt data (bytes) with contextual key and add expiry ts/HMAC.
    Returns: Bytes payload. (TTL checked on decrypt.)
    """
    salt = (filename.encode('utf-8').hex() + 'sss').encode('utf-8')
    key = derive_key(secret, salt)
    fernet = Fernet(key)
    encrypted = fernet.encrypt(data)
    ts = str(int(time.time())).encode('utf-8')
    h = hmac.HMAC(key, hashes.SHA256())
    h.update(encrypted + ts)
    signature = h.finalize()
    return encrypted + b'|' + ts + b'|' + signature

def decrypt_and_verify(payload, filename, secret=SECRET, ttl=3600):
    """
    Decrypt payload (bytes), verify integrity, and check expiry.
    Returns: Decrypted bytes or raises ValueError.
    """
    salt = (filename.encode('utf-8').hex() + 'sss').encode('utf-8')
    key = derive_key(secret, salt)
    parts = payload.split(b'|')
    if len(parts) != 3:
        raise ValueError("Invalid payload format")
    encrypted, ts_bytes, signature = parts
    h = hmac.HMAC(key, hashes.SHA256())
    h.update(encrypted + ts_bytes)
    try:
        h.verify(signature)
    except Exception:
        raise ValueError("HMAC verification failed – data tampered!")
    ts = int(ts_bytes.decode('utf-8'))
    age = time.time() - ts
    if age > ttl:
        raise ValueError(f"Data decayed! Expired {int(age - ttl)}s ago (TTL: {ttl}s, Age: {int(age)}s)")
    fernet = Fernet(key)
    return fernet.decrypt(encrypted)

def process_batch(command, patterns, ttl=3600, output_dir=None, secret=SECRET, filename_override=None):
    """
    Batch process files: encrypt or decrypt using glob patterns (handles single/multi/literal).
    """
    global SECRET
    if secret:
        SECRET = secret.encode('utf-8')
    
    files = []
    for pattern in patterns if isinstance(patterns, list) else [patterns]:
        # Normalize path for cross-platform glob (handles \ or /)
        norm_pattern = os.path.normpath(pattern).replace('\\', '/')
        expanded = glob.glob(norm_pattern, recursive=False)
        if expanded:
            files.extend(expanded)
        else:
            print(f"Warning: No files match pattern '{pattern}'")
    
    if not files:
        print(f"No files found matching pattern(s): {patterns}")
        return
    
    output_dir = output_dir or '.'
    Path(output_dir).mkdir(exist_ok=True)
    
    successes = 0
    errors = 0
    for i, input_file in enumerate(files, 1):
        try:
            base_name = os.path.basename(input_file)
            # Consistent filename derivation: Full basename for encrypt; strip .enc for decrypt
            if command == 'encrypt':
                derived_filename = base_name  # e.g., 'file1.txt'
            elif command == 'decrypt':
                if not base_name.endswith('.enc'):
                    print(f"[{i}/{len(files)}] Skip: '{input_file}' not .enc")
                    continue
                derived_filename = base_name.replace('.enc', '')  # e.g., 'file1.txt.enc' → 'file1.txt'
            else:
                raise ValueError("Invalid command")
            filename = filename_override or derived_filename
            
            if command == 'encrypt':
                if not os.path.isfile(input_file):
                    print(f"[{i}/{len(files)}] Skip: '{input_file}' not a file")
                    continue
                with open(input_file, 'rb') as f:
                    data = f.read()
                payload = encrypt_data(data, filename, secret=SECRET)
                output_file = os.path.join(output_dir, base_name + '.enc')
                with open(output_file, 'wb') as f:
                    f.write(payload)
                print(f"[{i}/{len(files)}] Encrypted '{input_file}' → '{output_file}' (TTL: {ttl}s, context: {filename})")
                successes += 1
            elif command == 'decrypt':
                with open(input_file, 'rb') as f:
                    payload = f.read()
                decrypted = decrypt_and_verify(payload, filename, secret=SECRET, ttl=ttl)
                output_file = os.path.join(output_dir, base_name.replace('.enc', '.decrypted'))
                with open(output_file, 'wb') as f:
                    f.write(decrypted)
                print(f"[{i}/{len(files)}] Decrypted '{input_file}' → '{output_file}' (valid, no decay)")
                successes += 1
        except Exception as e:
            print(f"[{i}/{len(files)}] Error on '{input_file}': {e}")
            errors += 1
    
    print(f"\nBatch {command} complete: {successes} successes, {errors} errors out of {len(files)} files.")

def main():
    parser = argparse.ArgumentParser(description="Contextual Data Decay: Encrypt/Decrypt files (single or batch) with TTL expiry.")
    parser.add_argument('--secret', type=str, help="Custom secret passphrase (overrides env var).")
    subparsers = parser.add_subparsers(dest='command', help='Commands: encrypt or decrypt.')

    # Encrypt subcommand
    enc_parser = subparsers.add_parser('encrypt', help='Encrypt file(s) with decay (single or batch via patterns).')
    enc_parser.add_argument('input', nargs='+', help='Input file or glob pattern (e.g., *.txt or docs/* or exactfile.txt).')
    enc_parser.add_argument('--ttl', type=int, default=3600, help='TTL in seconds (default: 3600).')
    enc_parser.add_argument('--output-dir', '-d', default='.', help='Output directory for .enc files (default: current).')
    enc_parser.add_argument('--filename', help='Contextual filename for salt (overrides basename).')

    # Decrypt subcommand
    dec_parser = subparsers.add_parser('decrypt', help='Decrypt .enc file(s) if not expired (single or batch).')
    dec_parser.add_argument('input', nargs='+', help='Input .enc file or glob pattern (e.g., *.enc or encrypted/*.enc or exact.enc).')
    dec_parser.add_argument('--ttl', type=int, default=3600, help='TTL in seconds (default: 3600).')
    dec_parser.add_argument('--output-dir', '-d', default='.', help='Output directory for decrypted files (default: current).')
    dec_parser.add_argument('--filename', help='Original filename for salt (overrides derived basename).')

    args = parser.parse_args()

    # Fallback test if no subcommand (no args)
    if not args.command:
        filename = "secret_note.txt"
        data = b"This message auto-expires after 1 hour - contextual crypto magic! Secure with PBKDF2, Fernet, and HMAC."
        ttl = 3600
        print("=== Contextual Data Decay Test (No CLI Args) ===")
        payload = encrypt_data(data, filename)
        print("Encrypted payload (first 50 bytes):", payload[:50])
        try:
            decrypted = decrypt_and_verify(payload, filename, ttl=ttl)
            print("Decrypted (first 50 bytes):", decrypted[:50])
            print("Status: Valid!")
        except Exception as e:
            print("Error:", e)
        time.sleep(2)
        try:
            decrypt_and_verify(payload, filename, ttl=1)
        except Exception as e:
            print("Decay Test:", e)
        return  # Exit after test

    # Handle subcommands (always batch mode – handles single too)
    if args.command in ['encrypt', 'decrypt']:
        process_batch(args.command, args.input, ttl=args.ttl, output_dir=args.output_dir, secret=args.secret, filename_override=args.filename)

if __name__ == "__main__":
    main()