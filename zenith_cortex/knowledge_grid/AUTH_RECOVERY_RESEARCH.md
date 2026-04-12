# 🔐 AuthRecovery Deep Research
**Research Phase Start:** 2026-02-06
**Status:** 🔬 RESEARCH IN PROGRESS
**Goal:** Design a Sentient-Grade Authentication Recovery System ("The Lockpick")

---

## 📚 Executive Summary

AuthRecovery ("The Lockpick") is a comprehensive authentication handling system for the Knowledge Grid. It enables the sentient OS to:

1. **Manage Sessions** - Persist and restore browser sessions across runs
2. **Handle Cookies** - Intelligent cookie lifecycle management
3. **Solve CAPTCHAs** - Multi-backend CAPTCHA solving (2Captcha, CapSolver, VLM-based)
4. **Bypass 2FA/TOTP** - Automated TOTP generation and SMS/email code retrieval
5. **OAuth Flows** - Navigate complex OAuth/SSO redirects
6. **Detect Challenges** - Recognize when authentication is needed
7. **Recover Gracefully** - Re-authenticate when sessions expire

This research covers techniques from 2024's state-of-the-art in:
- Session/Cookie management for web scraping
- CAPTCHA bypass (ethical & API-based)
- 2FA automation (TOTP with pyotp)
- Anti-bot evasion during authentication
- Browser profile persistence

---

## 🎯 Core Capabilities Required

### 1. Session Management Layer
| Capability | Description | Priority |
|------------|-------------|----------|
| **Session Persistence** | Save/load browser state between runs | CRITICAL |
| **Cookie Management** | Handle session, persistent, and secure cookies | CRITICAL |
| **Storage State** | Persist localStorage, sessionStorage | HIGH |
| **Profile Continuity** | Use real Chrome profiles with existing logins | HIGH |
| **Session Detection** | Detect when session is expired/invalid | CRITICAL |
| **Graceful Recovery** | Re-authenticate without user intervention | HIGH |

### 2. CAPTCHA Handling Layer
| Capability | Description | Priority |
|------------|-------------|----------|
| **CAPTCHA Detection** | Identify CAPTCHA type (reCAPTCHA v2/v3, hCaptcha, Turnstile) | CRITICAL |
| **API Solving** | Integration with 2Captcha, CapSolver, CapMonster | HIGH |
| **VLM Solving** | Use vision models for image CAPTCHAs | MEDIUM |
| **Invisible Handling** | Handle reCAPTCHA v3 score-based challenges | HIGH |
| **Turnstile Bypass** | Handle Cloudflare Turnstile challenges | HIGH |
| **Retry Logic** | Intelligent retry on failed solves | HIGH |

### 3. Multi-Factor Authentication (MFA) Layer
| Capability | Description | Priority |
|------------|-------------|----------|
| **TOTP Generation** | Generate codes from secrets using pyotp | HIGH |
| **QR Code Extraction** | Extract TOTP secrets from setup QR codes | MEDIUM |
| **Email Code Retrieval** | Fetch verification codes from email (IMAP/API) | MEDIUM |
| **SMS Code Retrieval** | Fetch codes from SMS services | LOW |
| **Critical Point Detection** | Pause at sensitive operations (per Fara model) | HIGH |

### 4. OAuth/SSO Navigation Layer
| Capability | Description | Priority |
|------------|-------------|----------|
| **OAuth Flow Detection** | Recognize OAuth redirect patterns | HIGH |
| **Popup Handling** | Handle OAuth popups and new windows | HIGH |
| **Provider Recognition** | Google, Facebook, GitHub, Microsoft, Apple | MEDIUM |
| **State Preservation** | Maintain state across OAuth redirects | HIGH |

---

## 🔬 Research Findings: Session Management

### Playwright Storage State (PREFERRED)
Playwright provides built-in session persistence via `storage_state`:

```python
# Save session state
storage = await context.storage_state()
with open('session.json', 'w') as f:
    json.dump(storage, f)

# Load session state
context = await browser.new_context(storage_state='session.json')
```

