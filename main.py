from fastapi import FastAPI, UploadFile, File, HTTPException, Response
from csed_core import (
    ingest_file, 
    update_access, 
    monitor_all, 
    files_collection, 
    get_decrypted_file_content
)
from email_handler import update_rq_from_emails 
from apscheduler.schedulers.background import BackgroundScheduler
from bson.objectid import ObjectId
import uvicorn

app = FastAPI(title="CSED (Contextual Self-Expiring Data) Server")

# --- API Endpoints ---

@app.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    """Endpoint to ingest a new file."""
    try:
        content = await file.read() # Read as bytes
        # 'ingest_file' will now classify this.
        # We don't have a source email, so it will use the default.
        file_id = ingest_file(file.filename, content) 
        return {"file_id": str(file_id), "filename": file.filename, "status": "Ingested successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {e}")

@app.get("/read/{file_id}")
async def read_file(file_id: str):
    """
    Retrieves, decrypts, and returns the content of an active file.
    This action ALSO counts as an access, updating the R_Q.
    """
    if not ObjectId.is_valid(file_id):
        raise HTTPException(status_code=400, detail="Invalid File ID format.")
    
    try:
        # 1. Get decrypted content
        content = get_decrypted_file_content(file_id)
        
        # 2. This access resets the decay timer
        update_access(file_id) 
        
        # 3. Return the file content
        return Response(content=content["data"], media_type="text/plain", headers={
            "Content-Disposition": f"attachment; filename={content['filename']}"
        })

    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="File not found or has decayed.")
    except ValueError as ve:
        # This catches "Not enough shares" or "File is no longer active"
        raise HTTPException(status_code=410, detail=f"File has decayed (cannot recover key): {ve}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"An error occurred: {e}")

@app.post("/access/{file_id}")
def access_file(file_id: str):
    """
    Endpoint to mark a file as accessed, updating its R_Q score.
    (This is a 'ping' that doesn't return the file data)
    """
    try:
        if not ObjectId.is_valid(file_id):
            raise HTTPException(status_code=400, detail="Invalid File ID format.")
        
        update_access(file_id)
        monitor_all() # Optionally run monitor to see immediate R_Q update
        
        return {"file_id": file_id, "status": "Accessed, R_Q updated (check DB)"}
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"File ID not found or error: {e}")

@app.post("/monitor")
def run_monitor_endpoint():
    """Manually trigger the monitor and decay logic."""
    update_count, decay_count = monitor_all()
    return {"status": "Monitor run complete", "files_updated": update_count, "files_decayed": decay_count}

@app.post("/email-scan")
def run_email_scan_endpoint():
    """Manually trigger the email scan and R_Q boost."""
    boosted_count = update_rq_from_emails() 
    return {"status": "Email scan complete", "files_boosted": boosted_count}

@app.get("/files")
def list_files():
    """Lists all files and their current R_Q scores."""
    try:
        files = list(files_collection.find({}, {'filename': 1, 'rq_score': 1, 'active': 1, 'policy': 1}))
        results = [{
            "id": str(f['_id']), 
            "filename": f['filename'], 
            "rq_score": f.get('rq_score', 'N/A'), 
            "policy": f.get('policy', 'N/A'),
            "active": f['active']
        } for f in files]
        return results
    except Exception as e:
         raise HTTPException(status_code=500, detail=f"Could not retrieve files from DB: {e}")

# --- Scheduler Setup ---

scheduler = BackgroundScheduler()
scheduler.add_job(monitor_all, 'interval', minutes=30, id='csed_monitor_job')
scheduler.add_job(update_rq_from_emails, 'interval', hours=1, id='email_scan_job')

@app.on_event("startup")
def start_scheduler():
    print("Starting CSED Background Scheduler...")
    scheduler.start()

@app.on_event("shutdown")
def shutdown_scheduler():
    print("Shutting down CSED Background Scheduler...")
    scheduler.shutdown()

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)