# TODO: swap get_input() for STT — voice layer may need to run on Windows side, not WSL

def get_input(prompt: str = "> ") -> str:
    return input(prompt)