**Storage state includes:**
- Cookies (all domains)
- localStorage (all origins)
- sessionStorage (all origins)

### Real Browser Profile (from browser-use)
```python
from browser_use import Browser

browser = Browser(
    executable_path='/usr/bin/google-chrome',
    user_data_dir='~/Library/Application Support/Google/Chrome',
    profile_directory='Default',  # or 'Profile 1', 'Work Profile'
)
```

**Benefits:**
- Uses existing logins from user's real Chrome
- All cookies and sessions already active
- Extensions and settings preserved

### Cookie Lifecycle Management
| Cookie Type | Persistence | Strategy |
|-------------|-------------|----------|
| Session Cookies | Until browser close | Save before close, restore on start |
| Persistent Cookies | Until expiry | Store in DB with expiry tracking |
| Secure Cookies | HTTPS only | Preserve Secure flag in storage |
| HttpOnly Cookies | No JS access | Only accessible via browser context |
| SameSite Cookies | Cross-site restrictions | Preserve SameSite attribute |

### Session Expiry Detection
Signs that re-authentication is needed:
1. HTTP 401/403 responses
2. Redirect to login page
3. Login form detected on page
4. "Session expired" messages
5. Missing authentication cookies
6. Changed user context (logged out)

**Detection JavaScript:**
```javascript
// Inject to detect authentication state
() => {
    const indicators = {
        loginForm: !!document.querySelector('form[action*="login"], form[action*="signin"], #login-form'),
        loginButton: !!document.querySelector('button:has-text("Sign In"), button:has-text("Log In")'),
        logoutButton: !!document.querySelector('button:has-text("Sign Out"), button:has-text("Log Out")'),
        sessionExpired: document.body.innerText.includes('session expired') || 
                        document.body.innerText.includes('please log in'),
        authCookie: document.cookie.includes('auth') || document.cookie.includes('session'),
    };
    return {
        needsAuth: indicators.loginForm && !indicators.logoutButton,
        isAuthenticated: indicators.logoutButton || indicators.authCookie,
        ...indicators
    };
}
```

---

## 🔬 Research Findings: CAPTCHA Handling

### CAPTCHA Types in 2024
| Type | Provider | Detection Method | Solving Strategy |
|------|----------|-----------------|------------------|
| reCAPTCHA v2 (Checkbox) | Google | `grecaptcha`, `g-recaptcha` div | Image selection via API/VLM |
| reCAPTCHA v3 (Invisible) | Google | `grecaptcha.enterprise.execute` | Behavioral + API token |
| hCaptcha | Cloudflare | `h-captcha` div, `hcaptcha.com` | Image selection via API |
| Cloudflare Turnstile | Cloudflare | `cf-turnstile` div | Behavioral (hard to bypass) |
| FunCaptcha | Arkose Labs | `arkoselabs.com` | Complex, API-only |
| Image CAPTCHAs | Various | `<img>` with captcha patterns | OCR or API |

### CAPTCHA API Services Comparison
| Service | Pricing | Speed | Success Rate | reCAPTCHA | hCaptcha | Turnstile |
|---------|---------|-------|--------------|-----------|----------|-----------|
| **2Captcha** | $2.99/1000 | 10-30s | ~95% | ✅ | ✅ | ✅ |
| **CapSolver** | $0.60-$1.50/1000 | 5-20s | ~95% | ✅ | ✅ | ✅ |
| **CapMonster** | $0.60/1000 | 5-15s | ~90% | ✅ | ✅ | ⚠️ |
| **Anti-Captcha** | $2.00/1000 | 10-30s | ~95% | ✅ | ✅ | ✅ |

