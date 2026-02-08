import sys
import argparse
from . import data_only

def main():
    parser = argparse.ArgumentParser(description="PyDataOnly: Stateless Verifier")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # Command: verify
    verify_parser = subparsers.add_parser("verify", help="Verify a file's contract (DAG + Safety)")
    verify_parser.add_argument("filepath", help="Path to the configuration file")

    args = parser.parse_args()

    if args.command == "verify":
        try:
            data_only.verify_only(args.filepath)
            print("OK")
            sys.exit(0)
        except Exception as e:
            print(f"VIOLATION: {e}", file=sys.stderr)
            sys.exit(1)

if __name__ == "__main__":
    main()
