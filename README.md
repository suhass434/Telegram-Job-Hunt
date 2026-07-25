# JobSift

JobSift monitors Telegram job channels, filters obvious spam locally, classifies likely job posts with Google Gemini through the official Google Gen AI Python SDK, stores processed jobs in SQLite, and sends relevant matches to your Telegram bot chat.

## Features

- Monitors multiple Telegram channels with Telethon
- Ignores media-only messages
- Filters common spam before using the LLM
- Uses a strict JSON schema for classification
- Deduplicates by application link or message hash
- Sends formatted Telegram notifications
- Logs startup, incoming messages, filtering, duplicates, API failures, and sent notifications
- Retries Telegram reconnects and Gemini failures

## Setup

Create and activate a virtual environment:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Copy the environment template:

```bash
cp .env.example .env
```

Fill in `.env` with your credentials.

For Gemini classification, set:

```env
GEMINI_API_KEY=your_api_key_here
GEMINI_MODEL=gemini-2.5-flash
```

## Telegram API Credentials

1. Visit [my.telegram.org](https://my.telegram.org).
2. Sign in with your Telegram account.
3. Open **API development tools**.
4. Create an app and copy the `api_id` and `api_hash`.
5. Put them in `.env` as `TELEGRAM_API_ID` and `TELEGRAM_API_HASH`.
6. Put your own Telegram account phone number in `.env` as `TELEGRAM_PHONE`. This is used only for the channel-reading user session.

## Telegram Bot

1. Open Telegram and chat with [@BotFather](https://t.me/BotFather).
2. Run `/newbot` and follow the prompts.
3. Copy the bot token into `.env` as `BOT_TOKEN`.
4. Start a chat with your bot once so it can message you.
5. Put your user ID or target chat ID in `.env` as `CHAT_ID`.

You can get your user ID by messaging a Telegram ID helper bot, or by temporarily logging incoming updates with your bot.

## Channels

Add channels to `channels.txt` in the project root, one channel per line:

```text
@channel_one
https://t.me/channel_two
```

Blank lines and lines starting with `#` are ignored. Duplicate entries are removed automatically. Public channel usernames and public `https://t.me/...` links are supported.

The account or bot session must be able to access the channels. Public channel usernames usually work directly.

## Run

```bash
python -m jobsift.main
```

On the first run, Telethon may ask for an OTP for your user session. JobSift uses that user session to read channels and a separate bot session to send notifications. Do not enter your bot token when Telethon asks for the listener account; use your phone number/OTP for the user session.

## Manual Test

To test filtering and Gemini classification without waiting for a real channel post:

```bash
python -m jobsift.test_message "We are hiring Associate Software Engineer. Java, Spring Boot, REST APIs. Experience 0-1 years. Location Bangalore. Apply: https://example.com/apply"
```

To also send the result to your Telegram bot when Gemini marks it relevant:

```bash
python -m jobsift.test_message "We are hiring Associate Software Engineer. Java, Spring Boot, REST APIs. Experience 0-1 years. Location Bangalore. Apply: https://example.com/apply" --notify
```

## Deploy on Fly.io

Install the Fly CLI, then sign in:

```bash
fly auth login
```

Create the app. Replace `jobsift-your-name` with a unique app name:

```bash
fly apps create jobsift-your-name
```

Update `fly.toml` so the `app` value matches your app name:

```toml
app = "jobsift-your-name"
```

Create a persistent volume for Telegram sessions and SQLite:

```bash
fly volumes create jobsift_data --size 1 --region sin
```

Set secrets from your local `.env` values:

```bash
fly secrets set TELEGRAM_API_ID="your_api_id"
fly secrets set TELEGRAM_API_HASH="your_api_hash"
fly secrets set TELEGRAM_PHONE="+91your_phone_number"
fly secrets set BOT_TOKEN="your_bot_token"
fly secrets set CHAT_ID="your_chat_id"
fly secrets set GEMINI_API_KEY="your_gemini_api_key"
```

Deploy:

```bash
fly deploy
```

Watch logs:

```bash
fly logs
```

The first deploy may need Telegram OTP login. SSH into the machine and run the app once interactively:

```bash
fly ssh console
python -m jobsift.main
```

After the session files are created in `/data`, stop the interactive process with `Ctrl+C`. Fly will keep running the normal app process, and the session files will persist on the volume.

## Classification Prompt

The classifier prompt lives in:

```text
jobsift/prompts/system_prompt.txt
```

Edit this file to change your target roles, skills, preferred locations, or rejection rules without touching Python code.

## Data

Processed jobs are stored in SQLite. By default:

```text
jobsift.sqlite3
```

Override this with `DATABASE_PATH` in `.env`.

## Notes

Gemini `gemini-2.5-flash` is used by default for low-cost classification. Override with `GEMINI_MODEL` if needed.