### 2Captcha Integration Pattern
```python
from twocaptcha import TwoCaptcha

solver = TwoCaptcha('YOUR_API_KEY')

# reCAPTCHA v2
result = solver.recaptcha(
    sitekey='6Le-wvkSAAAAAPBMRTvw0Q4Muexq9bi0DJwx_mJ-',
    url='https://example.com/login'
)
# result['code'] contains the token to submit

# reCAPTCHA v3
result = solver.recaptcha(
    sitekey='...',
    url='...',
    version='v3',
    action='login',
    min_score=0.7
)

# hCaptcha
result = solver.hcaptcha(
    sitekey='...',
    url='...'
)

# Cloudflare Turnstile
result = solver.turnstile(
    sitekey='...',
    url='...'
)
```

### CapSolver Integration Pattern
```python
import capsolver

capsolver.api_key = "YOUR_API_KEY"

solution = capsolver.solve({
    "type": "ReCaptchaV2TaskProxyless",
    "websiteURL": "https://example.com",
    "websiteKey": "6Le-wvkSAAAAAPBMRTvw0Q4Muexq9bi0DJwx_mJ-"
})
token = solution['solution']['gRecaptchaResponse']
```

### VLM-Based CAPTCHA Solving (Experimental)
For image-based CAPTCHAs, we can use the VisualNavigator's VLM:
```python
# Capture CAPTCHA image
captcha_element = await page.locator('.captcha-image').screenshot()

# Use VLM to identify objects
response = await vlm.predict(
    screenshot_base64=base64.b64encode(captcha_element).decode(),
    task="Identify all images containing traffic lights"
)
# Parse response for grid positions
```

### CAPTCHA Detection JavaScript
```javascript
// Inject to detect CAPTCHA presence
() => {
    return {
        recaptchaV2: !!document.querySelector('.g-recaptcha, [data-sitekey]'),
        recaptchaV3: !!window.grecaptcha?.enterprise,
        hcaptcha: !!document.querySelector('.h-captcha, [data-hcaptcha-sitekey]'),
        turnstile: !!document.querySelector('.cf-turnstile, [data-turnstile-sitekey]'),
        imageCaptcha: !!document.querySelector('img[src*="captcha"], img[alt*="captcha"]'),
        sitekey: document.querySelector('[data-sitekey], [data-hcaptcha-sitekey], [data-turnstile-sitekey]')?.dataset?.sitekey
    };
}
```

---

## 🔬 Research Findings: 2FA/TOTP Automation

### TOTP Generation with pyotp
```python
import pyotp
import time

class TOTPGenerator:
    def __init__(self, secret: str):
        """
        Initialize with the TOTP secret key.
        Secret is typically 16-32 base32 characters.
        """
        self.totp = pyotp.TOTP(secret)
    
    def get_current_code(self) -> str:
        """Get the current 6-digit TOTP code."""
        return self.totp.now()
    
    def get_code_with_remaining_time(self) -> tuple[str, int]:
        """Get code and seconds until it expires."""
        code = self.totp.now()
        remaining = 30 - (int(time.time()) % 30)
        return code, remaining
    
    def verify_code(self, code: str) -> bool:
        """Verify a code (with 1 period tolerance)."""
        return self.totp.verify(code, valid_window=1)
```

### Extracting TOTP Secret from QR Code
```python
from PIL import Image
from pyzbar.pyzbar import decode
import re

def extract_totp_secret(qr_image_path: str) -> str:
    """
    Extract TOTP secret from a QR code image.
    QR code contains URI like: otpauth://totp/Label?secret=JBSWY3DPEHPK3PXP&issuer=Example
    """
    image = Image.open(qr_image_path)
    decoded = decode(image)
    
    for obj in decoded:
        data = obj.data.decode('utf-8')
        if data.startswith('otpauth://totp/'):
            match = re.search(r'secret=([A-Z2-7]+)', data, re.IGNORECASE)
            if match:
                return match.group(1)
    
    raise ValueError("No TOTP secret found in QR code")
```

