"""Fakes for the Step 4 alert tests (not a test module). Nothing here touches the network.

- FakeEmail / FakePush: record every message; answer "sent" or a fixed failure category. They
  have the same call shape as channels.EmailChannel / PushChannel.
- FakeChannels: .email, .push (either may be None).
- FakeSecretBackend: answers Credential Manager reads for the four alert secrets from a dict.
- Marker secrets that the sink tests search for.
"""
from dataclasses import dataclass, field

MARK_PASSWORD = "app-pw-MARKER-q9v2x7"
MARK_TOPIC = "jarvis-topic-MARKER-k3j8h2b6c1"
MARK_EMAIL = "cj-MARKER-addr@example.invalid"
MARK_HC = "https://hc-ping.example.invalid/MARKER-hc-5e1d"
MARK_BACKUP_KEY = "TUFSS0VSLWJhY2t1cC1rZXktMzItYnl0ZXMtbG9uZyE="  # base64 of b"MARKER-backup-key-32-bytes-long!"
SECRETS = {"Jarvis/alert/email": MARK_EMAIL, "Jarvis/alert/gmail_app_password": MARK_PASSWORD,
           "Jarvis/alert/ntfy_topic": MARK_TOPIC, "Jarvis/alert/healthchecks_url": MARK_HC,
           "Jarvis/backup/key": MARK_BACKUP_KEY}


@dataclass
class FakeEmail:
    answer: str = "sent"
    sent: list = field(default_factory=list)

    is_ready: bool = True

    def ready(self):
        return self.is_ready

    def send(self, subject, body, to=None):
        self.sent.append({"subject": subject, "body": body, "to": to})
        return self.answer


@dataclass
class FakePush:
    answer: str = "sent"
    sent: list = field(default_factory=list)
    acks: list = field(default_factory=list)  # messages the phone "posted" to the ack topic
    polled: int = 0

    is_ready: bool = True

    def ready(self):
        return self.is_ready

    def send(self, title, body, priority, tags, ack=None, topic=None):
        self.sent.append({"title": title, "body": body, "priority": priority, "tags": tags, "ack": ack, "topic": topic})
        return self.answer

    def poll_acks(self, since):
        self.polled += 1
        out = [m for m in self.acks if m["id"] > (since or "")]
        return out, (out[-1]["id"] if out else since)


@dataclass
class FakeHeartbeat:
    answer: str = "sent"
    pings: list = field(default_factory=list)
    is_ready: bool = True

    def ready(self):
        return self.is_ready

    def ping(self, status):
        self.pings.append(status)
        return self.answer


def fake_channels():
    return FakeChannels(email=FakeEmail(), push=FakePush(), heartbeat=FakeHeartbeat())


@dataclass
class FakeChannels:
    email: object = None
    push: object = None
    heartbeat: object = None


class FakeSecretBackend:
    """A Credential Manager stand-in: read(target) -> bytes or None."""

    def __init__(self, values=None):
        self.values = dict(SECRETS if values is None else values)
        self.reads = []

    def read(self, target):
        self.reads.append(target)
        v = self.values.get(target)
        return None if v is None else v.encode("utf-8")
