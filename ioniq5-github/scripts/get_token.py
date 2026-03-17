#!/usr/bin/env python3
"""
Hyundai Bluelink EU – Refresh Token Generator

Logs in via Selenium (Chrome), solves reCAPTCHA manually,
then exchanges the auth code for a refresh token at the
Hyundai CCAPI endpoint.

Usage:
    pip install selenium requests webdriver-manager
    python3 get_token.py

Requirements:
    - Google Chrome installed
    - Python 3.10+
"""

import re
import time
import requests
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager

# Hyundai EU SPA credentials (public, same for all users)
CLIENT_ID = "6d477c38-3ca4-4cf3-9557-2a1929a94654"
BASIC_AUTH = "Basic NmQ0NzdjMzgtM2NhNC00Y2YzLTk1NTctMmExOTI5YTk0NjU0OktVeTQ5WHhQekxwTHVvSzB4aEJDNzdXNlZYaG10UVI5aVFobUlGampvWTRJcHhzVg=="
SPA_REDIRECT = "https://prd.eu-ccapi.hyundai.com:8080/api/v1/user/oauth2/redirect"
SPA_TOKEN_URL = "https://prd.eu-ccapi.hyundai.com:8080/api/v1/user/oauth2/token"

# Login page (supports reCAPTCHA)
CTB_LOGIN_URL = (
    "https://idpconnect-eu.hyundai.com/auth/api/v2/user/oauth2/authorize?"
    "client_id=peuhyundaiidm-ctb"
    "&redirect_uri=https%3A%2F%2Fctbapi.hyundai-europe.com%2Fapi%2Fauth"
    "&nonce=&state=PL_"
    "&scope=openid+profile+email+phone"
    "&response_type=code"
    "&connector_client_id=peuhyundaiidm-ctb"
    "&connector_scope=&connector_session_key="
    "&country=&captcha=1&ui_locales=en-US"
)

# SPA auth URL (called after login to get SPA auth code)
SPA_AUTH_URL = (
    "https://idpconnect-eu.hyundai.com/auth/api/v2/user/oauth2/authorize?"
    f"response_type=code&client_id={CLIENT_ID}"
    f"&redirect_uri={SPA_REDIRECT}"
    "&lang=en&state=ccsp"
)


def main():
    print()
    print("=" * 55)
    print("  Hyundai Bluelink EU – Refresh Token Generator")
    print("=" * 55)
    print()

    # Launch Chrome
    options = webdriver.ChromeOptions()
    options.add_argument("user-agent=Mozilla/5.0 (Linux; Android 4.1.1; "
                         "Galaxy Nexus Build/JRO03C) AppleWebKit/535.19 "
                         "(KHTML, like Gecko) Chrome/18.0.1025.166 "
                         "Mobile Safari/535.19_CCS_APP_AOS")
    options.add_argument("--window-size=800,600")

    print("[1/4] Starting Chrome...")
    driver = webdriver.Chrome(
        service=Service(ChromeDriverManager().install()),
        options=options,
    )

    # Step 1: Login
    print("[2/4] Opening Bluelink login page...")
    driver.get(CTB_LOGIN_URL)

    print()
    print("-" * 55)
    print("  Please log in with your Bluelink credentials")
    print("  and solve the reCAPTCHA in the browser window.")
    print("-" * 55)
    input("\n  Press Enter AFTER successful login... ")

    # Step 2: Get SPA auth code
    print("\n[3/4] Exchanging session for auth code...")
    driver.get(SPA_AUTH_URL)
    time.sleep(3)

    current_url = driver.current_url
    driver.quit()

    code_match = re.search(r"code=([^&]+)", current_url)
    if not code_match:
        print(f"\n❌ No auth code found in URL: {current_url}")
        print("   This can happen if the session expired.")
        print("   Please try again — be quicker after login.")
        return

    code = code_match.group(1)
    print(f"   Auth code: {code[:12]}...")

    # Step 3: Exchange code for tokens
    print("[4/4] Exchanging auth code for refresh token...")

    resp = requests.post(SPA_TOKEN_URL, data={
        "grant_type": "authorization_code",
        "redirect_uri": SPA_REDIRECT,
        "code": code,
    }, headers={
        "Authorization": BASIC_AUTH,
        "Content-Type": "application/x-www-form-urlencoded",
    })

    if resp.status_code != 200:
        print(f"\n❌ Token exchange failed: {resp.status_code}")
        print(f"   {resp.text[:200]}")
        return

    data = resp.json()
    refresh_token = data.get("refresh_token", "")

    print()
    print("=" * 55)
    print("  ✅ SUCCESS!")
    print("=" * 55)
    print()
    print(f"  Refresh Token: {refresh_token}")
    print()
    print(f"  Length: {len(refresh_token)} characters")
    print()
    print("  Copy this token into your .env file as:")
    print(f"  BLUELINK_REFRESH_TOKEN={refresh_token}")
    print()
    print("=" * 55)

    # Save to file
    with open("refresh_token.txt", "w") as f:
        f.write(refresh_token)
    print(f"  Also saved to: refresh_token.txt")
    print()
    print("  ⚠️  Keep this token secret!")
    print("  Anyone with it can access your vehicle.")
    print()


if __name__ == "__main__":
    main()
