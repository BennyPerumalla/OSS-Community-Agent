"""Rule-based moderation: profanity, personal data, leaked secrets and unsafe content."""

import re
from typing import Any, Dict, List, Tuple

# Credentials with a recognisable shape. Each match is redacted before storage.
SECRET_PATTERNS: Dict[str, str] = {
    "Groq API key": r"\bgsk_[A-Za-z0-9]{20,}",
    "Anthropic API key": r"\bsk-ant-[A-Za-z0-9_-]{20,}",
    "OpenAI API key": r"\bsk-(?!ant-)(?:proj-)?[A-Za-z0-9_-]{20,}",
    "GitHub token": r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})",
    "AWS access key": r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b",
    "Google API key": r"\bAIza[A-Za-z0-9_-]{35}",
    "Slack token": r"\bxox[abprs]-[A-Za-z0-9-]{10,}",
    "Stripe key": r"\b[sr]k_(?:live|test)_[A-Za-z0-9]{16,}",
    "private key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)",
    "URL with password": r"\b[a-z][a-z0-9+.-]*://[^\s:/@]+:[^\s@/]+@[^\s]+",
}

# name=value assignments where the name says the value is a credential.
_ASSIGNED_SECRET = re.compile(
    r"\b([\w-]*(?:api[_-]?key|secret|token|password|passwd)[\w-]*)(\s*[=:]\s*['\"]?)([^\s'\"`<>]{12,})", re.IGNORECASE
)


def _looks_random(value: str) -> bool:
    """Real credentials mix letters and digits; docs use words such as your_api_key."""
    placeholder = re.search(r"your|example|placeholder|xxx|\.\.\.|\*{3}", value, re.IGNORECASE)
    return not placeholder and bool(re.search(r"\d", value)) and bool(re.search(r"[A-Za-z]", value))


def redact_secrets(text: str) -> Tuple[str, List[str]]:
    """Replace leaked credentials with a marker and list which kinds were found."""
    redacted, found = text or "", []
    for kind, pattern in SECRET_PATTERNS.items():
        redacted, count = re.subn(pattern, f"[REDACTED {kind}]", redacted)
        if count:
            found.append(kind)

    def replace(match: "re.Match[str]") -> str:
        if match.group(3).startswith("[REDACTED") or not _looks_random(match.group(3)):
            return match.group(0)
        if "credential" not in found:
            found.append("credential")
        return f"{match.group(1)}{match.group(2)}[REDACTED credential]"

    return _ASSIGNED_SECRET.sub(replace, redacted), found

# Enhanced comprehensive keyword lists for better moderation
FLAGGED_KEYWORDS = [
    # Personal Information
    "personal information", "private details", "phone number", "email address", 
    "ssn", "social security number", "credit card", "bank account",
    "home address", "full name", "driver license", "passport number",
    
    # Security/Safety
    "unsafe command", "malicious code", "virus", "malware", "hack", "exploit",
    "delete system32", "rm -rf", "format c:", "sudo rm",
    
    # Inappropriate Content
    "spam", "scam", "phishing", "illegal download", "pirated software",
    "cracked version", "keygen", "serial number", "license crack"
]

# Enhanced profanity list (basic - in production, use a dedicated library)
PROFANE_WORDS = [
    "damn", "hell", "stupid", "idiot", "moron", "dumb", "shit", "crap",
    "fuck", "fucking", "bitch", "bastard", "asshole", "piss"
]

# Enhanced regular expressions for comprehensive PII detection
PII_PATTERNS = {
    "phone_number": r"\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b",
    "email_address": r"\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b",
    "ssn": r"\b\d{3}[-.]?\d{2}[-.]?\d{4}\b",
    "credit_card": r"\b(?:\d{4}[-\s]?){3}\d{4}\b",
    "ip_address": r"\b(?:\d{1,3}\.){3}\d{1,3}\b",
    "url_with_credentials": r"https?://[^\s]*:[^\s]*@[^\s]+",
    "api_key_pattern": r"\b(?:api[_-]?key|token|secret)[=:\s]['\"]?[a-zA-Z0-9_-]{20,}['\"]?",
    "bitcoin_address": r"\b[13][a-km-zA-HJ-NP-Z1-9]{25,34}\b"
}

def analyze_text(text: str) -> Dict[str, Any]:
    """
    Analyzes the given text for potential moderation issues.

    This function performs a series of checks and returns a structured
    report. The checks include profanity, personally identifiable information (PII),
    and a list of flagged keywords.

    Args:
        text (str): The text to be analyzed. May be None or empty.

    Returns:
        Dict[str, Any]: A dictionary containing a summary of the moderation results.
    """
    report = {
        "is_flagged": False,
        "flags": []
    }

    # Normalize input
    safe_text = text or ""

    # Enhanced profanity checking with context awareness
    check_profanity(safe_text, report)

    check_pii(safe_text, report)
    
    check_keywords(safe_text, report)

    _, secrets = redact_secrets(safe_text)
    for kind in secrets:
        report["is_flagged"] = True
        report["flags"].append({"type": "secret", "severity": "critical", "message": f"Leaked {kind} detected"})

    report["risk_score"] = _risk_score(report["flags"])
    report["safety_score"] = round(1.0 - report["risk_score"], 2)
    return report


