# TAHA Likes Telegram Bot (Vercel)

This is a Flask webhook bot for Vercel. It supports `/start`, `/help`, `/remain`,
and `/likes pk UID`.

## Important
- The project does **not** include game-account tokens or reverse-engineered game endpoints.
- `/likes` only forwards a request to an HTTPS provider API that you own or are explicitly authorized to use.
- Do not commit bot tokens, provider keys, game tokens, or `.env` files to GitHub.
- The provider should return JSON such as:
  `{"status":"success","likes_given":10,"likes_after":123}`.
  The bot will not claim success unless the provider confirms it.

## Deploy
1. Upload these files to a new GitHub repository.
2. Import that repository at https://vercel.com/new.
3. In Vercel → Project → Settings → Environment Variables, add:
   - `BOT_TOKEN`
   - `TELEGRAM_WEBHOOK_SECRET`
   - `LIKES_API_URL` (only your authorized HTTPS API)
   - `LIKES_API_KEY`
4. Redeploy after adding environment variables.
5. Set the Telegram webhook from a trusted terminal (with your own bot token and deployed URL):

```bash
curl -X POST "https://api.telegram.org/bot<YOUR_BOT_TOKEN>/setWebhook" \
  -H "Content-Type: application/json" \
  -d '{"url":"https://YOUR-PROJECT.vercel.app/webhook","secret_token":"YOUR_WEBHOOK_SECRET"}'
```

6. Open `https://YOUR-PROJECT.vercel.app/health`; it should show `{"status":"ok"}`.
7. In Telegram, test `/start`, then `/remain`.

## Provider integration
Configure `LIKES_API_URL` and `LIKES_API_KEY` only if you have a documented, authorized provider API.
The bot sends a JSON POST body with `region` and `uid`, plus `Authorization: Bearer ...`.
