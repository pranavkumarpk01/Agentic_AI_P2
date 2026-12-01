"""util.py  -  tiny print helpers so every lesson's output is easy to read in class."""


def banner(title: str) -> None:
    print("\n" + "=" * 72)
    print(title)
    print("=" * 72)


def step(text: str) -> None:
    print(f"\n--- {text}")
