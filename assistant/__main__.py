"""Command line: answer one message, or chat interactively.

python -m assistant "Сколько стоит подключение?"
python -m assistant --chat
python -m assistant --llm http://127.0.0.1:8090/v1/chat/completions "..."
"""

import argparse

from .llm import LlamaCppClassifier
from .service import Assistant


def main():
    parser = argparse.ArgumentParser(
        prog="assistant", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("message", nargs="?", help="customer message")
    parser.add_argument("--chat", action="store_true", help="interactive mode")
    parser.add_argument("--llm", metavar="URL", help="use a llama.cpp server as the primary classifier")
    args = parser.parse_args()
    assistant = Assistant(primary=LlamaCppClassifier(args.llm) if args.llm else None)

    def show(text):
        reply = assistant.handle(text)
        ref = f" case_ref={reply.case_ref}" if reply.case_ref else ""
        note = f"  [{reply.source}: {reply.error}]" if reply.error else ""
        print(f"[{reply.intent}{ref}] {reply.text}{note}")

    if args.chat:
        while line := input("> ").strip():
            show(line)
    elif args.message is not None:
        show(args.message)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
