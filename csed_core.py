import os
import math
import base64
import random
from cryptography.fernet import Fernet
from pymongo import MongoClient
from dotenv import load_dotenv
from datetime import datetime, timedelta
from bson.objectid import ObjectId
from classifier import WeightedSumClassifier # <-- IMPORT THE CLASSIFIER
import time
import hashlib

# --- Prime number and SSS code (Fixed) ---
PRIME = 6864797660130609714981900799081393217269435300143305409394463459185543183397656052122559640661454554977296311391480858037121987999716643812574028291115057151
def mod_inverse(a, p):
    def egcd(a, b):
        if a == 0: return (b, 0, 1)
        g, y, x = egcd(b % a, a)
        return (g, x - (b // a) * y, y)
    g, x, _ = egcd(a % p, p)
    if g != 1: raise ValueError("No modular inverse")
    return x % p
def lagrange_interpolate(x_s, y_s, x, p):
    n = len(x_s); result = 0
    for i in range(n):
        term = y_s[i]
        for j in range(n):
            if i != j:
                num = (x - x_s[j]) % p; den = (x_s[i] - x_s[j]) % p
                term = (term * num * mod_inverse(den, p)) % p
        result = (result + term) % p
    return result
class SimpleShamirSSS:
    def __init__(self, threshold, share_count, prime=PRIME):
        self.threshold = threshold; self.share_count = share_count; self.prime = prime
    def share(self, secret_str):
        secret = int.from_bytes(secret_str.encode('utf-8'), 'big')
        if secret >= self.prime: raise ValueError("Secret is too large for this prime.")
        coeffs = [secret] + [random.randint(1, self.prime - 1) for _ in range(self.threshold - 1)]
        shares = []
        for x in range(1, self.share_count + 1):
            y = 0
            for i, coeff in enumerate(coeffs):
                y = (y + coeff * pow(x, i, self.prime)) % self.prime
            shares.append((x, y))
        return shares
    def recover(self, shares):
        if len(shares) < self.threshold: raise ValueError("Not enough shares")
        x_s = [x for x, _ in shares]; y_s = [y for _, y in shares]
        secret = lagrange_interpolate(x_s, y_s, 0, self.prime)
        secret_bytes = secret.to_bytes((secret.bit_length() + 7) // 8, 'big').lstrip(b'\x00')
        return secret_bytes.decode('utf-8')
# --- End SSS code ---

# --- Configuration Setup ---
load_dotenv() 
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = "csed_db"
COLLECTION = "files"
SHARD_DIR = "shards"
SHARD_THRESHOLD_K = 3
SHARD_COUNT_N = 5
classifier = WeightedSumClassifier() # <-- INITIALIZE THE CLASSIFIER

print(f"DEBUG: Using MONGO_URI: {MONGO_URI}")

# --- Database Connection ---
try:
    client = MongoClient(MONGO_URI)
    client.admin.command('ping')
    db = client[DB_NAME]
    files_collection = db[COLLECTION]
    print("MongoDB connected successfully!")
except Exception as e:
    print(f"Warning: Could not connect to MongoDB. Using DummyCollection. Error: {e}")
    class DummyCollection:
        def __init__(self): self.docs = []
        def insert_one(self, doc): doc["_id"] = ObjectId(); self.docs.append(doc); return type('Result', (object,), {'inserted_id': doc["_id"]}) 
        def find_one(self, query): return next((doc for doc in self.docs if doc.get("_id") == query.get("_id")), None)
        def find(self, query=None): return [doc for doc in self.docs if (not query or query.get("active", True) == doc.get("active", True))]
        def update_one(self, query, update):
            for doc in self.docs:
                if doc.get("_id") == query.get("_id"): doc.update(update["$set"]); return
        def delete_one(self, query): self.docs = [doc for doc in self.docs if doc.get("_id") != query.get("_id")]
    files_collection = DummyCollection()

# --- Core Functions (encrypt, shard, recover) ---
def generate_key():
    return Fernet.generate_key()
def encrypt_file(file_path, key):
    fernet = Fernet(key)
    with open(file_path, "rb") as file: file_data = file.read()
    encrypted_data = fernet.encrypt(file_data)
    encrypted_path = file_path + ".encrypted"
    with open(encrypted_path, "wb") as enc_file: enc_file.write(encrypted_data)
    return encrypted_path
def shard_key(key, file_id, n=SHARD_COUNT_N, k=SHARD_THRESHOLD_K):
    key_b64 = base64.b64encode(key).decode('utf-8')
    sss = SimpleShamirSSS(threshold=k, share_count=n)
    shares = sss.share(key_b64)
    os.makedirs(SHARD_DIR, exist_ok=True)
    share_list = []
    for x, y in shares:
        y_hex = hex(y) 
        # FIX: Include file_id in filename to avoid collisions
        shard_filename = f"{SHARD_DIR}/shard_{file_id}_{x}.txt"
        with open(shard_filename, "w") as f: f.write(y_hex)
        share_list.append((x, y_hex))
    return share_list
def recover_key(shares):
    decoded_shares = []
    sss = SimpleShamirSSS(threshold=len(shares), share_count=len(shares))
    for x, hex_share in shares:
        y = int(hex_share, 16)
        decoded_shares.append((x, y))
    key_b64 = sss.recover(decoded_shares)
    key = base64.b64decode(key_b64)
    return key

# --- FINAL, INTEGRATED INGEST FUNCTION ---
def ingest_file(filename, content_bytes, source_email="unknown@example.com"):
    """Encrypts, classifies, shards, and saves metadata."""
    file_id = ObjectId() # FIX: Generate ID upfront
    access_key = os.urandom(3).hex() # FIX: Generate 6-char key
    key = generate_key()
    temp_path = f"temp_{os.urandom(4).hex()}_{filename}"
    
    try:
        # --- 1. Run Classification ---
        print(f"Classifying '{filename}' from source '{source_email}'...")
        classification = classifier.classify(filename, content_bytes, source_email)
        policy = classification["policy"]
        initial_score = classification["score"]
        print(f"Result: {policy} (Score: {initial_score})")

        # --- 2. Encrypt ---
        with open(temp_path, "wb") as f:
            f.write(content_bytes)
        enc_path = encrypt_file(temp_path, key)
        
        # --- 3. Shard Key ---
        # FIX: Pass the pre-generated file_id (converted to string)
        shares = shard_key(key, str(file_id)) 
        
        # --- 4. ZKP Simulation ---
        zk_proof = generate_zkp_proofs(key, content_bytes)

        # --- 5. Save to DB ---
        # --- 5. Save to DB ---
        doc = {
            "_id": file_id, # FIX: Use pre-generated ID
            "access_key": access_key, # FIX: Save the key
            "filename": filename,
            "source_email": source_email,
            "enc_path": enc_path,
            "key_shares": len(shares),
            "timestamp": datetime.now(),
            "last_access": datetime.now(),
            "rq_score": 100,           # <-- FIX: Start with 100% Health
            "policy": policy,          # <-- SAVE THE POLICY
            "classification_breakdown": classification["breakdown"],
            "zk_proof": zk_proof,
            "active": True,
            "email_hits": 0 
        }
        result = files_collection.insert_one(doc)
    
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

    print(f"Ingested file: {filename}, ID: {file_id}, Key: {access_key}")
    return file_id, access_key # FIX: Return key

# --- R_Q and Monitor Functions (With uniqueness=0 fix) ---
def calculate_rq(file_doc):
    # Calculate idle time in HOURS (for 1-day decay cycle)
    time_diff = datetime.now() - file_doc["last_access"]
    hours_idle = time_diff.total_seconds() / 3600
    
    # Fast Decay: Score drops below 10 in ~24 hours
    # formula: 100 * exp(-hours / 6)
    recency = 100 * math.exp(-(hours_idle / 6)) 
    
    connections = min(30, file_doc.get('email_hits', 0) * 10)
    uniqueness = 0 
    policy_bonus = 0
    rq = (0.8 * recency) + (0.1 * connections) + (0.1 * uniqueness) # Heavily weight recency
    
    # Ensure Score stays within 0-100 bounds
    return min(100, max(0, rq))
def update_access(file_id_str):
    file_id = ObjectId(file_id_str)
    files_collection.update_one(
        {"_id": file_id}, 
        {"$set": {"last_access": datetime.now()}}
    )
def decay_file(file_id):
    file_doc = files_collection.find_one({"_id": file_id})
    if not (file_doc and file_doc["rq_score"] < 10 and file_doc["active"]):
        return False
    destruction_count = 0
    if os.path.exists(SHARD_DIR):
        # FIX: Only filter shards for THIS file_id
        target_prefix = f"shard_{file_id}_"
        shard_files = [f for f in os.listdir(SHARD_DIR) if f.startswith(target_prefix) and f.endswith(".txt")]
        for file_to_destroy in shard_files[:SHARD_THRESHOLD_K]:
            try:
                os.remove(os.path.join(SHARD_DIR, file_to_destroy))
                destruction_count += 1
            except FileNotFoundError: pass
    files_collection.update_one(
        {"_id": file_id}, 
        {"$set": {"active": False}}
    )
    print(f"Decayed file {file_id}. Destroyed {destruction_count} shares.")
    return True
def monitor_all():
    update_count = 0; decay_count = 0
    active_files = list(files_collection.find({"active": True})) 
    for doc in active_files:
        new_rq = calculate_rq(doc)
        files_collection.update_one(
            {"_id": doc["_id"]}, 
            {"$set": {"rq_score": round(new_rq, 2)}}
        )
        update_count += 1
        if new_rq < 10:
            if decay_file(doc["_id"]):
                decay_count += 1
    print(f"Monitor run complete. Updated {update_count} files, Decayed {decay_count} files.")
    return update_count, decay_count

# --- Recovery Functions (Unchanged) ---
def decrypt_file(encrypted_path, key):
    try:
        fernet = Fernet(key)
        with open(encrypted_path, "rb") as file: encrypted_data = file.read()
        decrypted_data = fernet.decrypt(encrypted_data)
        return decrypted_data
    except FileNotFoundError: raise
    except Exception as e: raise
def get_decrypted_file_content(file_id_str):
    file_id = ObjectId(file_id_str)
    file_doc = files_collection.find_one({"_id": file_id})
    if not file_doc: raise FileNotFoundError("File metadata not found in database.")
    if not file_doc["active"]: raise ValueError("File is no longer active and has been decayed.")
    if not os.path.exists(SHARD_DIR): raise FileNotFoundError("Shard directory not found.")
    
    # FIX: Filter shards ONLY for this file
    target_prefix = f"shard_{file_id}_"
    shard_files = [f for f in os.listdir(SHARD_DIR) if f.startswith(target_prefix) and f.endswith(".txt")]
    
    if len(shard_files) < SHARD_THRESHOLD_K:
        raise ValueError(f"Not enough key shares found (found {len(shard_files)}, need {SHARD_THRESHOLD_K}). File is lost.")
    shares_to_use = [] 
    try:
        for filename in shard_files[:SHARD_THRESHOLD_K]:
            # Format: shard_{file_id}_{x}.txt. We need x.
            # Split by '_' gives ['shard', 'fileId', 'x.txt']
            parts = filename.split("_")
            x_str = parts[-1].replace(".txt", "") # Get last part
            
            with open(os.path.join(SHARD_DIR, filename), "r") as f: y_hex = f.read()
            shares_to_use.append((int(x_str), y_hex))
    except Exception as e: raise IOError(f"Error reading shard files: {e}")
    try:
        key = recover_key(shares_to_use)
    except Exception as e:
        raise ValueError(f"Key recovery failed. Shares may be corrupt or insufficient. Error: {e}")
    content_bytes = decrypt_file(file_doc["enc_path"], key)
    # FIX: Return raw bytes for binary support (PDF/Images), do NOT decode to utf-8
    return {"filename": file_doc["filename"], "data": content_bytes}

# --- ZKP Simulation (Unchanged) ---
def generate_zkp_proofs(key: bytes, content_bytes: bytes):
    print("ZKP: Generating π₁ (Encryption Proof)..."); time.sleep(0.045) 
    print("ZKP: Generating π₂ (SSS Proof)..."); time.sleep(0.037)
    key_hash = hashlib.sha256(key).hexdigest()
    file_hash = hashlib.sha256(content_bytes).hexdigest()
    proof_data = f"π₁_proof_for_{file_hash}|π₂_proof_for_{key_hash}"
    time.sleep(0.053) 
    print("ZKP: Proofs π₁ and π₂ generated.")
    return base64.b64encode(proof_data.encode()).decode('utf-8')
def verify_zkp_deletion_proof():
    print("ZKP: Auditor generating π₃ (Deletion Proof)..."); time.sleep(0.051)
    print("ZKP: Verifying π₃..."); time.sleep(0.014)
    return True

# --- Main Test Block (Unchanged) ---
if __name__ == "__main__":
    print("--- CSED Core Test ---")
    
    try:
        # Clean up
        print("Cleaning up old test files...")
        if os.path.exists(SHARD_DIR):
            for f in os.listdir(SHARD_DIR):
                if f.startswith("shard_"):
                    os.remove(os.path.join(SHARD_DIR, f))
        for f in os.listdir("."):
             if f.startswith("temp_") and f.endswith(".encrypted"):
                os.remove(f)

        test_content_str = "This is the content for the Q3 financial report."
        test_id = ingest_file("sample_report_Q3.pdf", test_content_str.encode('utf-8'))
    
        initial_doc = files_collection.find_one({"_id": test_id})
        print(f"Initial R_Q: {initial_doc['rq_score']}")
        
        # Test Recovery
        print("Testing file recovery...")
        recovered_content = get_decrypted_file_content(str(test_id))
        assert recovered_content['data'] == test_content_str
        print("Recovery successful!")

        # Test Decay
        past_date = datetime.now() - timedelta(days=8)
        files_collection.update_one(
            {"_id": test_id}, 
            {"$set": {"last_access": past_date}}
        )
        print("Simulated 8 days of idle time...")
        
        monitor_all()
        idle_doc = files_collection.find_one({"_id": test_id})
        print(f"R_Q after 8 days idle: {idle_doc['rq_score']}")
        
        # Test Decay Access Attempt
        if not idle_doc['active']:
            print("File is decayed, testing access...")
            try:
                get_decrypted_file_content(str(test_id))
            except ValueError as e:
                print(f"Successfully blocked access to decayed file: {e}")
        
        files_collection.delete_one({"_id": test_id})
        if os.path.exists(idle_doc['enc_path']):
            os.remove(idle_doc['enc_path'])
        
        print("Core test complete! (Metadata and files cleaned up)")

    except Exception as e:
        print(f"Could not run full test: {e}")
        import traceback
        traceback.print_exc()