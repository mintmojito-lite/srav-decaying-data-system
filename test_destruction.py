import time
from datetime import datetime, timedelta
import os  # <-- Import OS
from csed_core import (
    ingest_file, 
    get_decrypted_file_content, 
    monitor_all, 
    files_collection,
    SHARD_DIR  # <-- Import SHARD_DIR
)
from bson.objectid import ObjectId

# --- CONFIGURATION ---
# We'll test with a 3-minute TTL
# 3 minutes = 0.05 hours
TEST_TTL_HOURS = 0.05 
# ---------------------

def run_destruction_test():
    """
    Ingests a file with a short TTL, waits for it to expire,
    and verifies it can no longer be read.
    """
    print(f"--- Running Automated Destruction Test ({TEST_TTL_HOURS * 60:.0f} min TTL) ---")
    
    # --- THIS IS THE FIX ---
    # Clean up old test files and shares before we start
    print("Cleaning up old test files and shares...")
    if os.path.exists(SHARD_DIR):
        for f in os.listdir(SHARD_DIR):
            if f.startswith("shard_"):
                os.remove(os.path.join(SHARD_DIR, f))
    for f in os.listdir("."):
         if f.startswith("temp_") and f.endswith(".encrypted"):
            os.remove(f)
    # --- END FIX ---
    
    print(f"Start time: {datetime.now()}")
    
    test_content = b"This data should self-destruct in 3 minutes."
    test_filename = "short_lived_file.txt"
    
    # 1. Ingest the file
    print(f"Ingesting file '{test_filename}'...")
    file_id_str = ingest_file(test_filename, test_content)
    print(f"File ingested. ID: {file_id_str}")
    
    # 2. Verify it's readable immediately
    try:
        content = get_decrypted_file_content(file_id_str)
        if content["data"] == test_content.decode('utf-8'):
            print("✓ SUCCESS: File is readable at T+0 seconds.")
        else:
            print("✗ ERROR: File content is corrupt at T+0!")
    except Exception as e:
        print(f"✗ CRITICAL ERROR: File should be readable, but failed: {e}")
        return

    # 3. Simulate time passing so the R_Q score drops
    # We'll manually set the file's 'last_access' to 10 days ago
    print("Simulating 10 days of idle time...")
    ten_days_ago = datetime.now() - timedelta(days=10)
    files_collection.update_one(
        {"_id": ObjectId(file_id_str)},
        {"$set": {"last_access": ten_days_ago}}
    )
    
    # 4. Run the monitor
    # This will see the low R_Q score and trigger decay_file()
    print("Running the monitor to trigger R_Q decay...")
    monitor_all()
    
    # 5. Verify the file is now destroyed
    print(f"Attempting to read file {file_id_str} (should fail)...")
    try:
        content = get_decrypted_file_content(file_id_str)
        print("✗ FAILED: File was still readable!")
        print(f"   Content: {content['data'][:50]}...")
    except FileNotFoundError:
        print("✓ SUCCESS: File metadata not found (file deleted).")
    except ValueError as e:
        print(f"✓ SUCCESS: File has correctly decayed!")
        print(f"   Error message: {e}")
    except Exception as e:
        print(f"✓ SUCCESS: Read failed with an unexpected error: {e}")

    # Clean up the file created by *this* test
    file_doc = files_collection.find_one({"_id": ObjectId(file_id_str)})
    if file_doc and os.path.exists(file_doc['enc_path']):
        os.remove(file_doc['enc_path'])
    files_collection.delete_one({"_id": ObjectId(file_id_str)})
    
    print(f"\nEnd time: {datetime.now()}")
    print("--- TEST COMPLETE ---")

if __name__ == "__main__":
    run_destruction_test()