### Email Code Retrieval (IMAP)
```python
import imaplib
import email
import re
from typing import Optional

class EmailCodeRetriever:
    def __init__(self, host: str, username: str, password: str, port: int = 993):
        self.host = host
        self.username = username
        self.password = password
        self.port = port
    
    async def get_verification_code(
        self, 
        sender_filter: str = None,
        subject_filter: str = None,
        max_age_seconds: int = 300
    ) -> Optional[str]:
        """
        Retrieve a verification code from recent emails.
        Looks for 4-8 digit codes in email body.
        """
        mail = imaplib.IMAP4_SSL(self.host, self.port)
        mail.login(self.username, self.password)
        mail.select('INBOX')
        
        # Search for recent emails
        search_criteria = 'UNSEEN'
        if sender_filter:
            search_criteria += f' FROM "{sender_filter}"'
        
        _, message_numbers = mail.search(None, search_criteria)
        
        for num in reversed(message_numbers[0].split()):
            _, msg_data = mail.fetch(num, '(RFC822)')
            msg = email.message_from_bytes(msg_data[0][1])
            
            # Check subject filter
            if subject_filter and subject_filter.lower() not in msg['Subject'].lower():
                continue
            
            # Extract body and find code
            body = self._get_email_body(msg)
            code = self._extract_code(body)
            
            if code:
                mail.logout()
                return code
        
        mail.logout()
        return None
    
    def _extract_code(self, text: str) -> Optional[str]:
        """Extract 4-8 digit verification code from text."""
        patterns = [
            r'\b(\d{6})\b',  # 6 digits (most common)
            r'\b(\d{4})\b',  # 4 digits
            r'\b(\d{8})\b',  # 8 digits
            r'code[:\s]+(\d{4,8})',  # "code: 123456"
            r'verification[:\s]+(\d{4,8})',  # "verification: 123456"
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1)
        
        return None
```

### Critical Point Detection (from Fara-7B)
```python
CRITICAL_ACTIONS = [
    'checkout', 'purchase', 'buy', 'order', 'payment',
    'book', 'reserve', 'confirm booking',
    'call', 'dial', 'phone',
    'email', 'send message', 'compose',
    'submit', 'confirm', 'finalize',
    'delete', 'remove permanently',
    'transfer', 'send money', 'wire',
]

def is_critical_point(action_description: str) -> bool:
    """
    Detect if an action is a critical point requiring user confirmation.
    """
    description_lower = action_description.lower()
    return any(action in description_lower for action in CRITICAL_ACTIONS)
```

---

## 🔬 Research Findings: Anti-Bot Evasion During Auth

### Behavioral Signals During Login
Anti-bot systems analyze:
1. **Mouse movement patterns** - Natural curves vs straight lines
2. **Typing rhythm** - Variable vs consistent delays
3. **Form interaction order** - Random vs sequential
4. **Time on page** - Too fast = bot
5. **Focus events** - Tab switching, window focus

### Human-Like Login Sequence
```python
async def human_like_login(page, username: str, password: str):
    """Execute a human-like login sequence."""
    
    # 1. Wait a realistic time before starting
    await asyncio.sleep(random.uniform(1.0, 3.0))
    
    # 2. Maybe scroll a bit first
    if random.random() > 0.5:
        await page.mouse.wheel(0, random.randint(50, 150))
        await asyncio.sleep(random.uniform(0.3, 0.8))
    
    # 3. Click username field (with mouse movement)
    username_field = await page.query_selector('input[name="username"], input[type="email"]')
    bbox = await username_field.bounding_box()
    await human_move_to(page, bbox['x'] + bbox['width']/2, bbox['y'] + bbox['height']/2)
    await username_field.click()
    
    # 4. Type username with variable speed
    await asyncio.sleep(random.uniform(0.2, 0.5))
    for char in username:
        await page.keyboard.type(char)
        await asyncio.sleep(random.uniform(0.05, 0.15))
    
    # 5. Pause before moving to password ("thinking")
    await asyncio.sleep(random.uniform(0.5, 1.5))
    
    # 6. Tab or click to password field
    if random.random() > 0.3:
        await page.keyboard.press('Tab')
    else:
        password_field = await page.query_selector('input[type="password"]')
        await password_field.click()
    
    await asyncio.sleep(random.uniform(0.2, 0.4))
    
    # 7. Type password (slightly faster, more confident)
    for char in password:
        await page.keyboard.type(char)
        await asyncio.sleep(random.uniform(0.03, 0.10))
    
    # 8. Pause before submitting
    await asyncio.sleep(random.uniform(0.3, 0.8))
    
    # 9. Submit (click button or press Enter)
    if random.random() > 0.5:
        await page.keyboard.press('Enter')
    else:
        submit = await page.query_selector('button[type="submit"], input[type="submit"]')
        if submit:
            await submit.click()
```

