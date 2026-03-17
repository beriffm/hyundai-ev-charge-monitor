# 🔋 Hyundai / Kia EV Charge Monitor

**Automatically checks your Hyundai or Kia EV's charge level in the evening and sends you a Telegram notification if the car isn't plugged in.**

Never wake up to an uncharged EV again.

---

## How It Works

At configurable times (default: 22:00, 23:00, 00:00), the monitor checks your vehicle's battery status via the Bluelink/Kia Connect API:

| Scenario | Action |
|---|---|
| Battery ≥ 80% | ✅ All good, no notification |
| Battery < 80%, but charging | ⚡ OK, charging in progress |
| Battery < 80%, **not charging** | 🔔 **Telegram alert sent!** |

## Features

- 🔌 Direct Bluelink API access — no third-party library dependencies
- 📱 Telegram notifications (free, unlimited)
- 🐳 Docker-ready for Unraid, Synology, Raspberry Pi
- 🔄 Automatic token refresh
- 🛡️ No reCAPTCHA issues (uses refresh token flow)
- ⏰ Configurable check times and battery threshold
- 📊 Detailed logging

## Quick Start

### Prerequisites

- **Hyundai Bluelink** or **Kia Connect** subscription (EU region)
- **Docker** and **Docker Compose**
- A **Telegram** account (for notifications)
- **Google Chrome** + **Python 3.10+** on any computer (one-time token generation)

### 1. Get Your Refresh Token (One-Time Setup)

Hyundai's EU login requires solving a reCAPTCHA, so automated login isn't possible. Instead, you log in once manually and extract a refresh token that the monitor uses going forward.

<details>
<summary><b>🍎 macOS</b></summary>

```bash
mkdir ~/bluelink-token && cd ~/bluelink-token
python3 -m venv .venv
source .venv/bin/activate
pip install selenium requests webdriver-manager
```

Download the token script:
```bash
curl -O https://raw.githubusercontent.com/user/hyundai-ev-charge-monitor/main/scripts/get_token.py
python3 scripts/get_token.py
```

Or run it inline — see [scripts/get_token.py](scripts/get_token.py).

</details>

<details>
<summary><b>🐧 Linux (with Desktop/GUI)</b></summary>

```bash
sudo apt install chromium-browser python3-venv
mkdir ~/bluelink-token && cd ~/bluelink-token
python3 -m venv .venv
source .venv/bin/activate
pip install selenium requests webdriver-manager
curl -O https://raw.githubusercontent.com/user/hyundai-ev-charge-monitor/main/scripts/get_token.py
python3 scripts/get_token.py
```

</details>

<details>
<summary><b>🪟 Windows</b></summary>

```powershell
mkdir $env:TEMP\bluelink-token; cd $env:TEMP\bluelink-token
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install selenium requests webdriver-manager
# Download get_token.py, then:
py get_token.py
```

</details>

<details>
<summary><b>🔧 Manual Method (any OS, no Selenium needed)</b></summary>

If Selenium doesn't work on your system, you can get the token manually:

1. Open Chrome and go to:
   ```
   https://idpconnect-eu.hyundai.com/auth/api/v2/user/oauth2/authorize?client_id=peuhyundaiidm-ctb&redirect_uri=https%3A%2F%2Fctbapi.hyundai-europe.com%2Fapi%2Fauth&nonce=&state=PL_&scope=openid+profile+email+phone&response_type=code&connector_client_id=peuhyundaiidm-ctb&connector_scope=&connector_session_key=&country=&captcha=1&ui_locales=en-US
   ```

2. Log in with your Bluelink credentials and solve the reCAPTCHA.

3. After login, **in the same tab**, go to:
   ```
   https://idpconnect-eu.hyundai.com/auth/api/v2/user/oauth2/token
   ```
   This will show JSON with your tokens — or use the [scripts/exchange_code.py](scripts/exchange_code.py) helper.

4. Copy the `refresh_token` value.

</details>

> ⚠️ **Security:** Treat your refresh token like a password. Anyone with it has full access to your Bluelink account and vehicle.

### 2. Set Up Telegram Bot (2 minutes)

1. Open Telegram, search for **@BotFather**
2. Send `/newbot`, choose a name (e.g., "EV Charge Monitor")
3. Copy the **Bot Token**
4. Search for your new bot in Telegram, send `/start`
5. Open: `https://api.telegram.org/bot<YOUR_TOKEN>/getUpdates`
6. Find your **Chat ID** in the JSON response under `result[0].message.chat.id`

### 3. Deploy with Docker

```bash
# Clone the repo
git clone https://github.com/beriffm/hyundai-ev-charge-monitor.git
cd hyundai-ev-charge-monitor

# Create config
cp .env.example .env
nano .env  # Fill in your values
```

Edit `.env`:
```env
BLUELINK_REFRESH_TOKEN=your-refresh-token-here
BLUELINK_PIN=1234
TELEGRAM_BOT_TOKEN=123456789:ABCdefGhIjKlMnOpQrStUvWxYz
TELEGRAM_CHAT_ID=123456789
```

Start:
```bash
docker compose up -d
docker logs -f ev-charge-monitor
```

You should see:
```
INFO: Access Token erhalten.
INFO: Geraet registriert.
INFO: Fahrzeug: IONIQ 5 (VIN: KMHXXXXXXXXXXXXXXX)
INFO: Erster Check...
INFO: Ladestand: 85%
INFO: Laedt: NEIN
INFO: Ladestand 85% >= 80% – OK.
```

