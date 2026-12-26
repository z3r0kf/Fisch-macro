# Discord notifications

Zero Client supports optional channel notifications through a Discord webhook. This is not Discord OAuth, bot login, or account linking.

## Configure

1. In Discord, open the channel where notifications should appear.
2. Open **Edit Channel → Integrations → Webhooks** and create a webhook.
3. Copy its webhook URL.
4. In Zero Client, open the right-side Settings drawer and choose **DISCORD WEBHOOK SETUP**.
5. Paste the URL. Zero Client validates that it is an HTTPS Discord webhook endpoint and stores it in Windows Credential Manager.
6. Choose whether to send a test message.

The webhook URL is a secret. Do not paste it into chat, screenshots, issue reports, or source files. Zero Client does not write it to settings or diagnostic logs.

## Available notifications

- **Discord Catch Alerts** sends one short notification when the fishing engine confirms one or more catches.
- **Hourly Reports** sends a session summary once per hour while Zero Client remains open.

Both features are OFF by default and require a configured webhook. Outgoing messages disable automatic mention parsing so notification text cannot ping roles or everyone.

## Remove

Use **REMOVE DISCORD WEBHOOK** in the Settings drawer. This removes the saved credential and disables catch alerts and hourly reports.

## Limitations

- Notifications require an internet connection and a valid Discord webhook.
- Hourly reports are scheduled only while Zero Client is running; they are not sent while the app is closed.
- Catch alerts report the confirmed catch count. They do not identify fish names, mutations, or rarity.
- Rare-catch alerts, Discord account linking, and a Zero Client account system are not implemented.
