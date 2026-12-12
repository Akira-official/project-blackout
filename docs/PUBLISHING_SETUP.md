# Connecting YouTube & Instagram — Step‑by‑Step

PROJECT BLACKOUT posts your videos using **your own** free developer credentials.
That's what keeps it private and self‑hosted — there's no middle‑man server that
ever sees your videos or passwords. You only do this **once**.

> In the app you don't need this file: open **Dashboard → 🔗 Publishing Accounts**
> (or the Setup Wizard) and click **Guided Connect** — it opens each page for you and
> checks everything. This document is the same steps in writing.

---

## ▶️ YouTube (about 5 minutes)

1. **Create a free Google Cloud project** → <https://console.cloud.google.com/projectcreate>
2. **Enable the YouTube Data API v3** for that project →
   <https://console.cloud.google.com/apis/library/youtube.googleapis.com> → **Enable**.
3. **Set up the OAuth consent screen** →
   <https://console.cloud.google.com/apis/credentials/consent>
   - User type: **External** → Create.
   - Fill the app name + your email.
   - Under **Test users**, click **Add users** and add **your own** Google address.
     (This lets you use it immediately without Google review.)
4. **Create the credentials** → <https://console.cloud.google.com/apis/credentials>
   → **Create credentials** → **OAuth client ID** → Application type: **Desktop app**
   → Create → **Download JSON**. This file is your `client_secret.json`.
5. In the app: **Publishing Accounts → YouTube → Connect / Manage → Select client_secret.json**,
   pick that downloaded file.
6. Click **Connect YouTube**, sign in, and press **Allow**. Done — you'll see your channel name. ✅

**Notes**
- The app requests only *upload* + *read channel name* permissions.
- Your login is stored securely (Windows Credential Manager when available); the app
  refreshes it automatically and never opens a browser during automatic uploads.

---

## 📸 Instagram (about 10 minutes)

Instagram only allows publishing to **Business** or **Creator** accounts through Meta's API.

1. **Switch your Instagram to Business/Creator** and **link it to a Facebook Page**
   (Instagram app → Settings → Account type and tools).
2. **Create a Meta app** → <https://developers.facebook.com/apps/> → **Create app** →
   type **Business**.
3. **Add the Instagram Graph API** product to the app.
4. **Generate an access token** in the Graph API Explorer →
   <https://developers.facebook.com/tools/explorer/>
   - Pick your app, then **Generate Access Token**.
   - Grant these permissions: `instagram_basic`, `instagram_content_publish`,
     `pages_show_list`, `pages_read_engagement`.
5. **Find your Instagram Business Account ID**: in the Explorer call `me/accounts`,
   then `{page-id}?fields=instagram_business_account`. The returned id is what you need.
6. **App ID / App Secret**: Meta app → **Settings → Basic**.
7. In the app: **Publishing Accounts → Instagram → Connect / Manage**, paste the four
   values, click **Test & Connect**. ✅

**Why we ask for App ID + Secret:** with them, the app automatically upgrades your
token to a **long‑lived (~60‑day)** token so you don't have to reconnect often.

**Requirements Instagram enforces (handled/validated for you):** Reels must be MP4
(H.264/AAC) — the app converts to this automatically before publishing.

---

## Troubleshooting

- **"Couldn't connect" (YouTube):** confirm the API is *enabled* and that your Google
  address is listed as a **Test user** on the consent screen.
- **"Couldn't connect" (Instagram):** the token may have expired (they're short‑lived by
  default) or the account isn't a Business/Creator linked to a Page. Re‑generate the token
  and provide App ID + Secret for a long‑lived one.
- Run **Dashboard → Help → 🩺 Run Doctor** any time — it checks the pieces and fixes
  common problems automatically.