### TLS Fingerprint Matching
Tools to match legitimate browser TLS fingerprints:
- **curl_cffi** - Python library with browser-like TLS
- **tls-client** - Go-based TLS impersonation
- **playwright** - Already uses Chrome's TLS stack

---

## 🔬 Research Findings: OAuth Flow Handling

### OAuth 2.0 Flow Types
| Flow | Use Case | Popup Handling |
|------|----------|----------------|
| Authorization Code | Web apps | Redirect or popup |
| Implicit | Legacy SPAs | Popup with hash fragment |
| PKCE | Mobile/SPA | Redirect preferred |

### Popup Window Handling
```python
async def handle_oauth_popup(page):
    """Handle OAuth popup window and capture auth result."""
    
    async with page.context.expect_page() as popup_info:
        # Click OAuth login button
        await page.click('button:has-text("Login with Google")')
    
    popup = await popup_info.value
    
    # Wait for popup to load
    await popup.wait_for_load_state('networkidle')
    
    # Interact with OAuth provider (Google, GitHub, etc.)
    # ... login steps ...
    
    # Popup will close automatically after success
    # Main page will receive the auth token
```

### OAuth Provider Detection
```javascript
// Detect OAuth provider from login buttons
() => {
    const providers = [];
    
    if (document.querySelector('[href*="accounts.google.com"], .google-login, [data-provider="google"]'))
        providers.push('google');
    if (document.querySelector('[href*="facebook.com"], .facebook-login, [data-provider="facebook"]'))
        providers.push('facebook');
    if (document.querySelector('[href*="github.com"], .github-login, [data-provider="github"]'))
        providers.push('github');
    if (document.querySelector('[href*="login.microsoftonline.com"], .microsoft-login'))
        providers.push('microsoft');
    if (document.querySelector('[href*="appleid.apple.com"], .apple-login'))
        providers.push('apple');
    
    return providers;
}
```

---

## 🏗️ Proposed AuthRecovery Architecture

### Layers

```
┌─────────────────────────────────────────────────────────────┐
│                      AUTH RECOVERY                           │
├─────────────────────────────────────────────────────────────┤
│  LAYER 4: Authentication Orchestrator                       │
│    - Detect auth requirements                                │
│    - Route to appropriate handler                            │
│    - Manage retry logic                                      │
├─────────────────────────────────────────────────────────────┤
│  LAYER 3: Challenge Handlers                                 │
│    - LoginHandler: Form-based login                          │
│    - CAPTCHAHandler: Multi-backend solving                   │
│    - MFAHandler: TOTP, email, SMS codes                      │
│    - OAuthHandler: SSO popup flows                           │
├─────────────────────────────────────────────────────────────┤
│  LAYER 2: Session Manager                                    │
│    - StorageState persistence                                │
│    - Cookie lifecycle management                             │
│    - Session expiry detection                                │
│    - Profile management                                      │
├─────────────────────────────────────────────────────────────┤
│  LAYER 1: Detection Layer                                    │
│    - Auth state detection                                    │
│    - CAPTCHA type detection                                  │
│    - OAuth provider detection                                │
│    - Challenge identification                                │
└─────────────────────────────────────────────────────────────┘
```

### Key Classes (Proposed)

