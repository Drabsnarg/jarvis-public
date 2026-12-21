# Checkpoint B live test plan (v1.1.20 session 2): run with CJ, in this order

This plan runs only after:
- the combined Codex audit says `VERDICT: READY`;
- v1.1.20 is installed;
- Gmail is connected (`10_DOCS/GOOGLE_CLOUD_SETUP_v1120.md`).

Every agent runs on the local model (qwen3:8b, D101), so the local AI switch must be on (`jarvis local on`).

Nothing below sends, forwards or deletes mail. Spam and Trash moves happen only when you click
**Confirm** on an exact preview. Stop at any step whose result differs from what's expected, and send
back what you saw.

## Before you start (once)
1. **Check the connection.** In chat, type: `/agent template spam-filter`.
   - Expected: a card describing spam-filter and its exact tools: Gmail with label JARVIS/Spam, archive,
     at most 20 per run, and Spam and Trash only proposed.
   - Click **Confirm**.
2. Type `/agent template inbox-watcher`.
   - Expected: a card with Gmail read-only and notices in Jarvis notifications only.
   - Click **Confirm**.
3. Open **Agents** and confirm both are listed with schedule **Only when asked**.
4. Send back: "templates made" plus anything that looked different.

## (a) Read-only agent run on real mail
Goal: a real Gmail read through an agent, with `steps > 0`, and results that match the mailbox.

1. In chat, type: `create an agent`. Name it `mail-reader` and give it the purpose "Read my newest
   inbox mail and list sender and subject".
   - Expected: the card proposes Gmail with read ops only (status, search, read, thread, classify, scan,
     propose).
   - Click **Confirm**.
2. Open **Agents > mail-reader > Tasks**. In **New task**, type: `Search my inbox (limit 3) and read
   those 3 messages. List sender and subject for each.` Click **Run now**.
3. When the job is done, open its result.
   - Expected: the answer header says "N tool step(s)" with N of at least 2.
   - Expected: the 3 senders and subjects are your 3 newest inbox messages. Compare them in Gmail.
   - **Activity** shows `tool_ok` for `gmail`.
4. Send back:
   - the step count;
   - whether the 3 messages match Gmail (yes or no);
   - any refusal text, word for word.

## (b) spam-filter live run, capped at 20, report and Undo first
1. **Agents > spam-filter > Tasks**. In **New task**, type `Filter spam from my inbox`, then click
   **Run now**.
2. Open the result. Expected:
   - a section **"Gmail changes made by this run (from the account journal)"**, listing every message
     changed (id | sender | subject | status);
   - at most **20** distinct messages;
   - every change is a `JARVIS/Spam` label and archive;
   - anything proposed for Spam is under **"Proposed for CJ (not done…)"**.
3. Open **Gmail Review** (left rail) and pick your account. Under **"Changes made by agents and by
   you"**, expect one entry per batch, "Changed by agent spam-filter", with **Undo this message** and
   **Undo the whole batch**.
4. In Gmail itself, the moved messages carry the `JARVIS/Spam` label under **All Mail** and are not in
   the Inbox. None are in Trash or Spam.
5. Check every listed message. Do not undo anything yet; step (d) does that.
6. Send back:
   - how many were changed;
   - any message that should not have been touched (sender only is fine);
   - whether anything appeared under "Waiting for your confirmation".

## (c) inbox-watcher first run: its review report
1. Optional: in **Gmail Review > Inbox-watcher rules**, add your VIP senders, one per line. Leave
   **Mode** on **Review mode** and click **Save inbox-watcher rules**.
2. **Agents > inbox-watcher > Tasks**. In **New task**, type `Check my new mail`, then click **Run now**.
3. Open the result. Expected:
   - a section **"Mail notifications (review mode: nothing was sent…)"** listing sender | subject |
     rule;
   - the **Notifications** panel shows no new inbox-watcher notices;
   - the tray shows no mail toast;
   - Gmail is unchanged: inbox-watcher has no change ops.
4. Send back:
   - the listed lines (sender and rule only is fine);
   - messages you expected but didn't see;
   - messages that should not be there.

   From that you decide whether to switch **Mode** to **Live** and whether to tune the keywords.

## (d) Undo one move, to prove it reverses
1. In **Gmail Review**, under the spam-filter "archive" batch, pick one message and click **Undo this
   message**.
   - Expected: the line reads "Undone: <id> reverted".
2. Under the matching "label JARVIS/Spam" batch, click **Undo this message** for the same message.
3. In Gmail, that message is back in the Inbox without the `JARVIS/Spam` label. The others stay
   archived.
4. Send back: "undo ok", or what you saw instead.

## After Checkpoint B (not part of this test)
- D97: publish the Google app (**Google Auth platform > Audience > Publish app**) and reconnect.
- Only then turn on a schedule for spam-filter (for example daily) or inbox-watcher (for example
  every 30 minutes).
- inbox-watcher's default is 60 AI calls a day. A 30-minute schedule needs about 150-200, so raise its
  AI calls a day in its Limits tab.
- Raising spam-filter's per-run cap above 20 is a new grant: **Agents > spam-filter > Tools & grants > Gmail**.
- Built-in search: Research Desk, **Advanced settings: search provider**, then **Use the built-in
  search**.
  - It appears once the install step has run. The installer runs it, or run
    `30_SCRIPTS\install-searxng.ps1`.
  - Your WSL SearXNG on 8888 stays as it is until you switch.
