# Application Status Scrubber

Application Status Scrubber checks Gmail for recent job application emails, uses Claude to classify them, and creates a local HTML dashboard showing application progress.

## What it does

- Searches Gmail for messages from the last 90 days that match job-search terms.
- Classifies new messages as **Applied**, **Interviewing**, **Offer**, **Rejected**, or not job-related.
- Groups messages by company and role, choosing the furthest status reached for each application.
- Writes a table and a Sankey flow chart to `applications.html`.
- Checks Gmail every five minutes. The dashboard refreshes itself at the same interval.
- Saves classifications in `classified.json` so previously classified messages are not sent to Claude again.

## Requirements

- Python 3.9 or newer
- A Gmail account
- A Google Cloud OAuth desktop-app client with the Gmail API enabled
- An Anthropic API key

Install the Python packages used by the script:

```bash
python -m pip install anthropic google-auth google-auth-oauthlib google-api-python-client
```

Or:

```bash
python -m pip install -r ./requirements.txt
```

## Development

Create and activate a virtual environment, then install the project dependencies (including pytest):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

On macOS or Linux, activate the environment with `source .venv/bin/activate` instead. Run the test suite from the project folder with:

```bash
python -m pytest -q
```

## Setup

1. In Google Cloud, enable the Gmail API and create OAuth credentials for a **Desktop app**. Save the downloaded file as `credentials.json` in this project folder. The first run opens a browser for Google sign-in and consent; the resulting `token.json` stores the local OAuth token.
2. Set `ANTHROPIC_API_KEY` in your environment. For example, in PowerShell:

   ```powershell
   $env:ANTHROPIC_API_KEY = "your-api-key"
   ```

3. Start the script from the project folder:

   ```bash
   python scrubber.py
   ```

The script opens `applications.html` in your browser and keeps running in the terminal. Stop it with **Ctrl+C**. It scans up to 500 matching messages per sync and classifies only message IDs not already present in `classified.json`.

## Local files and privacy

- `credentials.json` and `token.json` are Google OAuth credentials and should remain private.
- `classified.json` contains message-derived company, role, subject, date, and status data.
- Email bodies are sent to Anthropic for classification, limited to the first 4,000 characters of each message body.
- These files, along with the generated `applications.html`, are listed in `.gitignore`.

The dashboard is a local file, but it loads Chart.js and the Sankey chart plugin from jsDelivr, so the chart needs an internet connection. The generated page includes company, role, status, last email date, and email count.

## Configuration

The main settings are near the top of `scrubber.py`:

- `QUERY`: Gmail search expression; defaults to a 90-day lookback and job-related terms.
- `REFRESH_SECONDS`: sync and dashboard refresh interval; defaults to 300 seconds.
- `OUT` and `CACHE`: dashboard and classification cache filenames.
- `MODEL`: Anthropic model used for message classification.
- `ALIASES`: optional company-name mappings for grouping variants under one name.

Deleting `classified.json` causes matching emails to be classified again. Changing the search query can include new messages, which will be classified on the next sync.