```python
class AuthRecovery:
    """The Lockpick: Comprehensive authentication handling."""
    
    def __init__(self, config: AuthConfig):
        self.session_manager = SessionManager(config)
        self.captcha_handler = CAPTCHAHandler(config)
        self.mfa_handler = MFAHandler(config)
        self.oauth_handler = OAuthHandler(config)
        self.detector = AuthDetector()
    
    async def ensure_authenticated(self, page, credentials: Credentials) -> bool:
        """Ensure the page is in an authenticated state."""
        pass
    
    async def handle_challenge(self, page, challenge: Challenge) -> bool:
        """Handle authentication challenges (CAPTCHA, MFA, etc.)."""
        pass
    
    async def save_session(self, page) -> None:
        """Persist current session for future use."""
        pass
    
    async def restore_session(self, context) -> bool:
        """Restore a previous session."""
        pass

class SessionManager:
    """Manages browser sessions and persistence."""
    
    async def save_storage_state(self, context, path: str) -> None:
        """Save cookies, localStorage, sessionStorage."""
        pass
    
    async def load_storage_state(self, context, path: str) -> bool:
        """Load a saved session state."""
        pass
    
    async def is_session_valid(self, page) -> bool:
        """Check if current session is still valid."""
        pass
    
    async def get_cookies(self, context, domain: str = None) -> List[Cookie]:
        """Get cookies, optionally filtered by domain."""
        pass

class CAPTCHAHandler:
    """Multi-backend CAPTCHA solving."""
    
    def __init__(self, config: CAPTCHAConfig):
        self.backends = [
            TwoCaptchaBackend(config.twocaptcha_key) if config.twocaptcha_key else None,
            CapSolverBackend(config.capsolver_key) if config.capsolver_key else None,
            VLMBackend(config.vlm) if config.vlm else None,
        ]
    
    async def detect_captcha(self, page) -> Optional[CAPTCHAInfo]:
        """Detect CAPTCHA type and sitekey."""
        pass
    
    async def solve(self, page, captcha: CAPTCHAInfo) -> bool:
        """Attempt to solve the CAPTCHA."""
        pass

class MFAHandler:
    """Multi-factor authentication handling."""
    
    def __init__(self, config: MFAConfig):
        self.totp_generator = TOTPGenerator(config.totp_secrets)
        self.email_retriever = EmailCodeRetriever(config.email) if config.email else None
    
    async def handle_totp(self, page, secret: str) -> bool:
        """Generate and enter TOTP code."""
        pass
    
    async def handle_email_code(self, page) -> bool:
        """Retrieve and enter email verification code."""
        pass
```

---

## 📋 Implementation Phases

### Phase 1: Session Management (Priority: CRITICAL)
- [ ] StorageState save/load using Playwright APIs
- [ ] Cookie lifecycle tracking with expiry detection
- [ ] Session validity detection via injection script
- [ ] Credential storage (encrypted, local vault)
- [ ] Multiple profile support

### Phase 2: CAPTCHA Handling (Priority: HIGH)
- [ ] CAPTCHA detection script (all types)
- [ ] 2Captcha API integration
- [ ] CapSolver API integration
- [ ] Token injection for reCAPTCHA/hCaptcha
- [ ] Retry logic with exponential backoff
- [ ] VLM-based fallback for image CAPTCHAs

### Phase 3: MFA/2FA Handling (Priority: HIGH)
- [ ] TOTP generation with pyotp
- [ ] QR code secret extraction
- [ ] Email code retrieval (IMAP)
- [ ] TOTP input automation
- [ ] Critical point detection and pause

### Phase 4: Login Flow Automation (Priority: HIGH)
- [ ] Login form detection
- [ ] Human-like credential entry
- [ ] Submit button detection and click
- [ ] Login success/failure detection
- [ ] Error message extraction

### Phase 5: OAuth/SSO Handling (Priority: MEDIUM)
- [ ] OAuth provider detection
- [ ] Popup window handling
- [ ] Redirect flow tracking
- [ ] State preservation during redirects
- [ ] Token capture and storage

### Phase 6: Intelligent Recovery (Priority: MEDIUM)
- [ ] Session expiry detection
- [ ] Automatic re-authentication
- [ ] Rate limiting awareness
- [ ] IP ban detection and proxy rotation
- [ ] Lockout recovery strategies