### 4. Verify

```bash
# Manual check
docker exec ev-charge-monitor python3 check_now.py

# View logs
docker logs -f ev-charge-monitor
```

## Configuration

All settings are in the `.env` file:

| Variable | Default | Description |
|---|---|---|
| `BLUELINK_REFRESH_TOKEN` | *(required)* | Your Bluelink refresh token |
| `BLUELINK_PIN` | *(required)* | 4-digit Bluelink PIN |
| `VEHICLE_VIN` | *(auto-detect)* | Vehicle VIN (optional if only one car) |
| `MIN_CHARGE_PERCENT` | `80` | Minimum charge level before alert |
| `CHECK_HOURS` | `22,23,0` | Hours to check (comma-separated, 24h) |
| `REPEAT_ALERTS` | `true` | Re-alert on next check if still not charging |
| `TELEGRAM_BOT_TOKEN` | *(required)* | Telegram bot token from @BotFather |
| `TELEGRAM_CHAT_ID` | *(required)* | Your Telegram chat ID |
| `LOG_LEVEL` | `INFO` | Logging verbosity (DEBUG, INFO, WARNING, ERROR) |

### Check Time Examples

| Schedule | `CHECK_HOURS` |
|---|---|
| 22:00, 23:00, 00:00 (default) | `22,23,0` |
| Every hour 21–01 | `21,22,23,0,1` |
| Only at 22:00 | `22` |
| Weekday evenings only | Use cron on the host instead |

## Deployment Options

### Unraid

Copy the project to `/mnt/user/appdata/ev-charge-monitor/`, create `.env`, then:
```bash
docker compose up -d
```

### Synology NAS

Upload via File Station to a shared folder, SSH in, then `docker compose up -d`.

### Raspberry Pi

```bash
git clone https://github.com/beriffm/hyundai-ev-charge-monitor.git
cd hyundai-ev-charge-monitor
cp .env.example .env && nano .env
docker compose up -d
```

### systemd (without Docker)

```bash
pip install -r requirements.txt
cp .env.example .env && nano .env

# Create service
sudo tee /etc/systemd/system/ev-charge-monitor.service << EOF
[Unit]
Description=EV Charge Monitor
After=network.target

[Service]
Type=simple
WorkingDirectory=/opt/ev-charge-monitor
ExecStart=/usr/bin/python3 monitor.py
Restart=always
RestartSec=60
EnvironmentFile=/opt/ev-charge-monitor/.env

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl enable --now ev-charge-monitor
```

## Troubleshooting

**"Access Token erhalten" but then error on vehicles**
→ Make sure device registration succeeds. Check logs for "Geraet registriert."

**"403 Forbidden" on status endpoint**
→ The Control Token (PIN) is required. Verify your PIN is correct in `.env`.

**"Refresh token expired"**
→ Re-run the token script (`get_token.py`) and update `.env`. Tokens typically last several months.

**"Ladestand: None"**
→ The car may be in deep sleep. The monitor uses cached data and doesn't wake the car. Try again after the car has been driven.

**Docker container keeps restarting**
→ Check `docker logs ev-charge-monitor`. Most likely a missing or malformed `.env` file.

## How the API Works

This monitor communicates directly with Hyundai's EU Connected Car API (`prd.eu-ccapi.hyundai.com`). The authentication flow is:

1. **Refresh Token** → Exchange for Access Token (auto-refreshes)
2. **Device Registration** → Register as a virtual device
3. **PIN Verification** → Get Control Token for vehicle access
4. **Status Query** → Read cached vehicle status (doesn't wake the car)

No third-party libraries are used for the API communication — just `requests`. This makes the project resilient against library-breaking changes when Hyundai updates their API.

## Project Structure

```
├── monitor.py          # Main scheduler (runs checks at configured times)
├── hyundai_api.py      # Direct Bluelink EU API client
├── notifications.py    # Telegram notification sender
├── check_now.py        # Manual one-time status check
├── scripts/
│   └── get_token.py    # One-time refresh token generator
├── Dockerfile
├── docker-compose.yml
├── .env.example
└── requirements.txt
```

## Supported Vehicles

Tested with:
- Hyundai IONIQ 5
- Hyundai IONIQ 6

Should work with any Hyundai/Kia EV that supports Bluelink/Kia Connect in the **EU region**. Other regions (US, CA, AU, KR) use different API endpoints and are not currently supported.

## Contributing

Contributions are welcome! Please open an issue first to discuss changes.

Possible improvements:
- [ ] Support for other regions (US, CA, AU)
- [ ] Kia Connect support
- [ ] Auto-start charging via API if forgotten
- [ ] Web dashboard for status history
- [ ] Support for additional notification channels (Pushover, ntfy, email)

## Credits

- Inspired by [bluelinky](https://github.com/Hacksore/bluelinky) and [hyundai_kia_connect_api](https://github.com/Hyundai-Kia-Connect/hyundai_kia_connect_api)
- Refresh token flow based on work by the [Hyundai-Kia-Connect community](https://github.com/Hyundai-Kia-Connect)

## Disclaimer

This project uses Hyundai's unofficial Connected Car API. Hyundai may change or restrict the API at any time. Use at your own risk. This project is not affiliated with or endorsed by Hyundai Motor Company.

## License

MIT License — see [LICENSE](LICENSE).