def _risk_score(flags: List[Dict[str, Any]]) -> float:
    """Combine flags into one risk value: 0.0 is clean and 1.0 is unsafe to post."""
    risk = 0.0
    for flag in flags:
        if flag["type"] == "secret":
            risk = 1.0
        elif flag["type"] == "pii":
            risk = max(risk, flag.get("confidence", 0.5))
        elif flag["type"] == "profanity":
            risk = max(risk, 0.8 if flag.get("severity") == "high" else 0.3)
        else:
            risk = max(risk, 0.6)
    return round(risk, 2)

def check_profanity(text: str, report: Dict[str, Any]):
    """
    Enhanced profanity detection with context awareness and severity levels.
    
    Uses word boundaries and context to reduce false positives.
    """
    text_lower = text.lower()
    found_profanity = []
    
    for word in PROFANE_WORDS:
        # Use word boundaries to avoid partial matches
        pattern = r'\b' + re.escape(word) + r'\b'
        if re.search(pattern, text_lower):
            found_profanity.append(word)
    
    if found_profanity:
        # Assess severity (mild warnings for less severe words)
        severe_words = ["fuck", "shit", "bitch", "asshole"]
        is_severe = any(word in found_profanity for word in severe_words)
        
        severity = "high" if is_severe else "low"
        report["is_flagged"] = True if is_severe else report.get("is_flagged", False)
        report["flags"].append({
            "type": "profanity", 
            "severity": severity,
            "message": f"Contains potentially inappropriate language: {', '.join(found_profanity[:3])}",
            "words_found": len(found_profanity)
        })

def check_pii(text: str, report: Dict[str, Any]):
    """
    Enhanced PII detection with context awareness and confidence scoring.
    
    Includes validation to reduce false positives for common patterns.
    """
    pii_found = []
    
    for pii_type, pattern in PII_PATTERNS.items():
        matches = re.finditer(pattern, text, re.IGNORECASE)
        for match in matches:
            matched_text = match.group()
            
            # Context-aware validation to reduce false positives
            confidence = _validate_pii_match(pii_type, matched_text, text)
            
            if confidence > 0.3:  # Only flag if confidence is reasonable
                pii_found.append({
                    "type": pii_type,
                    "match": matched_text,
                    "confidence": confidence
                })
    
    if pii_found:
        # Flag as high priority if high-confidence PII detected
        high_confidence = any(item["confidence"] > 0.7 for item in pii_found)
        report["is_flagged"] = True if high_confidence else report.get("is_flagged", False)
        
        for item in pii_found:
            report["flags"].append({
                "type": "pii", 
                "subtype": item["type"],
                "confidence": item["confidence"],
                "message": f"Potential {item['type'].replace('_', ' ')} detected (confidence: {item['confidence']:.1%})"
            })

def _validate_pii_match(pii_type: str, matched_text: str, full_text: str) -> float:
    """
    Validate PII matches to reduce false positives.
    Returns confidence score from 0.0 to 1.0
    """
    if pii_type == "phone_number":
        # Check if it looks like a real phone number
        digits_only = re.sub(r'\D', '', matched_text)
        if len(digits_only) == 10 or (len(digits_only) == 11 and digits_only.startswith('1')):
            return 0.8
        return 0.3
    
    elif pii_type == "email_address":
        # Higher confidence for complete email addresses
        if '@' in matched_text and '.' in matched_text.split('@')[1]:
            return 0.9
        return 0.4
    
    elif pii_type == "ssn":
        # SSN pattern validation
        digits_only = re.sub(r'\D', '', matched_text)
        if len(digits_only) == 9 and not digits_only.startswith('000'):
            return 0.9
        return 0.2
    
    elif pii_type == "credit_card":
        # Basic Luhn algorithm check could be added here
        digits_only = re.sub(r'\D', '', matched_text)
        if 13 <= len(digits_only) <= 19:
            return 0.7
        return 0.3
    
    elif pii_type == "api_key_pattern":
        # API keys are usually longer and have mixed case
        try:
            # Extract the value part after = or : and strip quotes/spaces
            key_part = re.sub(r"^(?:.*[=:\s])?['\"]?(.+?)['\"]?$", r"\1", matched_text).strip()
        except Exception:
            key_part = matched_text
        if len(key_part) >= 20 and any(c.isupper() for c in key_part) and any(c.islower() for c in key_part):
            return 0.8
        return 0.4
    
    # Default confidence for other types
    return 0.5
            
def check_keywords(text: str, report: Dict[str, Any]):
    """
    Checks for a list of predefined flagged keywords.
    """
    for keyword in FLAGGED_KEYWORDS:
        if re.search(rf"(?<!\w){re.escape(keyword)}(?!\w)", text, re.IGNORECASE):
            report["is_flagged"] = True
            report["flags"].append({"type": "keyword", "message": f"Contains flagged keyword: '{keyword}'."})
