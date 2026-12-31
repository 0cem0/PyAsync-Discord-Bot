# PyAsync Discord Bot 

[🇫🇷 Lire en Français](README_FR.md) | 🇬🇧 English Version

> A lightweight and 100% asynchronous Discord bot built with Python, showcasing non-blocking API calls and concurrent task management.

This project demonstrates how to build a Discord bot in Python capable of handling multiple operations simultaneously without blocking the Event Loop using `asyncio`.

---

## Features

- **Asynchronous Architecture**: Built with `discord.py` and `aiohttp` for optimal performance.
- **Auto-responder**: Chat listener with basic interactions (keyword detection).
- **Non-blocking Timer**: Background timers allowing the bot to keep serving other users concurrently.
- **Anti-raid Audit**: Finds weak spots in a server's configuration and explains how to fix them.
- **Live Crypto Tracker**: Asynchronous integration with CoinGecko API to get real-time cryptocurrency prices in EUR.

---

## Installation

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure Your Token**:
   - Create a `.env` file next to `script.py`
   - Add the line `DISCORD_TOKEN=your_token` (from the Discord Developer Portal). Never publish it.

3. **Invite the Bot** (replace `YOUR_ID` with the Application ID):
   ```
   https://discord.com/oauth2/authorize?client_id=YOUR_ID&scope=bot+applications.commands&permissions=536890400
   ```

---

## Usage

Run the bot directly from your terminal:

```bash
python script.py
```

### Available Commands

| Command | Example | Description |
| :--- | :--- | :--- |
| `!ping` | `!ping` | Returns the current bot latency in milliseconds. |
| `!timer` | `!timer 10` | Starts a non-blocking asynchronous countdown. |
| `!crypto` | `!crypto bitcoin` | Fetches and displays the real-time price of the specified crypto in EUR. |

---

## Anti-raid Audit

Administrator-only commands (reports are written in French):

| Command | Description |
| :--- | :--- |
| `/audit` | Report of weak spots, visible only to you. |
| `/alertes` | Sets the private channel that receives new findings (otherwise the owner gets a DM). |

An automatic audit runs at startup, every 6 hours and after a server change.

It checks the verification level, moderator 2FA, @everyone and member permissions, administrator bots, AutoMod, slowmode, webhooks, invites and onboarding roles. It changes nothing.

If your member role is not named "Membre", "Member" or "Verified", add its name in lowercase to `NOMS_ROLES_MEMBRES` (`audit.py`).

"Manage Server" and "Manage Webhooks" are only used to read. Without them, the related checks are reported as skipped.

---

## Discord API Prerequisite
Make sure to enable the **Message Content Intent** in the *Bot* section of your Discord Developer Portal.
