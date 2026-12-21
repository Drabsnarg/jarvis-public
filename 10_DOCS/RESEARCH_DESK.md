# Research Desk — November 12 daytime build

Research Desk is a local, read-only public-web research feature. The dashboard,
Chat commands, and explicitly granted agents can
search. The dashboard can save cited reports and create optional watchlists.
Search and report reads are on demand; simply opening the dashboard never
contacts a search provider.

In chat (D159): `/research <question>` shows a card; CJ's Confirm starts the same
checked Quick research as Research Desk, in the background, and the cited report appears
in the chat when it ends. `/websearch <question>` is the fast search: "search results, not
checked". A report shows each page's own date; a question about the newest or current state
gets a warning when a page is old, undated, or two sources may disagree.

## Set up and use

1. Open **Research** from the main navigation or command palette.
2. Under **Advanced settings: search provider**, enter a reviewed public HTTPS
   SearXNG `/search` address, or (D95, v1.1.20) CJ's own SearXNG on this PC as
   exactly `http://127.0.0.1:<port>/search` (port 1024-65535, never 8765, 8766 or
   11434). That server must enable JSON search results (`json` in
   `search.formats`). Leave the field blank to turn public search off. Any other
   loopback, private-network, tailnet, authenticated, or plain HTTP endpoint is
   refused. The loopback address is used for search only, through its own
   transport (`searxng_local.py`); page reads never go to this PC.
3. Enter a public question and select **Search public web** or **Save a cited
   report**. The latter stores a local report that Universal Search can find.
   The report is a digest of search excerpts. It does not claim independent
   verification, model inference, or conflict assessment from full pages.
4. For scheduled topics, add a watchlist with its exact query and Daily or
   Weekly cadence. New watchlists are **off**. Enable one explicitly after
   reviewing its public query. Quiet hours and offline mode defer runs; failed
   searches back off. Missed intervals do not replay in a burst.

Agents require separate `web_search` and `web_fetch` grants. A `web_fetch`
grant lists permitted domains, can optionally list exact URLs, and (v1.1.20,
D99 row 14) can set `follow_search_results`: then it may read exactly the result
URLs of the agent's own `web_search` in the same run, and follow a redirect only
while it stays on that same host. The grant is rechecked after every redirect. A
run holding private data still reads only exact pre-approved URLs. Web text is
marked untrusted data; after web content enters an agent run, it cannot authorize
a task, approval, account mutation, permission change, or other action tool. The
agent's own new output file and a notice to CJ stay allowed (D99 row 4). Only a
fetched page is a citation; a search hit never is.

Jarvis Chat (v1.1.20) can search and read pages in its tool loop too. After mail
or calendar text enters the conversation, web search is off and only addresses
CJ typed can be read; after web text enters it, no Gmail draft, send preview,
action batch or Calendar proposal can be prepared. Clear the chat to reset.

## Boundaries and limits

Queries are at most 400 characters. The dashboard's search returns at most
eight results and an agent's at most twenty. Requests have a 20-second transport
deadline, a 2 MiB response cap, and at most one retry for selected transient
HTTP responses. Page fetches accept HTML, plain text, Markdown, JSON, XML and
RSS/Atom (never executed), strip active markup, return at most 40,000
characters, and follow at most five revalidated redirects (v1.1.20, D99 rows 3,
15-19). The transport sends no cookies, browser
session, or private credential. It resolves every destination and connects only
to the checked public IP with TLS certificate validation. It never executes
downloaded content or automatically follows a URL suggested by a webpage.

Reports cite each returned URL and label excerpts unverified. CJ should open
the source pages before using a claim in a decision. No outreach, contact
scraping, email, or Calendar mutation is performed by watchlists.

If the provider is unset, offline, or unavailable, Research Desk shows a
specific setup or retry message while saved reports remain available.
