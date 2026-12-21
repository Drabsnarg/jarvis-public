# Google Cloud setup for Jarvis Gmail (v1.1.20, Checkpoint B)

What this does: it gives Jarvis its own Google "Desktop app" client, so Jarvis can ask Google for
permission to read and organize your Gmail. You do this once. It needs your own Google sign-in in the
browser, so only you can do it.

Policy: D97. The app stays in **Testing** during the build. In Testing, Google ends the sign-in after
7 days, so you would reconnect weekly. Switch it to **In production** before any agent runs on a
schedule. That last part is step 9 and comes later.

Sources: the Google Cloud console steps were checked on 2026-11-14 against Google's own guides:
- [Configure the OAuth consent screen](https://developers.google.com/workspace/guides/configure-oauth-consent)
- [Create access credentials](https://developers.google.com/workspace/guides/create-credentials)
- [Enable Google Workspace APIs](https://developers.google.com/workspace/guides/enable-apis)

Menu names can still change. Lines marked UNVERIFIED were not in those pages.

## 1. Create a Google Cloud project
1. Open https://console.cloud.google.com/ and sign in with the Google account whose Gmail Jarvis
   should use.
2. In the project picker at the top, choose **New project**.
3. Name it `Jarvis`, then **Create**. Wait for the notification, then select the project in the picker.
   UNVERIFIED: the exact button wording; Google's guide only links to "Create a Cloud project".

## 2. Enable the Gmail API
1. Go to **Menu > APIs & Services > Library**.
2. Search for **Gmail API**, open it, and click **Enable**.

## 3. Set up the consent screen (Google Auth platform)
1. Go to **Menu > Google Auth platform > Branding**. If it says "Google Auth platform not configured
   yet", click **Get Started**.
2. **App Information**:
   - App name: `Jarvis`.
   - User support email: your address.
   - Click **Next**.
3. **Audience**: choose **External**, then **Next**.
4. **Contact Information**: your address, then **Next**.
5. **Finish**: tick **I agree to the Google API Services: User Data Policy**, then click **Continue**,
   then **Create**.

## 4. Add yourself as a test user
1. Click **Audience**.
2. Under **Test users**, click **Add users**, enter your Gmail address, and click **Save**.
3. Leave **Publishing status** at **Testing** for now (D97).

## 5. Add the one scope Jarvis uses
1. Go to **Data Access**, then **Add or Remove Scopes**.
2. Filter for `gmail.modify` and tick `https://www.googleapis.com/auth/gmail.modify`.
3. Click **Update**, then **Save**.

Jarvis asks for exactly this scope and refuses any other.
- It lets Jarvis read mail, add and remove labels, archive, and move mail to Spam or Trash.
- It does not allow permanent deletion.
- Sending stays switched off in this build.

## 6. Create the Desktop client
1. Go to **Menu > Google Auth platform > Clients**, then **Create Client**.
2. Set **Application type** to **Desktop app**, and **Name** to `Jarvis desktop`.
3. Leave **Use this client for an AI-powered agent** unticked. Google says this cannot be changed
   later, and Jarvis does not need it.
4. Click **Create**.
5. **Copy the Client ID and the Client secret now.** UNVERIFIED: Google may show the secret only in
   this dialog. If there is a **Download JSON** button, save the file somewhere private. Do not put it
   on the AITOOLS drive.

There is no redirect address to register. A Desktop client allows Jarvis's own
`http://127.0.0.1:<port>/oauth/google/callback`, which only listens during the sign-in.

## 7. Enter the client in Jarvis
1. Open Jarvis, then **Settings > Accounts and connectors**, Gmail section.
2. Fill in:
   - **Account label**: for example `CJ Gmail`.
   - **Google Desktop client ID**: paste it.
   - **Google Desktop client secret**: paste it.
3. Click **Save Gmail account**. The secret goes to Windows Credential Manager, never into a file.

## 8. Connect
1. Click **Connect Gmail**. Your browser opens Google's sign-in.
2. Choose your account.
3. Google warns that the app is unverified, because it is in Testing and you made it yourself. Click
   **Continue**.
4. Allow the Gmail permission.
5. The browser says you can close it, and Jarvis shows the account as connected with your address.
6. Click **Test Connection**. Expected result: your Gmail address.

## 9. Later, before any agent runs on a schedule (D97)
Before turning on spam-filter's or inbox-watcher's schedule:
1. Go to **Google Auth platform > Audience** and click **Publish app**, so it is In production.
2. Then click **Reconnect** in Jarvis.

UNVERIFIED: whether an unverified, In-production app for a single user still gets the 7-day token
limit. Google's text ties that limit to Testing. If Jarvis asks you to reconnect after 7 days anyway,
tell the builder.

## If something goes wrong
- **"Access blocked: Jarvis has not completed the Google verification process"**: your address is not
  in **Test users** (step 4).
- **"redirect_uri_mismatch"**: the client is not a **Desktop app** (step 6). Make a new Desktop client.
- **Jarvis says "consent_required" or "token_missing"**: click **Connect Gmail** (or **Reconnect**)
  again.
