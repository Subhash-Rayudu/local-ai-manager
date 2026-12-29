"""Command-line entry point for Local AI Manager."""

import argparse
import sys
from pathlib import Path

from . import __version__
from .config import DEFAULT_CONFIG_PATH, load_config
from .continue_config import write_continue_config
from . import evaluation
from .errors import LocalAIError
from . import manager


def build_parser():
    parser = argparse.ArgumentParser(
        prog="local-ai",
        description="Manage the private local llama.cpp setup.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--config", type=Path, help="use an alternate JSON configuration file")
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("status", "start", "stop", "restart", "models", "profiles", "unload", "apply", "open", "config", "doctor"):
        commands.add_parser(command)
    use_parser = commands.add_parser("use", help="load one local model profile")
    test_parser = commands.add_parser("test", help="run a quick local inference test")
    ask_parser = commands.add_parser("ask", help="send a one-off prompt to a local profile")
    logs_parser = commands.add_parser("logs", help="view local service logs")
    logs_parser.add_argument("-f", "--follow", action="store_true")
    continue_parser = commands.add_parser(
        "sync-continue", help="sync every local profile to Continue's model and task choices"
    )
    continue_parser.add_argument("--output", type=Path, help="override Continue config path")
    eval_parser = commands.add_parser("eval", help="benchmark local models against an eval suite")
    eval_parser.add_argument("--matrix", type=Path, help="candidate model/config matrix JSON")
    eval_parser.add_argument("--suite", type=Path, help="evaluation task suite JSON")
    eval_parser.add_argument("--output", type=Path, help="report path; defaults to a private timestamped file")
    eval_parser.add_argument("--candidate", action="append", help="candidate id to run; may be repeated")
    eval_parser.add_argument("--case", action="append", help="case id to run; may be repeated")
    eval_parser.add_argument("--repeat", type=int, default=1, help="runs per candidate/case (default: 1)")
    eval_parser.add_argument("--rate", action="store_true", help="collect human quality ratings interactively")
    return parser, use_parser, test_parser, ask_parser, logs_parser, continue_parser, eval_parser


def main(argv=None):
    parser, use_parser, test_parser, ask_parser, _, _, _ = build_parser()
    use_parser.add_argument("profile")
    test_parser.add_argument("profile", nargs="?", default="qwen-general")
    ask_parser.add_argument("profile")
    ask_parser.add_argument("prompt", nargs="+")
    args = parser.parse_args(argv)
    try:
        if args.command == "config":
            manager.edit_config(args.config or DEFAULT_CONFIG_PATH)
            return 0
        if args.command == "stop":
            manager.stop_service()
            return 0
        if args.command == "logs":
            manager.show_logs(args.follow)
            return 0

        config = load_config(args.config)
        if args.command == "status":
            manager.status(config)
        elif args.command == "start":
            manager.start_service(config)
        elif args.command == "restart":
            manager.restart_service(config)
        elif args.command == "models":
            manager.print_models(config)
        elif args.command == "profiles":
            print("\n".join(config["profiles"]))
        elif args.command == "use":
            manager.load_profile(config, args.profile)
        elif args.command == "unload":
            manager.unload_model(config)
        elif args.command == "apply":
            manager.apply_config(config)
        elif args.command == "open":
            manager.open_chat(config)
        elif args.command == "test":
            if args.profile not in config["profiles"]:
                raise LocalAIError(f"Unknown profile {args.profile!r}.")
            manager.quick_test(config, args.profile)
        elif args.command == "ask":
            if args.profile not in config["profiles"]:
                raise LocalAIError(f"Unknown profile {args.profile!r}.")
            manager.ask(config, args.profile, " ".join(args.prompt))
        elif args.command == "doctor":
            manager.doctor(config)
        elif args.command == "sync-continue":
            destination, backup = write_continue_config(config, args.output)
            print(f"Generated Continue config: {destination}")
            if backup is not None:
                print(f"Previous config preserved at: {backup}")
            print("Reload VS Code to use the updated model/task choices.")
        elif args.command == "eval":
            evaluation.run_evaluation(
                config,
                matrix_path=args.matrix,
                suite_path=args.suite,
                output_path=args.output,
                candidate_ids=args.candidate,
                case_ids=args.case,
                repeat=args.repeat,
                rate=args.rate,
            )
        return 0
    except LocalAIError as error:
        print(f"local-ai: error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nStopped.", file=sys.stderr)
        return 130