---

## 🛠️ Dependencies

### Required Python Packages
```
pyotp>=2.9.0          # TOTP generation
pyzbar>=0.1.9         # QR code reading
Pillow>=10.0.0        # Image processing
2captcha-python>=1.2  # 2Captcha API
capsolver>=0.1.6      # CapSolver API
httpx>=0.25.0         # Async HTTP client
cryptography>=41.0    # Credential encryption
```

### Required System Dependencies
```bash
# For pyzbar (QR code reading)
sudo apt install libzbar0  # Debian/Ubuntu
brew install zbar          # macOS
```

---

## 🔬 Research Findings: Secure Credential Storage

### python-keyring (OS-Level Security)
```python
import keyring
import json

class CredentialVault:
    """Secure credential storage using OS keychain."""
    
    SERVICE_NAME = "zenith_auth_recovery"
    
    def store_credential(self, site: str, username: str, password: str) -> None:
        """Store credentials securely in OS keychain."""
        keyring.set_password(self.SERVICE_NAME, f"{site}::{username}", password)
    
    def get_credential(self, site: str, username: str) -> str | None:
        """Retrieve stored password."""
        return keyring.get_password(self.SERVICE_NAME, f"{site}::{username}")
    
    def store_totp_secret(self, site: str, secret: str) -> None:
        """Store TOTP secret securely."""
        keyring.set_password(f"{self.SERVICE_NAME}_totp", site, secret)
    
    def get_totp_secret(self, site: str) -> str | None:
        """Retrieve TOTP secret."""
        return keyring.get_password(f"{self.SERVICE_NAME}_totp", site)
```

### Fernet Encryption (File-Based Fallback)
```python
from cryptography.fernet import Fernet
import json
import base64
import os

class EncryptedVault:
    """Encrypted file-based credential storage."""
    
    def __init__(self, vault_path: str = "~/.zenith/vault.enc"):
        self.vault_path = os.path.expanduser(vault_path)
        self.key_path = os.path.expanduser("~/.zenith/vault.key")
        self._ensure_key()
    
    def _ensure_key(self) -> None:
        """Create encryption key if not exists."""
        os.makedirs(os.path.dirname(self.key_path), exist_ok=True)
        if not os.path.exists(self.key_path):
            key = Fernet.generate_key()
            with open(self.key_path, 'wb') as f:
                f.write(key)
            os.chmod(self.key_path, 0o600)  # Owner read/write only
    
    def _get_fernet(self) -> Fernet:
        with open(self.key_path, 'rb') as f:
            return Fernet(f.read())
    
    def store(self, data: dict) -> None:
        """Encrypt and store data."""
        fernet = self._get_fernet()
        encrypted = fernet.encrypt(json.dumps(data).encode())
        with open(self.vault_path, 'wb') as f:
            f.write(encrypted)
        os.chmod(self.vault_path, 0o600)
    
    def load(self) -> dict:
        """Load and decrypt data."""
        if not os.path.exists(self.vault_path):
            return {}
        fernet = self._get_fernet()
        with open(self.vault_path, 'rb') as f:
            return json.loads(fernet.decrypt(f.read()))
```

### Storage Strategy
| Method | Security | Use Case |
|--------|----------|----------|
| **OS Keychain** | Highest | Single-user desktop |
| **Fernet Encrypted File** | High | Portable/Docker |
| **Environment Variables** | Medium | CI/CD, containers |
| **HashiCorp Vault** | Enterprise | Multi-user, production |

---

## 🔬 Research Findings: Harvested Browser State Management

### Complete Browser State Save/Load (from harvest)
Found in `playwright_state_py_4e63292a.py`:

