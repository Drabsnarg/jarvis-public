from core.io.input import get_input
from core.io.output import send_output
from core.memory import log_event
from core.router import route

_STOP_WORDS = {"exit", "quit"}


def main() -> None:
    send_output("Jarvis online.")
    while True:
        try:
            text = get_input()
        except EOFError:
            send_output("Goodbye.")
            break
        if text.strip().lower() in _STOP_WORDS:
            send_output("Goodbye.")
            break
        log_event("input", text)
        result = route(text)
        send_output(result.response)


if __name__ == "__main__":
    main()
