import os.path
import pickle
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from csed_core import files_collection, ObjectId

SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']

def authenticate_gmail():
    """Handles OAuth flow, loading or generating token.pickle."""
    creds = None
    if os.path.exists('token.pickle'):
        with open('token.pickle', 'rb') as token:
            creds = pickle.load(token)
    
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            # Assumes credentials.json is in the project root
            flow = InstalledAppFlow.from_client_secrets_file(
                'credentials.json', SCOPES)
            creds = flow.run_local_server(port=0)
        
        with open('token.pickle', 'wb') as token:
            pickle.dump(creds, token)
    
    return build('gmail', 'v1', credentials=creds)

def get_recent_emails(service, max_results=20):
    """Fetches recent email snippets and subjects."""
    emails = []
    try:
        results = service.users().messages().list(userId='me', maxResults=max_results, q='in:inbox after:7d').execute()
        messages = results.get('messages', [])
        
        for msg in messages:
            msg_data = service.users().messages().get(userId='me', id=msg['id'], format='metadata', metadataHeaders=['Subject']).execute()
            
            headers = msg_data['payload']['headers']
            subject = next((h['value'] for h in headers if h['name'] == 'Subject'), 'No Subject')
            snippet = msg_data['snippet']
            
            emails.append({'subject': subject, 'body': snippet})
            
    except Exception as e:
        print(f"An error occurred fetching emails: {e}")
    return emails

def parse_for_relevance(emails, target_keywords):
    """Scans emails for file names and counts hits."""
    boosts = {}
    for email in emails:
        text = f"{email['subject']} {email['body']}".lower()
        for keyword in target_keywords:
            if keyword.lower() in text:
                # Increment the count of mentions for that file
                boosts[keyword] = boosts.get(keyword, 0) + 1
    return boosts

def update_rq_from_emails():
    """Scans emails and updates the R_Q score in MongoDB."""
    try:
        service = authenticate_gmail()
        
        files = list(files_collection.find({'active': True}, {'filename': 1}))
        keywords = [f['filename'] for f in files]
        
        if not keywords:
            print("Email scan: No active files to check for relevance.")
            return 0

        emails = get_recent_emails(service)
        boosts = parse_for_relevance(emails, keywords)
        
        boosted_count = 0
        for filename, hits in boosts.items():
            # $inc increments the email_hits counter in the DB
            files_collection.update_one(
                {'filename': filename},
                {'$inc': {'email_hits': hits}}
            )
            boosted_count += 1

        print(f"Email scan: Boosted {boosted_count} files with {sum(boosts.values())} total hits.")
        return boosted_count

    except Exception as e:
        print(f"CRITICAL ERROR in Email Handler: {e}")
        return 0


if __name__ == "__main__":
    update_rq_from_emails()