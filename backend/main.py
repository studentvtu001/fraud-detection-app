"""
Fraud Detection API
===================
Endpoints:
  GET  /              – Serves the frontend UI
  GET  /api           – Health check
  POST /check-payment – 6-checkpoint payment fraud analysis
  POST /scan-url      – 6-checkpoint URL/domain fraud analysis
  GET  /history       – Transaction history (legacy)
  GET  /stats         – Transaction statistics (legacy)
"""

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import os, re, sqlite3, hashlib, ipaddress
from datetime import datetime
import joblib
import pandas as pd

# ─── App Init ────────────────────────────────────────────────────────────────
app = FastAPI(title="Fraud Detection API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Database ────────────────────────────────────────────────────────────────
DB_FILE = "database.db"

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS transactions
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  date TEXT, amount REAL, type TEXT,
                  old_balance REAL, new_balance REAL,
                  risk_score REAL, is_high_risk INTEGER)''')
    c.execute('''CREATE TABLE IF NOT EXISTS seen_txn_ids
                 (txn_id TEXT PRIMARY KEY, created_at TEXT)''')
    conn.commit()
    conn.close()

init_db()

# ─── ML Model (legacy /predict support) ──────────────────────────────────────
MODEL_PATH = "model/fraud_model.pkl"
FEATURES_PATH = "model/model_features.pkl"
model = None
model_features = []

def load_model():
    global model, model_features
    if os.path.exists(MODEL_PATH) and os.path.exists(FEATURES_PATH):
        model = joblib.load(MODEL_PATH)
        model_features = joblib.load(FEATURES_PATH)
        print("Model loaded successfully.")
    else:
        print("Warning: Model not found. /predict will use heuristics only.")

load_model()

# ─── In-Memory Sets (for session-level checks) ───────────────────────────────
# Transaction IDs seen in this server session (augments DB)
_session_seen_txn_ids: set = set()

# ─── Static Data ─────────────────────────────────────────────────────────────
BLACKLISTED_ACCOUNTS = {
    "BLACKLISTED_ACCOUNT", "FRAUD123", "SCAMMER456", "BAD_ACTOR",
    "0000000000", "1111111111",
}

SANCTIONED_KEYWORDS = {
    "terrorist", "sanction", "blacklist", "ofac", "blocked",
    "fraud", "scam", "fake",
}

KNOWN_BAD_DOMAINS = {
    "phishing-site.com", "malware-host.net", "scam-pay.xyz",
    "free-prize.win", "account-verify.tk", "secure-bank-update.ml",
    "paypa1.com", "paypai.com", "amaz0n.com", "amazzon.com",
    "arnazon.com", "g00gle.com", "faceb00k.com", "netfl1x.com",
    "microsfot.com", "rnybank.com", "sbionline.net",
}

BRAND_SPOOFING_KEYWORDS = [
    "paypal", "amazon", "netflix", "google", "facebook", "apple",
    "microsoft", "sbi", "hdfc", "icici", "axis", "kotak", "rbi",
    "ebay", "flipkart", "instagram", "twitter", "whatsapp",
    "gmail", "yahoo", "outlook",
]

SUSPICIOUS_TLD = {".tk", ".ml", ".ga", ".cf", ".gq", ".xyz", ".win", ".click", ".loan", ".top"}
SUSPICIOUS_URL_PARAMS = {"login", "verify", "secure", "update", "confirm", "password", "prize", "free", "survey", "winner"}

SUPPORTED_METHODS = {"UPI", "PAYMENT", "CARD", "CASH_OUT", "DEBIT", "NEFT", "TRANSFER", "RTGS", "IMPS"}

UPI_METHOD_TAGS = {"UPI", "PAYMENT"}
CARD_METHOD_TAGS = {"CARD", "CASH_OUT", "DEBIT"}
BANK_METHOD_TAGS = {"NEFT", "TRANSFER", "RTGS", "IMPS"}

UPI_PATTERN = re.compile(r'^[\w.\-]+@[\w]+$')
IBAN_PATTERN = re.compile(r'^[A-Z]{2}\d{2}[A-Z0-9]{1,30}$')
MERCHANT_PATTERN = re.compile(r'^[A-Z0-9_\-]{4,20}$', re.IGNORECASE)
EMAIL_PATTERN = re.compile(r'^[\w.\-+]+@[\w\-]+\.[a-zA-Z]{2,}$')

# ─── Pydantic Schemas ────────────────────────────────────────────────────────

class PaymentCheckRequest(BaseModel):
    transaction_id: str = ""
    amount: float = 0.0
    old_balance: float = 0.0
    new_balance: float = 0.0
    date_initiated: str = ""
    date_posted: str = ""
    account_number: str = ""
    receiver_id: str = ""
    payment_method: str = "UPI"
    email: str = ""
    session_token: str = ""
    # Legacy fields for /predict compatibility
    type: str = "PAYMENT"
    oldbalanceOrg: float = 0.0
    newbalanceOrig: float = 0.0
    merchant_url: str = ""

class UrlCheckRequest(BaseModel):
    url: str

class CheckpointResult(BaseModel):
    checkpoint: str
    status: str          # "SAFE" | "WARNING" | "FAIL"
    details: str

class PaymentCheckResponse(BaseModel):
    transaction_id: str
    amount: float
    account_masked: str
    receiver_id: str
    payment_method: str
    date_initiated: str
    date_posted: str
    checkpoints: List[CheckpointResult]
    verdict: str          # "SAFE" | "SUSPICIOUS" | "FRAUDULENT"
    verdict_reason: str

class UrlCheckResponse(BaseModel):
    url: str
    checkpoints: List[CheckpointResult]
    verdict: str
    verdict_reason: str

# Legacy response model kept for /predict
class TransactionResponse(BaseModel):
    risk_score: float
    is_high_risk: bool
    label: str
    risk_factors: list = []
    transaction_id: str = ""
    account_number: str = ""
    date_initiated: str = ""
    date_posted: str = ""
    receiver_id: str = ""
    status: str = "Completed"

# ─── Helper Utilities ────────────────────────────────────────────────────────

def mask_account(acc: str) -> str:
    if not acc or len(acc) < 4:
        return "XXXX****"
    return "XXXX" + acc[-4:]

def parse_date(s: str):
    """Try to parse various date formats. Returns datetime or None."""
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d %b %Y", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s.strip(), fmt)
        except (ValueError, AttributeError):
            continue
    return None

def is_ip_host(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False

def extract_domain(url: str) -> str:
    """Return the host from a URL."""
    url = url.lower().strip()
    url = re.sub(r'^https?://', '', url)
    url = url.split('/')[0].split('?')[0].split('#')[0]
    return url

def final_verdict(checkpoints: List[CheckpointResult]) -> tuple:
    """Derive final verdict from list of checkpoint results."""
    statuses = [c.status for c in checkpoints]
    fail_checks = [c for c in checkpoints if c.status == "FAIL"]
    warn_checks = [c for c in checkpoints if c.status == "WARNING"]
    if fail_checks:
        reason = "; ".join(c.checkpoint for c in fail_checks[:2])
        return "FRAUDULENT", f"Failed: {reason}"
    if warn_checks:
        reason = "; ".join(c.checkpoint for c in warn_checks[:2])
        return "SUSPICIOUS", f"Warnings in: {reason}"
    return "SAFE", "All checkpoints passed"

# ─── Payment Fraud: 6 Checkpoints ────────────────────────────────────────────

def cp1_transaction_data_consistency(req: PaymentCheckRequest) -> CheckpointResult:
    """1. Transaction Data Consistency"""
    name = "Transaction Data Consistency"
    issues = []

    # Unique TXN ID check
    txn_id = req.transaction_id.strip()
    if not txn_id:
        issues.append("Transaction ID is missing")
    else:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        c.execute("SELECT 1 FROM seen_txn_ids WHERE txn_id=?", (txn_id,))
        row = c.fetchone()
        conn.close()
        if row or txn_id in _session_seen_txn_ids:
            return CheckpointResult(
                checkpoint=name,
                status="FAIL",
                details=f"Transaction ID '{txn_id}' has already been used — possible replay attack."
            )
        # Register it
        _session_seen_txn_ids.add(txn_id)
        try:
            conn = sqlite3.connect(DB_FILE)
            conn.execute("INSERT OR IGNORE INTO seen_txn_ids(txn_id, created_at) VALUES(?,?)",
                         (txn_id, datetime.now().isoformat()))
            conn.commit()
            conn.close()
        except Exception:
            pass

    # Date order check
    d_init = parse_date(req.date_initiated)
    d_post = parse_date(req.date_posted)
    if req.date_initiated and req.date_posted:
        if d_init and d_post:
            if d_init > d_post:
                issues.append("Initiated date is after posted date — invalid timeline")
        else:
            issues.append("Date format could not be parsed")

    # Amount consistency
    if req.amount <= 0:
        issues.append("Transaction amount must be positive")
    if req.old_balance > 0 and req.new_balance > 0:
        expected_new = req.old_balance - req.amount
        if abs(expected_new - req.new_balance) > 1.0:
            issues.append(f"Balance mismatch: expected new balance ≈ {expected_new:.2f}, got {req.new_balance:.2f}")

    if issues:
        sev = "FAIL" if any("replay" in i or "already" in i for i in issues) else "WARNING"
        return CheckpointResult(checkpoint=name, status=sev, details=" | ".join(issues))
    return CheckpointResult(checkpoint=name, status="SAFE", details="Transaction ID unique, dates consistent, amount valid.")

def cp2_account_receiver_validation(req: PaymentCheckRequest) -> CheckpointResult:
    """2. Account & Receiver Validation"""
    name = "Account & Receiver Validation"
    issues = []

    # Account number
    acc = req.account_number.strip().upper()
    if acc in BLACKLISTED_ACCOUNTS:
        return CheckpointResult(checkpoint=name, status="FAIL",
                                details=f"Account '{acc}' is blacklisted.")

    # Receiver ID validation
    recv = req.receiver_id.strip()
    if not recv:
        issues.append("Receiver ID is missing")
    else:
        recv_upper = recv.upper()
        if recv_upper in BLACKLISTED_ACCOUNTS:
            return CheckpointResult(checkpoint=name, status="FAIL",
                                    details=f"Receiver '{recv}' is blacklisted.")
        if any(kw in recv.lower() for kw in SANCTIONED_KEYWORDS):
            return CheckpointResult(checkpoint=name, status="FAIL",
                                    details=f"Receiver '{recv}' matches sanction keywords.")
        # Format check
        method = req.payment_method.upper()
        if method in UPI_METHOD_TAGS and not UPI_PATTERN.match(recv):
            issues.append(f"Receiver '{recv}' does not match UPI handle format (e.g. name@bank)")
        elif method in BANK_METHOD_TAGS and not (IBAN_PATTERN.match(recv) or MERCHANT_PATTERN.match(recv)):
            issues.append(f"Receiver ID format looks unusual for {method}")

    if issues:
        return CheckpointResult(checkpoint=name, status="WARNING", details=" | ".join(issues))
    return CheckpointResult(checkpoint=name, status="SAFE",
                            details=f"Account {mask_account(req.account_number)} validated. Receiver '{recv}' format OK.")

def cp3_payment_method_verification(req: PaymentCheckRequest) -> CheckpointResult:
    """3. Payment Method Verification"""
    name = "Payment Method Verification"
    method = req.payment_method.strip().upper()

    if method not in SUPPORTED_METHODS:
        return CheckpointResult(checkpoint=name, status="FAIL",
                                details=f"Payment method '{method}' is not supported.")

    # Method-receiver match
    recv = req.receiver_id.strip()
    issues = []
    if method in UPI_METHOD_TAGS and recv and "@" not in recv and len(recv) > 2:
        issues.append(f"Method is UPI/PAYMENT but receiver '{recv}' doesn't look like a UPI handle")
    if method in CARD_METHOD_TAGS and UPI_PATTERN.match(recv):
        issues.append(f"Method is Card-based but receiver looks like a UPI ID — possible anomaly")

    if issues:
        return CheckpointResult(checkpoint=name, status="WARNING", details=" | ".join(issues))
    return CheckpointResult(checkpoint=name, status="SAFE",
                            details=f"Method '{method}' is supported and matches receiver type.")

def cp4_fraud_risk_checks(req: PaymentCheckRequest) -> CheckpointResult:
    """4. Fraud Risk Checks"""
    name = "Fraud Risk Checks"
    amount = req.amount
    issues = []
    fail = False

    # AML / high-amount thresholds
    if amount >= 1_000_000:   # ₹10 Lakh+
        fail = True
        issues.append(f"Amount ₹{amount:,.0f} exceeds AML threshold (₹10,00,000)")
    elif amount >= 200_000:    # ₹2 Lakh+
        issues.append(f"Amount ₹{amount:,.0f} is unusually large — flagged for review")
    elif amount >= 50_000:     # ₹50k+
        issues.append(f"Amount ₹{amount:,.0f} is above average; verify it matches your intent")

    # Balance depletion check
    if req.old_balance > 0 and amount >= req.old_balance * 0.95:
        issues.append("Transaction nearly depletes entire account balance — suspicious")
        fail = True

    # Velocity: use ML model if available
    if model:
        method = req.payment_method.upper()
        input_data = {
            'amount': [amount],
            'oldbalanceOrg': [req.old_balance or req.oldbalanceOrg or amount * 2],
            'newbalanceOrig': [req.new_balance or req.newbalanceOrig or amount],
            'type_CASH_OUT': [1 if method in {"CASH_OUT", "CARD"} else 0],
            'type_DEBIT': [1 if method == "DEBIT" else 0],
            'type_PAYMENT': [1 if method in {"UPI", "PAYMENT"} else 0],
            'type_TRANSFER': [1 if method in {"NEFT", "TRANSFER", "RTGS"} else 0],
        }
        df = pd.DataFrame(input_data)
        df = df.reindex(columns=model_features, fill_value=0)
        probs = model.predict_proba(df)
        ml_score = probs[0][1] * 100
        if ml_score >= 80:
            fail = True
            issues.append(f"AI Model: high fraud probability ({ml_score:.1f}%)")
        elif ml_score >= 50:
            issues.append(f"AI Model: moderate fraud probability ({ml_score:.1f}%)")

    if not issues:
        return CheckpointResult(checkpoint=name, status="SAFE",
                                details="Amount within normal range, no unusual patterns detected.")
    status = "FAIL" if fail else "WARNING"
    return CheckpointResult(checkpoint=name, status=status, details=" | ".join(issues))

def cp5_technical_security_validation(req: PaymentCheckRequest) -> CheckpointResult:
    """5. Technical & Security Validation"""
    name = "Technical & Security Validation"
    issues = []
    fail = False

    # Session token
    token = req.session_token.strip()
    if not token:
        issues.append("No session token provided — unverified request origin")
    elif len(token) < 16:
        issues.append("Session token is too short to be valid")
    elif not re.match(r'^[a-zA-Z0-9_\-\.]+$', token):
        issues.append("Session token contains invalid characters")

    # Duplicate / replay (double-check with txn_id hash)
    txn_hash = hashlib.md5(f"{req.transaction_id}{req.amount}".encode()).hexdigest()
    if txn_hash in _session_seen_txn_ids:
        fail = True
        issues.append("Duplicate transaction signature detected — possible replay attack")
    # We don't register here; cp1 already handles txn_id uniqueness

    # Amount precision anomaly (more than 2 decimal places = unusual)
    amount_str = str(req.amount)
    if '.' in amount_str and len(amount_str.split('.')[1]) > 2:
        issues.append("Amount has unusual decimal precision — verify correctness")

    if not issues:
        return CheckpointResult(checkpoint=name, status="SAFE",
                                details="Session token present, no duplicate signatures detected.")
    status = "FAIL" if fail else "WARNING"
    return CheckpointResult(checkpoint=name, status=status, details=" | ".join(issues))

def cp6_compliance_regulatory(req: PaymentCheckRequest) -> CheckpointResult:
    """6. Compliance & Regulatory Checks"""
    name = "Compliance & Regulatory"
    issues = []
    fail = False

    # KYC: email format
    email = req.email.strip()
    if email and not EMAIL_PATTERN.match(email):
        issues.append(f"Email '{email}' does not appear to be a valid KYC email address")

    # AML: very large amounts (₹10L+)
    if req.amount >= 1_000_000:
        fail = True
        issues.append(f"AML Flag: Transaction of ₹{req.amount:,.0f} requires mandatory AML reporting")
    elif req.amount >= 200_000:
        issues.append(f"AML Advisory: Transactions ≥ ₹2,00,000 should comply with RBI reporting norms")

    # Sanctions: receiver
    recv = req.receiver_id.lower()
    for kw in SANCTIONED_KEYWORDS:
        if kw in recv:
            fail = True
            issues.append(f"Receiver matches OFAC/sanctions keyword: '{kw}'")
            break

    # Sanctions: account
    acc = req.account_number.upper()
    if acc in BLACKLISTED_ACCOUNTS:
        fail = True
        issues.append(f"Sender account '{acc}' is on the internal sanctions/blacklist")

    if not issues:
        return CheckpointResult(checkpoint=name, status="SAFE",
                                details="KYC valid, AML limits not exceeded, no sanctions matches.")
    status = "FAIL" if fail else "WARNING"
    return CheckpointResult(checkpoint=name, status=status, details=" | ".join(issues))


# ─── URL Fraud: 6 Checkpoints ────────────────────────────────────────────────

def url_cp1_domain_url_verification(url: str, domain: str) -> CheckpointResult:
    """1. Domain & URL Verification"""
    name = "Domain & URL Verification"
    issues = []
    fail = False

    if not url.startswith("https://"):
        if url.startswith("http://"):
            fail = True
            issues.append("Uses insecure HTTP — no SSL/TLS encryption")
        else:
            issues.append("URL does not start with https:// — protocol unverified")

    if len(url) > 100:
        issues.append(f"URL is very long ({len(url)} chars) — common in phishing links")
    if url.count('-') > 4:
        issues.append(f"Excessive hyphens ({url.count('-')}) in domain — typosquatting indicator")
    if url.count('.') > 4:
        issues.append(f"Multiple subdomains ({url.count('.')}) — suspicious URL structure")

    tld_match = re.search(r'(\.[a-z]{2,}){1,2}$', domain.split('/')[0])
    if tld_match:
        tld = tld_match.group(0)
        if tld in SUSPICIOUS_TLD:
            fail = True
            issues.append(f"TLD '{tld}' is commonly used for malicious sites")

    if is_ip_host(domain.split('/')[0]):
        fail = True
        issues.append("URL uses an IP address instead of a domain — high-risk indicator")

    if not issues:
        return CheckpointResult(checkpoint=name, status="SAFE",
                                details="HTTPS used, domain structure looks normal, TLD is trusted.")
    status = "FAIL" if fail else "WARNING"
    return CheckpointResult(checkpoint=name, status=status, details=" | ".join(issues))

def url_cp2_reputation_blocklist(url: str, domain: str) -> CheckpointResult:
    """2. Reputation & Blocklist Checks"""
    name = "Reputation & Blocklist"
    base_domain = domain.split('/')[0]

    # Check against known bad domains
    if base_domain in KNOWN_BAD_DOMAINS:
        return CheckpointResult(checkpoint=name, status="FAIL",
                                details=f"Domain '{base_domain}' is on the known malicious domains list (PhishTank/OpenPhish stub).")

    # Check for fuzzy brand spoofing (typosquatting heuristic)
    # e.g., "paypa1" "amaz0n" "faceb00k"
    alphanumeric_domain = re.sub(r'[^a-z0-9]', '', base_domain.lower())
    for brand in BRAND_SPOOFING_KEYWORDS:
        brand_clean = re.sub(r'[^a-z]', '', brand)
        # Leet-speak substitution check
        leetified = alphanumeric_domain.replace('0', 'o').replace('1', 'i').replace('3', 'e').replace('4', 'a')
        if brand_clean in leetified and brand_clean not in base_domain.lower():
            return CheckpointResult(checkpoint=name, status="FAIL",
                                    details=f"Domain '{base_domain}' appears to impersonate '{brand}' using leet-speak substitution.")
        # Partial match (brand in domain but domain isn't the real brand)
        if brand_clean in alphanumeric_domain:
            # Check it's not the actual brand (e.g. paypal.com is fine)
            if not re.match(rf'^{brand_clean}\.(com|org|net|io|co\.in|in)$', base_domain.lower()):
                return CheckpointResult(checkpoint=name, status="FAIL",
                                        details=f"Domain '{base_domain}' uses brand keyword '{brand}' — possible phishing impersonation.")

    return CheckpointResult(checkpoint=name, status="SAFE",
                            details="Domain not found in blocklists. No known brand spoofing detected.")

def url_cp3_content_design_analysis(url: str, domain: str) -> CheckpointResult:
    """3. Content & Design Analysis (heuristic, no page fetch)"""
    name = "Content & Design Analysis"
    issues = []
    fail = False
    url_lower = url.lower()

    # Detect impersonation pattern in path
    impersonation_paths = ["secure", "login", "signin", "verify", "account", "update",
                           "confirm", "bank", "wallet", "payment", "checkout"]
    matches = [p for p in impersonation_paths if p in url_lower]
    if matches:
        issues.append(f"URL path contains high-risk banking/auth keywords: {', '.join(matches[:3])}")
        fail = True

    # Multiple brands in the same URL
    brand_hits = [b for b in BRAND_SPOOFING_KEYWORDS if b in url_lower]
    if len(brand_hits) >= 2:
        fail = True
        issues.append(f"URL references multiple brand names ({', '.join(brand_hits[:3])}) — likely cloned page attack")
    elif len(brand_hits) == 1:
        # Check if the domain actually belongs to that brand
        base_domain = domain.split('/')[0]
        brand = brand_hits[0]
        if brand not in base_domain or not re.match(rf'^(www\.)?{brand}\.(com|org|net|co\.|io)', base_domain):
            issues.append(f"Brand keyword '{brand}' in URL path but domain doesn't belong to that brand")

    if not issues:
        return CheckpointResult(checkpoint=name, status="SAFE",
                                details="No suspicious content or brand impersonation patterns in URL structure.")
    status = "FAIL" if fail else "WARNING"
    return CheckpointResult(checkpoint=name, status=status, details=" | ".join(issues))

def url_cp4_technical_security_scan(url: str, domain: str) -> CheckpointResult:
    """4. Technical Security Scan"""
    name = "Technical Security Scan"
    issues = []
    fail = False
    url_lower = url.lower()

    # Suspicious file extensions in URL
    bad_extensions = ['.exe', '.bat', '.cmd', '.msi', '.zip', '.rar', '.js', '.vbs', '.ps1']
    for ext in bad_extensions:
        if ext in url_lower:
            fail = True
            issues.append(f"URL contains suspicious file extension '{ext}' — possible drive-by download")
            break

    # Redirect/obfuscation indicators
    if 'redirect' in url_lower or 'goto' in url_lower or 'url=' in url_lower or 'link=' in url_lower:
        issues.append("URL contains redirect parameters — possible open redirect attack")

    # Data URI / base64 in URL
    if 'data:' in url_lower or 'base64,' in url_lower:
        fail = True
        issues.append("URL contains data URI or base64 encoding — high-risk obfuscation")

    # Encoded characters (% encoding used excessively)
    pct_count = url.count('%')
    if pct_count > 5:
        issues.append(f"URL contains {pct_count} percent-encoded characters — possible obfuscation")
        fail = True

    # Script injection indicators
    if '<script' in url_lower or 'javascript:' in url_lower or 'onerror=' in url_lower:
        fail = True
        issues.append("URL contains script injection markers — XSS/injection risk")

    if not issues:
        return CheckpointResult(checkpoint=name, status="SAFE",
                                details="No malicious scripts, suspicious extensions, or redirect traps detected.")
    status = "FAIL" if fail else "WARNING"
    return CheckpointResult(checkpoint=name, status=status, details=" | ".join(issues))

def url_cp5_transparency_legitimacy(url: str, domain: str) -> CheckpointResult:
    """5. Transparency & Legitimacy"""
    name = "Transparency & Legitimacy"
    base_domain = domain.split('/')[0]
    issues = []
    fail = False

    # IP-only host (no domain name)
    if is_ip_host(base_domain):
        fail = True
        issues.append(f"Site is hosted on a bare IP address ({base_domain}) — no legitimate business registration possible")

    # Very short domain (likely throwaway)
    label = base_domain.split('.')[0]
    if len(label) <= 3 and not label in {'sbi', 'rbi', 'bbc', 'nbc', 'abc'}:
        issues.append(f"Very short domain label '{label}' — often used in throwaway phishing domains")

    # Lack of recognisable TLD for legitimate business
    untrusted_tld = any(base_domain.endswith(t) for t in SUSPICIOUS_TLD)
    if untrusted_tld:
        fail = True
        issues.append("Domain uses a TLD associated with free/anonymous registrations — no traceable ownership")

    # Very new or random-looking domain (heuristic: lots of numbers in label)
    digit_ratio = sum(c.isdigit() for c in label) / max(len(label), 1)
    if digit_ratio > 0.4:
        issues.append(f"Domain label '{label}' has high digit ratio ({digit_ratio:.0%}) — likely auto-generated")

    if not issues:
        return CheckpointResult(checkpoint=name, status="SAFE",
                                details="Domain appears to have a legitimate structure and traceable ownership.")
    status = "FAIL" if fail else "WARNING"
    return CheckpointResult(checkpoint=name, status=status, details=" | ".join(issues))

def url_cp6_user_interaction_behavior(url: str, domain: str) -> CheckpointResult:
    """6. User Interaction Behavior"""
    name = "User Interaction Behaviour"
    url_lower = url.lower()
    issues = []
    fail = False

    # Suspicious query parameters (surveys, prizes, forced logins)
    found_params = [p for p in SUSPICIOUS_URL_PARAMS if p in url_lower]
    if found_params:
        critical = {"password", "login", "verify", "confirm"}
        if any(p in critical for p in found_params):
            fail = True
            issues.append(f"URL contains high-risk interaction parameters: {', '.join(found_params)} — forced login/credential harvest")
        else:
            issues.append(f"URL references suspicious user-interaction bait: {', '.join(found_params)} (surveys, prize, free offers)")

    # Currency / payment gateway hooks in URL
    payment_hooks = ["checkout", "pay", "billing", "paymentgateway", "carddetails", "cvv", "cardnum"]
    found_hooks = [h for h in payment_hooks if h in url_lower]
    if found_hooks:
        issues.append(f"URL references payment/checkout keywords in path: {', '.join(found_hooks[:3])} — verify legitimacy of payment flow")

    # URL shortener detection (links that hide the destination)
    shortener_domains = {"bit.ly", "tinyurl.com", "t.co", "ow.ly", "goo.gl", "rb.gy", "is.gd", "buff.ly", "short.io"}
    base = domain.split('/')[0].lower().replace('www.', '')
    if base in shortener_domains:
        issues.append(f"URL is a shortener ({base}) — true destination is hidden, which is high-risk in payment contexts")

    if not issues:
        return CheckpointResult(checkpoint=name, status="SAFE",
                                details="No suspicious interaction patterns, forced logins, or hidden payment gateways detected.")
    status = "FAIL" if fail else "WARNING"
    return CheckpointResult(checkpoint=name, status=status, details=" | ".join(issues))


# ─── DB Save Helper ───────────────────────────────────────────────────────────

def save_transaction(req: PaymentCheckRequest, verdict: str):
    risk_map = {"SAFE": 10, "SUSPICIOUS": 50, "FRAUDULENT": 90}
    risk_score = risk_map.get(verdict, 50)
    try:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        c.execute(
            "INSERT INTO transactions (date, amount, type, old_balance, new_balance, risk_score, is_high_risk) VALUES (?,?,?,?,?,?,?)",
            (datetime.now().isoformat(), req.amount, req.payment_method,
             req.old_balance or req.oldbalanceOrg,
             req.new_balance or req.newbalanceOrig,
             risk_score, 1 if verdict == "FRAUDULENT" else 0)
        )
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"DB Error: {e}")


# ─── Endpoints ────────────────────────────────────────────────────────────────

@app.get("/")
def serve_ui():
    frontend_path = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "frontend", "index.html")
    )
    if os.path.exists(frontend_path):
        return FileResponse(frontend_path, media_type="text/html")
    return {"message": "Fraud Detection API is Running. Frontend not found."}

@app.get("/api")
def home():
    return {"message": "Fraud Detection API is Running", "version": "2.0"}

# ─── Primary /check-payment endpoint ─────────────────────────────────────────
@app.post("/check-payment", response_model=PaymentCheckResponse)
def check_payment(req: PaymentCheckRequest):
    """Full 6-checkpoint payment fraud analysis."""
    # Normalise method
    method_alias = {
        "UPI": "UPI", "PAYMENT": "UPI",
        "CARD": "CARD", "CASH_OUT": "CARD",
        "DEBIT": "DEBIT",
        "NEFT": "NEFT", "TRANSFER": "NEFT",
        "RTGS": "RTGS", "IMPS": "IMPS",
    }
    req.payment_method = method_alias.get(req.payment_method.upper(), req.payment_method.upper())

    checkpoints = [
        cp1_transaction_data_consistency(req),
        cp2_account_receiver_validation(req),
        cp3_payment_method_verification(req),
        cp4_fraud_risk_checks(req),
        cp5_technical_security_validation(req),
        cp6_compliance_regulatory(req),
    ]

    verdict, verdict_reason = final_verdict(checkpoints)
    save_transaction(req, verdict)

    return PaymentCheckResponse(
        transaction_id=req.transaction_id or "AUTO",
        amount=req.amount,
        account_masked=mask_account(req.account_number),
        receiver_id=req.receiver_id or "N/A",
        payment_method=req.payment_method,
        date_initiated=req.date_initiated or datetime.now().strftime("%Y-%m-%d"),
        date_posted=req.date_posted or datetime.now().strftime("%Y-%m-%d"),
        checkpoints=checkpoints,
        verdict=verdict,
        verdict_reason=verdict_reason,
    )

# ─── Full URL scan endpoint ───────────────────────────────────────────────────
@app.post("/scan-url", response_model=UrlCheckResponse)
def scan_url(req: UrlCheckRequest):
    """Full 6-checkpoint URL / domain fraud analysis."""
    url = req.url.strip()
    if not url:
        raise HTTPException(status_code=400, detail="URL cannot be empty.")

    domain = extract_domain(url)

    checkpoints = [
        url_cp1_domain_url_verification(url, domain),
        url_cp2_reputation_blocklist(url, domain),
        url_cp3_content_design_analysis(url, domain),
        url_cp4_technical_security_scan(url, domain),
        url_cp5_transparency_legitimacy(url, domain),
        url_cp6_user_interaction_behavior(url, domain),
    ]

    verdict, verdict_reason = final_verdict(checkpoints)

    return UrlCheckResponse(
        url=url,
        checkpoints=checkpoints,
        verdict=verdict,
        verdict_reason=verdict_reason,
    )

# ─── Legacy /predict (kept for backward compat) ───────────────────────────────
@app.post("/predict", response_model=TransactionResponse)
def predict_fraud(tx: PaymentCheckRequest):
    """Legacy endpoint — wraps /check-payment."""
    result = check_payment(tx)
    risk_map = {"SAFE": 5.0, "SUSPICIOUS": 55.0, "FRAUDULENT": 95.0}
    risk_score = risk_map.get(result.verdict, 50.0)
    return {
        "risk_score": risk_score,
        "is_high_risk": result.verdict == "FRAUDULENT",
        "label": result.verdict,
        "risk_factors": [c.details for c in result.checkpoints if c.status != "SAFE"],
        "transaction_id": result.transaction_id,
        "account_number": result.account_masked,
        "date_initiated": result.date_initiated,
        "date_posted": result.date_posted,
        "receiver_id": result.receiver_id,
        "status": "Completed",
    }

# ─── History & Stats ──────────────────────────────────────────────────────────
@app.get("/history")
def get_history():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM transactions ORDER BY id DESC LIMIT 50")
    rows = c.fetchall()
    conn.close()
    return [dict(row) for row in rows]

@app.get("/stats")
def get_stats():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM transactions")
    total = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM transactions WHERE is_high_risk=1")
    high_risk = c.fetchone()[0]
    conn.close()
    return {"total": total, "fraud_cases": high_risk, "safe_cases": total - high_risk}
