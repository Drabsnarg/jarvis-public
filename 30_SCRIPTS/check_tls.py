"""A107-01: read-only TLS check with the engine's OWN context (jarvis_engine.outbound.client_context).

For each host it looks up every address and makes one TLS handshake per address, certificate and
host-name checks on, then closes. Nothing is sent after the handshake: no login, no request, no
ping. Prints one line per address, "OK" or the reason, and exits 0 only when every one is OK.
CJ runs it through check-tls.ps1. It is not part of the engine and never writes anything.

  python -I -B check_tls.py --code-root C:\\Jarvis\\current\\20_SRC
"""
import argparse
import socket
import ssl
import sys

HOSTS = (("smtp.gmail.com", 465, "alert email"), ("ntfy.sh", 443, "phone push"), ("hc-ping.com", 443, "watchdog"))
TIMEOUT_S = 10


def _issuer(cert):
    return dict(kv for rdn in cert.get("issuer", ()) for kv in rdn).get("commonName", "?")


def check_one(host, port, addr, ctx, connect=socket.create_connection):
    """("OK", issuer) or ("FAILED", reason) for one address."""
    try:
        with connect((addr, port), timeout=TIMEOUT_S) as raw:
            with ctx.wrap_socket(raw, server_hostname=host) as s:
                return "OK", "issuer " + _issuer(s.getpeercert())
    except ssl.SSLCertVerificationError as ex:
        return "FAILED", "certificate_error: %s" % ex.verify_message
    except (socket.timeout, TimeoutError):
        return "FAILED", "timeout"
    except ssl.SSLError as ex:
        return "FAILED", "tls_error: %s" % (ex.reason or type(ex).__name__)
    except OSError as ex:
        return "FAILED", "network_error: %s" % type(ex).__name__


def run(hosts, make_context, out=print, resolve=socket.getaddrinfo, connect=socket.create_connection):
    bad = 0
    for host, port, what in hosts:
        try:
            addrs = sorted({ai[4][0] for ai in resolve(host, port, 0, socket.SOCK_STREAM)})
        except OSError as ex:
            out("FAILED  %-15s (%s) lookup: %s" % (host, what, type(ex).__name__))
            bad += 1
            continue
        for addr in addrs:
            state, why = check_one(host, port, addr, make_context(), connect)
            bad += state != "OK"
            out("%-7s %-15s %-39s %s" % (state, host, addr, why))
    out("Result: %s" % ("every address verified" if not bad else "%d problem(s)" % bad))
    return 0 if not bad else 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--code-root", required=True, help="the 20_SRC folder whose engine context is used")
    a = ap.parse_args(argv)
    sys.path.insert(0, a.code_root)
    from jarvis_engine import outbound
    print("Engine context from %s (%s)" % (
        a.code_root, "ROOT-store trust, A107-01" if hasattr(outbound, "trust_anchors") else "older code: ROOT and CA stores"))
    return run(HOSTS, outbound.client_context)


if __name__ == "__main__":
    sys.exit(main())