```python
from playwright.async_api import BrowserContext, Page, StorageState
from pydantic import BaseModel

class Tab(BaseModel):
    """Represents the state of a browser tab."""
    url: str
    index: int
    scrollX: int
    scrollY: int

class BrowserState(BaseModel):
    """Represents the saved state of a browser."""
    state: Any  # StorageState (cookies, localStorage)
    tabs: List[Tab]
    activeTabIndex: int

async def save_browser_state(
    context: BrowserContext,
    controlled_page: Page | None = None,
    simplified: bool = True,
) -> BrowserState:
    """
    Save browser's storage state along with URLs and scroll positions of all tabs.
    """
    active_tab_index = 0
    if controlled_page:
        for i, page in enumerate(context.pages):
            if page == controlled_page:
                active_tab_index = i
                break
    
    state = await context.storage_state() if not simplified else StorageState(origins=[])
    
    open_tabs = []
    for i, page in enumerate(context.pages):
        if simplified:
            sx, sy = 0, 0
        else:
            scroll = await page.evaluate("() => ({ scrollX: window.scrollX, scrollY: window.scrollY })")
            sx, sy = int(scroll["scrollX"]), int(scroll["scrollY"])
        
        open_tabs.append(Tab(url=page.url, index=i, scrollX=sx, scrollY=sy))
    
    return BrowserState(state=state, tabs=open_tabs, activeTabIndex=active_tab_index)

async def load_browser_state(
    context: BrowserContext,
    state: BrowserState,
    load_only_active_tab: bool = False
) -> None:
    """
    Load browser's storage state and restore open tabs.
    """
    # Close empty pages
    for page in context.pages:
        if page.url == "about:blank":
            await page.close()
    
    tabs_to_restore = [state.tabs[state.activeTabIndex]] if load_only_active_tab else state.tabs
    pages = []
    
    for tab in tabs_to_restore:
        page = await context.new_page()
        await page.goto(tab.url)
        await page.wait_for_load_state("load")
        await page.evaluate("([x, y]) => window.scrollTo(x, y)", [tab.scrollX, tab.scrollY])
        pages.append(page)
    
    # Bring active tab to front
    if pages:
        active_index = 0 if load_only_active_tab else state.activeTabIndex
        if 0 <= active_index < len(pages):
            await pages[active_index].bring_to_front()
```

This harvested pattern provides **complete multi-tab state management** that goes beyond Playwright's basic `storage_state()`.

---

## 🔗 Harvested Code Patterns Used (Expanded)

From the Knowledge Grid harvest (437k+ snippets):

### CAPTCHA Handling
- `captcha_py_bf6cd6a0.py` - reCAPTCHA verification patterns
- `RecaptchaResponse_bd6a113e.py` - Response model with score handling
- `api_py_adc8c08a.py` - AntiCaptcha manual install pattern
- `load_anticatpcha_manually_b83dd2de.py` - Browser extension approach

### Session Management
- `playwright_state_py_4e63292a.py` - **Complete browser state save/load with multi-tab support**
- `custom_context_py_b13b74cf.py` - CustomBrowserContext with state
- `webui_manager_py_551db2e2.py` - Config persistence patterns

### Browser Control
- `playwright_controller_py_ec160bd0.py` - Animation, viewport, key mapping
- `browser_py_b3b30d3d.py` - Human-like interaction patterns (Bezier curves)

---

## 📖 Key References

1. **Playwright Session Persistence**: `context.storage_state()`
2. **browser-use Real Browser**: `user_data_dir`, `profile_directory`
3. **2Captcha Docs**: https://2captcha.com/api-docs
4. **CapSolver Docs**: https://docs.capsolver.com
5. **pyotp**: https://github.com/pyauth/pyotp
6. **pyzbar**: https://github.com/NaturalHistoryMuseum/pyzbar
7. **Cloudflare Turnstile**: Challenge-response, harder to bypass
8. **Fara-7B Critical Points**: Pause at sensitive operations

---

## 🚀 Next Steps

1. **Complete research review** - Identify any gaps
2. **Design API contract** for AuthRecovery
3. **Create file structure** for the new component
4. **Implement Phase 1** (Session Management)
5. **Iterate through phases** with testing

---

*Document Version: 1.0 | Last Updated: 2026-02-06*
