"""
shipstation_client.py - Centralized HTTP client for ShipStation V1 (Legacy) API.
Handles authentication, request execution, timeouts, rate-limiting, and error formatting.
"""

import time
import json
import shlex
import urllib.parse
from typing import Dict, Any, Optional, Tuple, Union
import requests
from requests.auth import HTTPBasicAuth


class ShipStationClient:
    """
    HTTP client for the ShipStation V1 API using HTTP Basic Authentication.
    """

    DEFAULT_BASE_URL = "https://ssapi.shipstation.com"
    DEFAULT_TIMEOUT = 30  # seconds

    def __init__(self, api_key: str, api_secret: str, base_url: Optional[str] = None):
        self.api_key = (api_key or "").strip()
        self.api_secret = (api_secret or "").strip()
        
        # Clean up base URL (strip trailing slash)
        raw_url = (base_url or self.DEFAULT_BASE_URL).strip()
        if not raw_url.startswith("http://") and not raw_url.startswith("https://"):
            raw_url = f"https://{raw_url}"
        self.base_url = raw_url.rstrip("/")

        self.session = requests.Session()
        self.session.auth = HTTPBasicAuth(self.api_key, self.api_secret)
        self.session.headers.update({
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": "ShipStation-V1-UI-Client/1.0"
        })

    @property
    def masked_key(self) -> str:
        """Return masked API key for safe UI display (e.g. '8a9f...3b1c')."""
        if not self.api_key:
            return "Not Connected"
        if len(self.api_key) <= 8:
            return f"{self.api_key[:2]}••••{self.api_key[-2:]}"
        return f"{self.api_key[:4]}••••{self.api_key[-4:]}"

    def verify_credentials(self) -> Tuple[bool, str, Optional[Any]]:
        """
        Perform a lightweight read call to verify API credentials.
        Uses GET /accounts/listtags (fastest, zero-parameter read endpoint).
        
        Returns:
            (success: bool, message: str, sample_data: Optional[Any])
        """
        url = f"{self.base_url}/accounts/listtags"
        try:
            resp = self.session.get(url, timeout=12)
            if resp.status_code == 200:
                try:
                    data = resp.json()
                except Exception:
                    data = None
                return True, "Credentials verified successfully! Connected to ShipStation.", data
            
            if resp.status_code == 401:
                return False, "Authentication failed (401 Unauthorized). Please check your API Key and Secret.", None
            elif resp.status_code == 403:
                return False, "Access forbidden (403). Your account may lack API permissions or is restricted.", None
            elif resp.status_code == 404:
                return False, f"Endpoint not found (404). Please verify that the Base URL '{self.base_url}' is correct.", None
            elif resp.status_code == 429:
                reset_sec = resp.headers.get("X-Rate-Limit-Reset", "a few")
                return False, f"Rate limit exceeded (429). Please wait {reset_sec} seconds before trying again.", None
            else:
                msg = self._extract_error_message(resp)
                return False, f"Verification failed with status {resp.status_code}: {msg}", None

        except requests.exceptions.SSLError as e:
            return False, f"SSL Certificate error: {str(e)}", None
        except requests.exceptions.ConnectionError:
            return False, f"Could not connect to {self.base_url}. Please check the URL and your network.", None
        except requests.exceptions.Timeout:
            return False, "Connection timed out while verifying credentials.", None
        except Exception as e:
            return False, f"An unexpected error occurred during verification: {str(e)}", None

    def execute_request(
        self,
        method: str,
        path: str,
        path_params: Optional[Dict[str, Any]] = None,
        query_params: Optional[Dict[str, Any]] = None,
        json_body: Optional[Union[Dict[str, Any], list, str]] = None,
    ) -> Dict[str, Any]:
        """
        Execute an HTTP request against the ShipStation V1 API and return
        comprehensive execution metadata and parsed results.
        """
        # Resolve path parameters
        clean_path = path
        if path_params:
            for k, v in path_params.items():
                if v is not None and str(v).strip():
                    encoded_val = urllib.parse.quote(str(v).strip(), safe="")
                    clean_path = clean_path.replace(f"{{{k}}}", encoded_val)

        full_url = f"{self.base_url}{clean_path}"

        # Clean query parameters: omit empty values
        clean_query: Dict[str, Any] = {}
        if query_params:
            for k, v in query_params.items():
                if v is not None and str(v).strip() != "":
                    clean_query[k] = str(v).strip()

        # Parse JSON body if passed as string
        payload = None
        if json_body is not None:
            if isinstance(json_body, (dict, list)):
                payload = json_body
            elif isinstance(json_body, str):
                body_str = json_body.strip()
                if body_str:
                    try:
                        payload = json.loads(body_str)
                    except json.JSONDecodeError as err:
                        return {
                            "success": False,
                            "status_code": 400,
                            "elapsed_ms": 0,
                            "url": full_url,
                            "method": method.upper(),
                            "headers": {},
                            "rate_limit": {},
                            "is_rate_limited": False,
                            "data": None,
                            "raw_text": body_str,
                            "error": f"Invalid JSON Body: {str(err)}",
                        }

        # Measure timing and execute
        start_time = time.perf_counter()
        try:
            resp = self.session.request(
                method=method.upper(),
                url=full_url,
                params=clean_query if clean_query else None,
                json=payload if payload is not None else None,
                timeout=self.DEFAULT_TIMEOUT,
            )
            elapsed_ms = round((time.perf_counter() - start_time) * 1000, 1)

            # Parse headers and rate limit info
            resp_headers = dict(resp.headers)
            rate_limit = {
                "limit": resp_headers.get("X-Rate-Limit-Limit") or resp_headers.get("x-rate-limit-limit"),
                "remaining": resp_headers.get("X-Rate-Limit-Remaining") or resp_headers.get("x-rate-limit-remaining"),
                "reset": resp_headers.get("X-Rate-Limit-Reset") or resp_headers.get("x-rate-limit-reset"),
                "retry_after": resp_headers.get("Retry-After") or resp_headers.get("retry-after"),
            }

            is_rate_limited = resp.status_code == 429
            success = 200 <= resp.status_code < 300

            # Try parsing JSON response
            data = None
            is_json = False
            raw_text = resp.text
            if raw_text:
                try:
                    data = resp.json()
                    is_json = True
                except Exception:
                    data = None

            error_msg = None
            if not success:
                error_msg = self._extract_error_message(resp, data)
                if is_rate_limited:
                    wait_time = rate_limit.get("reset") or rate_limit.get("retry_after") or "a few"
                    error_msg = f"Rate limit reached! Wait {wait_time} seconds before making another call."

            return {
                "success": success,
                "status_code": resp.status_code,
                "elapsed_ms": elapsed_ms,
                "url": resp.url,
                "method": method.upper(),
                "headers": resp_headers,
                "rate_limit": rate_limit,
                "is_rate_limited": is_rate_limited,
                "is_json": is_json,
                "data": data,
                "raw_text": raw_text,
                "error": error_msg,
            }

        except requests.exceptions.Timeout:
            elapsed_ms = round((time.perf_counter() - start_time) * 1000, 1)
            return {
                "success": False,
                "status_code": 408,
                "elapsed_ms": elapsed_ms,
                "url": full_url,
                "method": method.upper(),
                "headers": {},
                "rate_limit": {},
                "is_rate_limited": False,
                "data": None,
                "raw_text": "",
                "error": f"Request timed out after {self.DEFAULT_TIMEOUT} seconds.",
            }
        except requests.exceptions.ConnectionError as ce:
            elapsed_ms = round((time.perf_counter() - start_time) * 1000, 1)
            return {
                "success": False,
                "status_code": 503,
                "elapsed_ms": elapsed_ms,
                "url": full_url,
                "method": method.upper(),
                "headers": {},
                "rate_limit": {},
                "is_rate_limited": False,
                "data": None,
                "raw_text": "",
                "error": f"Failed to connect to {self.base_url}: {str(ce)}",
            }
        except Exception as e:
            elapsed_ms = round((time.perf_counter() - start_time) * 1000, 1)
            return {
                "success": False,
                "status_code": 500,
                "elapsed_ms": elapsed_ms,
                "url": full_url,
                "method": method.upper(),
                "headers": {},
                "rate_limit": {},
                "is_rate_limited": False,
                "data": None,
                "raw_text": "",
                "error": f"Unexpected error: {str(e)}",
            }

    def generate_curl_command(
        self,
        method: str,
        path: str,
        path_params: Optional[Dict[str, Any]] = None,
        query_params: Optional[Dict[str, Any]] = None,
        json_body: Optional[Union[Dict[str, Any], list, str]] = None,
        mask_secret: bool = True,
    ) -> str:
        """
        Generate a ready-to-run cURL command for the given request parameters.
        By default, masks the API secret for safe copying and sharing.
        """
        # Resolve path parameters
        clean_path = path
        if path_params:
            for k, v in path_params.items():
                if v is not None and str(v).strip():
                    encoded_val = urllib.parse.quote(str(v).strip(), safe="")
                    clean_path = clean_path.replace(f"{{{k}}}", encoded_val)

        # Build full URL with query parameters
        clean_query: Dict[str, Any] = {}
        if query_params:
            for k, v in query_params.items():
                if v is not None and str(v).strip() != "":
                    clean_query[k] = str(v).strip()

        qs = urllib.parse.urlencode(clean_query)
        target_url = f"{self.base_url}{clean_path}"
        if qs:
            target_url = f"{target_url}?{qs}"

        secret_val = "••••••••" if mask_secret else self.api_secret
        auth_str = f"{self.api_key}:{secret_val}"

        parts = [
            f"curl -X {method.upper()} {shlex.quote(target_url)}",
            f"  -u {shlex.quote(auth_str)}",
            "  -H 'Accept: application/json'",
        ]

        # Handle body
        if json_body is not None and method.upper() in ["POST", "PUT", "PATCH"]:
            parts.append("  -H 'Content-Type: application/json'")
            if isinstance(json_body, (dict, list)):
                body_str = json.dumps(json_body)
                parts.append(f"  -d {shlex.quote(body_str)}")
            elif isinstance(json_body, str) and json_body.strip():
                # Compact JSON if possible
                try:
                    compact_str = json.dumps(json.loads(json_body))
                    parts.append(f"  -d {shlex.quote(compact_str)}")
                except Exception:
                    parts.append(f"  -d {shlex.quote(json_body.strip())}")

        return " \\\n".join(parts)

    def _extract_error_message(self, response: requests.Response, parsed_json: Optional[Any] = None) -> str:
        """Extract a readable error message from response or API payload."""
        if parsed_json and isinstance(parsed_json, dict):
            for key in ["Message", "message", "ErrorMessage", "errorMessage", "ExceptionMessage", "error", "description"]:
                if key in parsed_json and parsed_json[key]:
                    return str(parsed_json[key])
        
        # Fallback to HTTP status explanation
        reasons = {
            400: "Bad Request. Please verify your parameters or JSON body.",
            401: "Unauthorized. Invalid or expired API credentials.",
            403: "Forbidden. Account lacks permission for this action.",
            404: "Resource Not Found. Verify the ID or URL path.",
            405: "Method Not Allowed.",
            429: "Too Many Requests (Rate Limit).",
            500: "Internal Server Error in ShipStation API.",
            502: "Bad Gateway.",
            503: "Service Unavailable.",
            504: "Gateway Timeout.",
        }
        status_hint = reasons.get(response.status_code, response.reason or "Unknown Error")
        if response.text and len(response.text) < 200:
            return f"{status_hint}: {response.text.strip()}"
        return status_hint
