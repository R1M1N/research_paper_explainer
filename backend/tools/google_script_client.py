"""
Zenith Google Apps Script Client (Free Email/Notification)

Demonstrates how to use Google Apps Script (GAS) as a free backend for:
1. Sending Emails (Gmail API via GAS)
2. Logging Data (Sheets API via GAS)
3. Calendar Events

This client wraps the execution URL provided by the user.
"""

import requests
import logging
import json
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

class GoogleScriptClient:
    def __init__(self, script_url: str = None):
        if not script_url:
            # Fallback to config if not provided
            from zenith_browser.config import get_default_config
            config = get_default_config()
            script_url = config.api.google_script_url
            
        self.script_url = script_url

    def send_email(self, recipient: str, subject: str, body: str) -> bool:
        """
        Sends an email via the deployed Google Script (doPost).
        """
        if not self.script_url:
            logger.warning("No Google Apps Script URL configured.")
            return False
            
        payload = {
            "type": "email",
            "recipient": recipient,
            "subject": subject,
            "body": body
        }
        
        return self._post(payload)

    def log_to_sheet(self, sheet_name: str, row_data: list) -> bool:
        """
        Logs a row of data to a Google Sheet via GAS.
        """
        if not self.script_url:
            return False
            
        payload = {
            "type": "sheet_append",
            "sheet_name": sheet_name,
            "data": row_data
        }
        
        return self._post(payload)

    def _post(self, payload: Dict[str, Any]) -> bool:
        try:
            # Google Apps Script Web Apps require following redirects (Lax)
            response = requests.post(
                self.script_url, 
                json=payload,
                timeout=10,
                allow_redirects=True
            )
            
            if response.status_code == 200:
                logger.info("Google Script executed successfully.")
                return True
            else:
                logger.error(f"Google Script failed: {response.status_code} - {response.text}")
                return False
        except Exception as e:
            logger.error(f"Google Script connection failed: {e}")
            return False
