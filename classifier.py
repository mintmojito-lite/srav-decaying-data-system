import mimetypes
import os # Import os to help with extensions

class WeightedSumClassifier:
    """
    Implements the Weighted Sum Model from the research paper
    to assign a risk score and policy.
    """
    
    # --- Define Keywords and Weights ---
    KEYWORDS = {
        "high": ["confidential", "ssn", "password", "salary", "private", "contract"],
        "medium": ["invoice", "report", "memo", "internal", "presentation"]
    }
    
    WEIGHTS = {
        "source": 0.20,
        "type": 0.30,
        "keywords": 0.40,
        "size": 0.10
    }

    def __init__(self):
        mimetypes.init()

    def _score_source(self, email_source: str) -> float:
        """Scores based on the sender's email domain."""
        
        # --- THIS IS THE FIX ---
        # We added "it@company.com" as a high-risk source
        if email_source.endswith(("@company-legal.com", "@finance.com")) or email_source == "it@company.com":
            return 10.0
        # --- END FIX ---
            
        if email_source.endswith("@company.com"):
            return 5.0
        return 2.0 

    def _score_type(self, filename: str) -> float:
        """Scores based on the file's extension or MIME type."""
        
        _, ext = os.path.splitext(filename)
        ext = ext.lower().strip('.')

        if ext in ["zip", "7z", "rar", "gz"]:
            return 9.0 # High risk (obfuscated content)
        if ext in ["xlsx", "docx", "pptx", "xls", "doc"]:
            return 7.0 # Medium-High risk (Office docs)

        mime_type, _ = mimetypes.guess_type(filename)
        if not mime_type:
            return 3.0 # Unknown type, treat as medium risk
        
        main_type = mime_type.split('/')[0]
        
        if mime_type == "application/octet-stream":
             return 9.0 # High risk
        if main_type == "text" or mime_type in ["application/pdf"]:
            return 6.0 # Medium risk
        if main_type == "image":
            return 1.0 # Low risk
        return 3.0

    def _score_keywords(self, content: bytes) -> float:
        """Scores based on keyword hits in the content."""
        try:
            content_str = content.decode('utf-8', errors='ignore').lower()
        except TypeError:
            content_str = "" 

        for key in self.KEYWORDS["high"]:
            if key in content_str:
                return 10.0 
        
        for key in self.KEYWORDS["medium"]:
            if key in content_str:
                return 7.0 
                
        return 0.0 

    def _score_size(self, content_bytes: int) -> float:
        """Scores based on file size."""
        if content_bytes < 1024: # < 1KB
            return 7.0 
        if content_bytes > 50 * 1024 * 1024: # > 50MB
            return 8.0 
        return 4.0 

    def classify(self, filename: str, content: bytes, source_email: str) -> dict:
        """Runs the full classification and returns the policy."""
        
        s_source = self._score_source(source_email)
        s_type = self._score_type(filename)
        s_keywords = self._score_keywords(content)
        s_size = self._score_size(len(content))
        
        final_score = (
            (s_source * self.WEIGHTS["source"]) +
            (s_type * self.WEIGHTS["type"]) +
            (s_keywords * self.WEIGHTS["keywords"]) +
            (s_size * self.WEIGHTS["size"])
        )
        
        # Tuned thresholds
        if final_score > 7.0: 
            policy = "HIGH-QUARANTINE"
        elif final_score > 3.0:
            policy = "MEDIUM-7D-VANISH"
        else:
            policy = "LOW-24H-VANISH"
            
        return {
            "policy": policy,
            "score": round(final_score, 2),
            "breakdown": {
                "source": round(s_source, 2),
                "type": round(s_type, 2),
                "keywords": round(s_keywords, 2),
                "size": round(s_size, 2)
            }
        }