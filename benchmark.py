import time
import os
import shutil  # Import shutil to safely delete the directory
from csed_core import (
    generate_key,
    encrypt_file,
    shard_key,
    recover_key,
    SHARD_DIR,
    SHARD_THRESHOLD_K
)

# --- CONFIGURATION ---
RUNS = 20  # How many times to run the test to get an average
TEST_FILE_NAME = "benchmark_test_file.tmp"
TEST_CONTENT = b"This is test data for the benchmark." * 1000 # ~3.5MB file
# ---------------------

def run_benchmark():
    print(f"--- Running Performance Benchmark ({RUNS} runs) ---")
    
    timings = {
        "encryption": [],
        "sharding": [],
        "recovery": []
    }
    
    # Create a test file to encrypt
    with open(TEST_FILE_NAME, "wb") as f:
        f.write(TEST_CONTENT)
    
    for i in range(RUNS):
        print(f"Run {i+1}/{RUNS}...")
        
        # --- 1. Test Encryption ---
        key = generate_key()
        start_time = time.perf_counter()
        
        enc_path = encrypt_file(TEST_FILE_NAME, key)
        
        end_time = time.perf_counter()
        timings["encryption"].append((end_time - start_time) * 1000) # in ms
        
        # --- 2. Test Key Sharding ---
        start_time = time.perf_counter()
        
        shares = shard_key(key) # This also writes to disk
        
        end_time = time.perf_counter()
        timings["sharding"].append((end_time - start_time) * 1000) # in ms
        
        # --- 3. Test Key Recovery ---
        
        # *** THIS IS THE FIX: ***
        # We must clear the list for this run
        shares_to_use = [] 
        
        shard_files = [f for f in os.listdir(SHARD_DIR) if f.startswith("shard_")][:SHARD_THRESHOLD_K]
        for filename in shard_files:
            x_str = filename.split("_")[1]
            with open(os.path.join(SHARD_DIR, filename), "r") as f:
                y_hex = f.read()
            shares_to_use.append((int(x_str), y_hex))

        start_time = time.perf_counter()
        
        recovered_key = recover_key(shares_to_use)
        
        end_time = time.perf_counter()
        timings["recovery"].append((end_time - start_time) * 1000) # in ms
        
        # --- Cleanup for next run ---
        os.remove(enc_path)
        # Clean out the shards directory completely
        for f in os.listdir(SHARD_DIR):
            if f.startswith("shard_"):
                os.remove(os.path.join(SHARD_DIR, f))

    # --- Calculate Averages ---
    avg_encrypt = sum(timings["encryption"]) / RUNS
    avg_shard = sum(timings["sharding"]) / RUNS
    avg_recover = sum(timings["recovery"]) / RUNS
    total_ingest = avg_encrypt + avg_shard

    print("\n--- Benchmark Results (Averages) ---")
    print(f"File Encryption: {avg_encrypt:.2f} ms")
    print(f"Key Sharding (to disk): {avg_shard:.2f} ms")
    print("-----------------------------------")
    print(f"Total Ingestion Time: {total_ingest:.2f} ms")
    print(f"Key Recovery Time: {avg_recover:.2f} ms")
    
    # Final cleanup
    os.remove(TEST_FILE_NAME)
    if os.path.exists(SHARD_DIR):
        shutil.rmtree(SHARD_DIR) # Remove the whole folder
    print("\nBenchmark complete. Cleaned up temp files.")

if __name__ == "__main__":
    run_benchmark()