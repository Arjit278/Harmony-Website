# Automatic article syndication (daily, 11:00)

Every daily article is published to the site and then cross-posted to each
platform whose credential is present in the project `.env`
(`F:\gomasterg\ClaudeAgent\.env`). Platforms without credentials are skipped and
logged — they never break the run. Posts use the article's canonical URL so the
site keeps the SEO value.

## Platforms and what each needs

| Platform | Env vars | Notes | Cost |
|---|---|---|---|
| **LinkedIn** (profile) | `LINKEDIN_ACCESS_TOKEN`, `LINKEDIN_AUTHOR_URN` | Official API, article card format. Token ~60 days. | Free |
| **Dev.to** | `DEVTO_API_KEY` | Markdown + `canonical_url` back to your site. Best dev reach. | Free |
| **Hashnode** | `HASHNODE_TOKEN`, `HASHNODE_PUBLICATION_ID` | GraphQL publish. | Free |
| **Mastodon** | `MASTODON_INSTANCE`, `MASTODON_TOKEN` | e.g. `https://mastodon.social`. | Free |
| **Telegram** | `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | Bot posts to a channel/group. | Free |
| **Blogger** | `BLOGGER_ACCESS_TOKEN`, `BLOGGER_BLOG_ID` | Google OAuth token. | Free |

Medium's public write API no longer issues tokens, so it is not included.
X/Twitter is pay-per-use; add it later if you fund the API.

## Connect LinkedIn (one time)

1. Create an app: https://www.linkedin.com/developers/apps
2. Add product **Share on LinkedIn** (grants `w_member_social`).
3. Under **Auth**, add redirect URI `https://www.harmony-business-intelligence.xyz/callback`.
4. Put in `.env`:
   ```
   LINKEDIN_CLIENT_ID=...
   LINKEDIN_CLIENT_SECRET=...
   LINKEDIN_REDIRECT_URI=https://www.harmony-business-intelligence.xyz/callback
   ```
5. Run `python automation/linkedin_auth.py`, open the printed URL, approve.
6. Run `python automation/linkedin_auth.py --code <CODE>`.

Tokens are written to `.env`; the next 11:00 run posts automatically.

## Connect Dev.to (2 minutes)

Profile → Settings → Extensions → **Generate API key** → add `DEVTO_API_KEY=...` to `.env`.

## No-code LinkedIn alternative (RSS)

The site now publishes `https://harmony-business-intelligence.xyz/blog/feed.xml`.
If you prefer not to manage a token, connect that RSS feed in Zapier / Make /
IFTTT to a "New LinkedIn post" action. Both routes can coexist.

## Test without posting

```
python automation/syndicate.py
```
Prints each platform's status. Without credentials it reports `not configured`
and makes no external calls for that platform.

## Where results are logged

`automation/logs/seo_daily.log` records `syndicated: ...` for each run.
