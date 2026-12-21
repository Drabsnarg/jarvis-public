"""The one production composition point (audit S2-5): the only place the real HTTPS transport and
the real `claude` runner are wired into an Engine.

Nothing else in the engine has a default real transport or runner, so a caller that forgets to inject
one gets InjectionRequired, never the network. No test imports this module (test_engine_injection.py
checks that by reading the test files). Building an Engine here does not call anything: with the
shipped config every provider is disabled with cap 0, and spending stays at $0 (D25).
"""
from . import backup, channels, claude_cli, keystore, openai_compat
from .wrapper import Engine


def backup_wiring(reg):
    """D30: the real backup key reader (Credential Manager) and the pinned cipher tool run through
    the fixed launcher. Building it reads and runs nothing."""
    return backup.Wiring(key=keystore.BackupKey().read, crypt=backup.tool_crypt(reg))


def local_transport(store):
    """D34: the real loopback transport for the local Ollama lane, refusing every call while CJ's
    local switch is off (read from the DB at each call). Building it calls nothing."""
    from . import local, ollama

    def transport(url, headers, body, timeout, stream=False):
        with store.connect() as conn:
            if not local.on(conn):
                raise openai_compat.ProviderError("network_error")
        return ollama.loopback_transport(url, headers, body, timeout, stream=stream)
    return transport


def local_embedder(store):
    """v1.1.38 (D155): the meaning-search hook for memory_facts: embed(model, texts) -> vectors from this PC's Ollama
    (/api/embed, loopback only), refusing while CJ's local switch is off (read at each call). Nothing wires it: meaning
    search stays off until CJ chooses an embedding-capable model. Building it calls nothing."""
    from . import local, ollama

    def embed(model, texts):
        with store.connect() as conn:
            if not local.on(conn):
                raise openai_compat.ProviderError("network_error")
        return ollama.LocalApi().embed(model, texts)
    return embed


def local_model_lister(cfg, store):
    """D38: the real installed-model list (GET http://127.0.0.1:11434/api/tags), refusing while CJ's
    local switch is off (read at each call). Building it calls nothing."""
    from . import local, ollama
    base = next((p.base_url for p in cfg.providers.values() if p.kind == "local"), None)

    def lister():
        if base is None:
            raise openai_compat.ProviderError("network_error")
        with store.connect() as conn:
            if not local.on(conn):
                raise openai_compat.ProviderError("network_error")
        return ollama.list_models_with_digests(base, ollama.loopback_get)  # v1.1.23 (D122): {name: digest}
    return lister


def hosted_transport():
    """The ONE real hosted-provider HTTPS transport (model calls and the providers page's Test
    Connection). Building or returning it calls nothing."""
    return openai_compat.urllib_transport


def real_engine(cfg, store, pause_switch, keystore, environ=None):
    """An Engine with the real urllib transport, subprocess runner and (D34) the local transport.
    CJ's runtime provider registry (AI Brains & Providers) joins role-named calls through the
    same transport; building this calls nothing."""
    from . import brain_providers
    transport = hosted_transport()

    def runtime(conn, role, cls):
        return brain_providers.candidates(conn, role, cls, transport=transport)
    return Engine(cfg, store, pause_switch, keystore, transport=transport,
                  runner=claude_cli.subprocess_runner, environ=environ, local_transport=local_transport(store),
                  runtime=runtime)


def alert_channels(cfg):
    """Step 4: the real email (Gmail SMTP over TLS), push (ntfy) and heartbeat (Healthchecks)
    channels, reading CJ's secrets from Credential Manager at each send. Building them sends
    nothing."""
    secrets = keystore.AlertSecrets()
    return channels.Channels(email=channels.EmailChannel(secrets, cfg.alerts, transport=channels.smtp_transport),
                             push=channels.PushChannel(secrets, cfg.alerts, transport=channels.http_transport),
                             heartbeat=channels.HeartbeatChannel(secrets, transport=channels.http_transport))


def gmail_access(home, allowed_base, resolver):
    """The real Gmail workflow access for Chat and granted agents: Credential Manager vault and
    the fixed-origin Google transport, composed per connected account at use time. Building it
    reads and calls nothing."""
    from .gmail_workflows import GmailAccess
    return GmailAccess(home, allowed_base, resolver)


def calendar_access(home, allowed_base, resolver):
    """The real Google Calendar access for Chat and the dashboard: the same Credential Manager
    vault and fixed-origin Google transport, per connected account at use time. Building it
    reads and calls nothing."""
    from .google_calendar import CalendarAccess
    return CalendarAccess(home, allowed_base, resolver)


def public_fetch():
    """D49: the real transport for an agent's fetch_public_url grant (public_fetch.py: https GET,
    public addresses only, the D31 pool). Building it fetches nothing."""
    from . import public_fetch as pf
    return pf.transport


def label_reader():
    """D49: the volume label of a drive root ("T:\\" -> "AITOOLS"), read-only, for read_folders."""
    from . import dataroot
    vols = dataroot.WindowsVolumes()

    def label_of(root):
        info = vols._info(root)
        return info[0] if info else None
    return label_of


class NotEnabled(RuntimeError):
    """A real outside connection that Step 5 deliberately does not wire (STEP5_DESIGN section 11)."""


def prospecting_search(conn=None):
    """Step 5: the real web search for the site-finder. NOT ENABLED: no search source is chosen yet
    (Needs CJ decision). Nothing calls this; the shipped registry runs the finder with --source none."""
    from . import pilot
    if conn is None:raise NotEnabled('Configure a reviewed pilot endpoint in the app first')
    return pilot.Source(conn)


def site_fetch():
    """Step 5: the real page fetch for scoring a site. NOT ENABLED in this round (no real web request)."""
    raise NotEnabled("fetching real web pages is not enabled (Step 5)")


def calendar_connector():
    """D33 part 8: the real Google Calendar read-only transport. NOT ENABLED: no OAuth is set up and no
    script performs it in this round (Needs CJ decision). Nothing calls this."""
    raise NotEnabled("the calendar connector is not set up (D33 part 8, Needs CJ decision)")


def mail_connector():
    """D33 part 8: the real Gmail read-only (metadata) transport. NOT ENABLED: no OAuth is set up."""
    raise NotEnabled("the email connector is not set up (D33 part 8, Needs CJ decision)")


def screenshot_renderer():
    """Step 5: a real screenshot renderer for the sample-maker (for example Edge headless, run only
    through the registry launcher). NOT ENABLED: no browser is ever launched in this round (Needs CJ
    decision). The shipped registry runs the sample-maker with --renderer none."""
    raise NotEnabled("no screenshot renderer is chosen yet (Step 5, Needs CJ decision)")
