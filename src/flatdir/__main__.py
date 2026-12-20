"""Command-line entrypoint for flatdir: print directory listing as JSON.

Usage: python -m flatdir [OPTIONS] [path]
       python -m flatdir diff FILE.json

Options:
  --url URL, -u URL          Fetch a remote HTML directory listing URL.
  --limit N                  Limit the number of entries returned to N.
  --depth N                  Limit the directory traversal depth to max N.
  --min-depth N              Filter out objects positioned shallower than depth N.
  --output FILE              Write the JSON output to FILE instead of stdout.
  --diff FILE                Compare the current flatdir result with FILE and output only changes.
  --fields FILE              Path to a python file defining custom formatting.
  --exclude field=value      Exclude objects precisely matching boolean parameters.
  --exclude-contains field=v1,v2
                             Exclude objects whose field contains any value.
  --exclude-folder PATH      Exclude a folder name or relative path and its contents.
  --only field=value         Mandate object mapping fields validating correctly.
  --add field=value          Inject static metadata values sequentially across arrays.
  --dict-field KEY[=FILE]    Extract KEY from FILE in each dir (FILE defaults to <dir>.json).
  --include-json [FILE]      Embed the entire FILE payload recursively under KEY in each dir.
  --merge-json [FILE]        Merge FILE JSON object fields into each directory entry.
  --join FILE:REM:LOC        Merge matched external database FILE entries mapping REM back to LOC.
  --match PATTERN            Apply regex validation pattern filters across filename nodes.
  --sort FIELD               Configure topological sequence ordering mapped by parameter.
  --desc                     Invert topological JSON indexing sequentially backwards.
  --tree                     Format the output as a D3.js compatible tree with children arrays.
  --nested                   Build hierarchal topological directory map nodes dynamically.
  --ignore-typical           Omit standard dev environments natively (like .git, .venv).
  --no-defaults              Omit default fields (type, size, mtime) but preserve name.
  --absolute                 Include absolute path in the path field.
  --id                       Inject an auto-incrementing integer sequence post-sorting.
  --with-headers             Envelope the JSON payload mapping runtime stats arrays.
  --with-command-header      Envelope the JSON payload with replay arguments after the location.
  --ics                      Convert an ICS file to flatdir JSON entries.
  --ics-component NAME       ICS component to emit (default: VEVENT). Use ALL for every component.
  --subfolders-whitelist S   Comma-separated folder names kept by the subfolders plugin.
  --subfolders-separator S   Separator for --subfolders-whitelist (default: comma).
  --pattern-id-separator S   Separator used by the pattern_ids plugin (default: hyphen).
  --help, -h                 Show this help menu and exit.
  --version                  Show the installed package version and exit.

path Defaults to the current directory '.'
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import datetime
import shlex
from pathlib import Path
from typing import Sequence

from . import __version__
from .listing import list_entries
from .plugins_loader import load_fields_file
from .compare import compare_entries
from .plugins import options as plugin_options

FilterValue = str | Sequence[str]
FilterRule = tuple[str, FilterValue]


_FLAGS_WITH_VALUES = {
    "--limit",
    "--depth",
    "--min-depth",
    "--add-depth",
    "--output",
    "--diff",
    "--ics-component",
    "--subfolders-whitelist",
    "--subfolders-separator",
    "--pattern-id-separator",
    "--fields",
    "--exclude",
    "--exclude-contains",
    "--exclude-folder",
    "--only",
    "--add",
    "--dict-field",
    "--include-json",
    "--merge-json",
    "--join",
    "--match",
    "--sort",
    "--url",
    "-u",
}


def _has_other_positional(argv: list[str], idx: int) -> bool:
    skip_next = False
    excluded_indexes = {idx, idx + 1}
    for index, arg in enumerate(argv):
        if index in excluded_indexes:
            continue
        if skip_next:
            skip_next = False
            continue
        if arg in _FLAGS_WITH_VALUES:
            skip_next = True
            continue
        if not arg.startswith("-"):
            return True
    return False


def _parse_filter_values(value: str, keep_empty: bool = False, allow_brackets: bool = True) -> list[str]:
    if value == "":
        return [""] if keep_empty else []
    if allow_brackets and value.startswith("[") and value.endswith("]"):
        try:
            values = [str(v) for v in json.loads(value)]
        except json.JSONDecodeError:
            values = [v.strip().strip("'\"") for v in value[1:-1].split(",")]
        return values if keep_empty else [v for v in values if v]
    values = [v.strip() for v in value.split(",")]
    return values if keep_empty else [v for v in values if v]


class _FlatdirArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise ValueError(message)

    def exit(self, status: int = 0, message: str | None = None) -> None:
        if status:
            raise ValueError(message or "")
        raise SystemExit(status)


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = _FlatdirArgumentParser(
        prog="flatdir",
        add_help=False,
        allow_abbrev=False,
    )
    parser.add_argument("positionals", nargs="*")
    parser.add_argument("--help", "-h", action="store_true")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--url", "-u")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--depth", type=int)
    parser.add_argument("--min-depth", type=int, dest="min_depth")
    parser.add_argument("--add-depth", type=int, dest="add_depth")
    parser.add_argument("--output")
    parser.add_argument("--diff", dest="compare_json_path")
    parser.add_argument("--ics", action="store_true", dest="ics_mode")
    parser.add_argument("--ics-component", default="VEVENT")
    parser.add_argument("--subfolders-whitelist")
    parser.add_argument("--subfolders-separator", default=",")
    parser.add_argument("--pattern-id-separator", default="-")
    parser.add_argument("--fields", action="append", default=[])
    parser.add_argument("--exclude", action="append", default=[])
    parser.add_argument("--exclude-contains", action="append", default=[])
    parser.add_argument("--exclude-folder", action="append", default=[])
    parser.add_argument("--only", action="append", default=[])
    parser.add_argument("--add", action="append", default=[])
    parser.add_argument("--dict-field", action="append", default=[])
    parser.add_argument("--join", action="append", default=[])
    parser.add_argument("--match")
    parser.add_argument("--sort", dest="sort_by")
    parser.add_argument("--desc", action="store_true", dest="sort_desc")
    parser.add_argument("--tree", action="store_true")
    parser.add_argument("--nested", action="store_true")
    parser.add_argument("--ignore-typical", action="store_true", dest="ignore_typical")
    parser.add_argument("--no-defaults", action="store_true", dest="no_defaults")
    parser.add_argument("--absolute", action="store_true")
    parser.add_argument("--id", action="store_true", dest="auto_id")
    parser.add_argument("--with-headers", action="store_true", dest="with_headers")
    parser.add_argument("--with-command-header", action="store_true", dest="with_command_header")
    return parser


def _format_parse_error(message: str) -> str:
    message = message.strip()
    if message.startswith("unrecognized arguments: "):
        unknown = message.removeprefix("unrecognized arguments: ")
        if " " not in unknown:
            return f"unrecognized argument: {unknown}"
    required_messages = {
        "--limit": "requires a valid integer argument",
        "--depth": "requires a valid integer argument",
        "--min-depth": "requires a valid integer argument",
        "--add-depth": "requires a valid integer argument",
        "--output": "requires a file path argument",
        "--diff": "requires a file path argument",
        "--ics-component": "requires a value",
        "--subfolders-whitelist": "requires a value",
        "--subfolders-separator": "requires a value",
        "--pattern-id-separator": "requires a value",
        "--fields": "requires a file path argument",
        "--exclude": "requires a field=value argument",
        "--exclude-contains": "requires a field=value argument",
        "--exclude-folder": "requires a folder name or path",
        "--only": "requires a field=value argument",
        "--add": "requires a field=value argument",
        "--dict-field": "requires a KEY[=FILE] argument",
        "--join": "requires a FILE:REMOTE_KEY[:LOCAL_KEY] argument",
        "--match": "requires a PATTERN argument",
        "--sort": "requires a FIELD argument",
        "--url": "requires a URL argument",
        "-u": "requires a URL argument",
    }
    for flag, text in required_messages.items():
        if message.startswith(f"argument {flag}: expected one argument"):
            return f"{flag} {text}"
        if message.startswith(f"argument {flag}: invalid int value"):
            return f"{flag} {text}"
    if message.startswith("argument --url/-u: expected one argument"):
        return "--url requires a URL argument"
    return message


def _extract_include_jsons(argv: list[str]) -> tuple[list[str], list[tuple[str | None, str | None]]]:
    """Preserve legacy optional-value parsing for --include-json and --merge-json."""
    include_jsons: list[tuple[str | None, str | None]] = []
    while "--include-json" in argv or "--merge-json" in argv:
        include_idx = argv.index("--include-json") if "--include-json" in argv else len(argv)
        merge_idx = argv.index("--merge-json") if "--merge-json" in argv else len(argv)
        idx = min(include_idx, merge_idx)
        merge = argv[idx] == "--merge-json"

        has_value = False
        raw = ""
        if idx + 1 < len(argv):
            next_arg = argv[idx + 1]
            if not next_arg.startswith("-") and (_has_other_positional(argv, idx) or "=" in next_arg):
                has_value = True
                raw = next_arg

        if has_value:
            argv = argv[:idx] + argv[idx + 2 :]
            if merge:
                _, has_separator, filename = raw.partition("=")
                include_jsons.append((None, filename if has_separator else raw))
            elif "=" in raw:
                key, _, filename = raw.partition("=")
                include_jsons.append((key, filename))
            else:
                include_jsons.append((raw, None))
        else:
            argv = argv[:idx] + argv[idx + 1 :]
            include_jsons.append((None if merge else "include", None))
    return argv, include_jsons


def _parse_filter_rules(raw_rules: Sequence[str], option: str, *, contains: bool = False) -> list[FilterRule]:
    rules: list[FilterRule] = []
    for raw in raw_rules:
        if "=" not in raw:
            raise ValueError(f"{option} requires field=value format")
        field_name, _, value = raw.partition("=")
        rules.append((field_name, _parse_filter_values(value, keep_empty=not contains, allow_brackets=not contains)))
    return rules


def _parse_only_rules(raw_rules: Sequence[str]) -> list[tuple[str, str | None]]:
    only: list[tuple[str, str | None]] = []
    for raw in raw_rules:
        if "=" in raw:
            field_name, _, value = raw.partition("=")
            if value.startswith("[") and value.endswith("]"):
                try:
                    only.extend((field_name, str(v)) for v in json.loads(value))
                    continue
                except json.JSONDecodeError:
                    only.extend((field_name, v.strip().strip("'\"")) for v in value[1:-1].split(",") if v.strip())
                    continue
            only.append((field_name, value))
        else:
            only.append((raw, None))
    return only


def _parse_add_fields(raw_fields: Sequence[str]) -> dict[str, object]:
    add_fields: dict[str, object] = {}
    for raw in raw_fields:
        if "=" not in raw:
            raise ValueError("--add requires field=value format")
        field_name, _, value = raw.partition("=")
        add_fields[field_name] = _parse_value(value)
    return add_fields


def _parse_dict_fields(raw_fields: Sequence[str]) -> list[tuple[str, str | None]]:
    dict_fields: list[tuple[str, str | None]] = []
    for raw in raw_fields:
        if "=" in raw:
            key, _, filename = raw.partition("=")
            dict_fields.append((key, filename))
        else:
            dict_fields.append((raw, None))
    return dict_fields


def _parse_joins(raw_joins: Sequence[str]) -> list[tuple[str, str, str]]:
    joins: list[tuple[str, str, str]] = []
    for raw in raw_joins:
        parts = raw.split(":")
        if len(parts) == 2:
            filename, remote_key = parts
            joins.append((filename, remote_key, "name"))
        elif len(parts) == 3:
            filename, remote_key, local_key = parts
            joins.append((filename, remote_key, local_key))
        else:
            raise ValueError("--join requires FILE:REMOTE_KEY[:LOCAL_KEY] format")
    return joins


def _load_fields(paths: Sequence[str]) -> dict[str, object] | None:
    fields = None
    for fields_path in paths:
        loaded_fields = load_fields_file(fields_path)
        if fields is None:
            fields = {}
        fields.update(loaded_fields)
    return fields


def _generation_command(argv: Sequence[str]) -> str:
    """Return replay arguments after the target location, without output redirection."""
    replay_args: list[str] = []
    skip_next = False
    for arg in argv:
        if skip_next:
            skip_next = False
            continue
        if arg == "--output":
            skip_next = True
            continue
        if arg.startswith("--output="):
            continue
        replay_args.append(arg)

    skip_next = False
    for index, arg in enumerate(replay_args):
        if skip_next:
            skip_next = False
            continue
        if arg in _FLAGS_WITH_VALUES:
            skip_next = True
            continue
        if arg.startswith("-"):
            continue
        return shlex.join(replay_args[index + 1 :])
    return shlex.join(replay_args)


def main(argv: list[str] | None = None) -> int:
    start_time = time.time()
    argv = list(argv if argv is not None else sys.argv[1:])

    original_argv = list(argv)
    argv, include_jsons = _extract_include_jsons(argv)

    try:
        args = _build_arg_parser().parse_args(argv)
    except ValueError as exc:
        print(f"error: {_format_parse_error(str(exc))}", file=sys.stderr)
        return 1

    if args.help:
        print(__doc__)
        return 0

    diff_json_path: str | None = None
    positionals = list(args.positionals)
    if "diff" in positionals:
        idx = positionals.index("diff")
        if idx + 1 < len(positionals):
            diff_json_path = positionals[idx + 1]
            positionals = positionals[:idx] + positionals[idx + 2 :]
        else:
            print("error: diff requires a JSON file argument", file=sys.stderr)
            return 1

    compare_json_path = args.compare_json_path
    if compare_json_path is not None and diff_json_path is not None:
        print("error: use either --diff FILE or diff FILE.json, not both", file=sys.stderr)
        return 1

    try:
        fields = _load_fields(args.fields)
        exclude = _parse_filter_rules(args.exclude, "--exclude")
        exclude_contains = _parse_filter_rules(args.exclude_contains, "--exclude-contains", contains=True)
        only = _parse_only_rules(args.only)
        add_fields = _parse_add_fields(args.add)
        dict_fields = _parse_dict_fields(args.dict_field)
        joins = _parse_joins(args.join)
    except (FileNotFoundError, ImportError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if len(positionals) > 1:
        print("error: too many positional arguments", file=sys.stderr)
        return 1

    url = args.url
    if url is not None and positionals:
        print("error: use either --url URL or a local path, not both", file=sys.stderr)
        return 1

    path = Path(positionals[0]) if positionals else Path(".")
    ics_mode = args.ics_mode
    if url is None and path.is_file() and path.suffix.lower() in {".ics", ".ical"}:
        ics_mode = True

    if url is not None and (
        ics_mode
        or fields
        or dict_fields
        or include_jsons
        or joins
        or args.absolute
    ):
        print(
            "error: --url cannot be combined with local path options: "
            "--ics, --fields, --dict-field, --include-json, --merge-json, --join, --absolute",
            file=sys.stderr,
        )
        return 1

    if url is None and not path.exists():
        print(f"path does not exist: {path}", file=sys.stderr)
        return 2

    if url is not None:
        pass
    elif ics_mode:
        if not path.is_file():
            print(f"path is not an ICS file: {path}", file=sys.stderr)
            return 2
    elif not path.is_dir():
        print(f"path is not a directory: {path}", file=sys.stderr)
        return 2

    limit = args.limit
    depth = args.depth
    min_depth = args.min_depth
    add_depth = args.add_depth
    output = args.output
    ics_component = args.ics_component
    subfolders_whitelist = args.subfolders_whitelist
    subfolders_separator = args.subfolders_separator
    pattern_id_separator = args.pattern_id_separator
    exclude_folders = args.exclude_folder
    match = args.match
    sort_by = args.sort_by
    sort_desc = args.sort_desc
    tree = args.tree
    nested = args.nested
    ignore_typical = args.ignore_typical
    no_defaults = args.no_defaults
    absolute = args.absolute
    auto_id = args.auto_id
    with_headers = args.with_headers or args.with_command_header

    if no_defaults and (fields is None or "name" not in fields):
        from .plugins import defaults as _defaults
        if fields is None:
            fields = {}
        fields["name"] = _defaults.name

    if (tree or nested):
        from .plugins import defaults as _defaults
        if fields is None:
            fields = {}
        if "path" not in fields:
            fields["path"] = _defaults.path
        if "name" not in fields:
            fields["name"] = _defaults.name

    plugin_options.set_options(
        subfolders_whitelist=subfolders_whitelist,
        subfolders_separator=subfolders_separator,
        pattern_id_separator=pattern_id_separator,
    )

    # generate the actual list of entries to be returned as JSON
    if url is not None:
        from .url_listing import UrlListingError, list_url_entries

        try:
            entries = list_url_entries(
                url,
                limit=limit,
                depth=depth,
                min_depth=min_depth,
                add_depth=add_depth,
                exclude=exclude or None,
                exclude_contains=exclude_contains or None,
                only=only or None,
                add_fields=add_fields or None,
                match=match,
                sort_by=sort_by,
                sort_desc=sort_desc,
                ignore_typical=ignore_typical,
                use_defaults=not no_defaults,
                exclude_folders=exclude_folders or None,
            )
        except UrlListingError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
    elif ics_mode:
        from .ics import list_ics_entries

        entries = list_ics_entries(path, component=ics_component)
        if add_fields and add_depth is None:
            for entry in entries:
                entry.update(add_fields)
        entries = _filter_json_entries(entries, exclude or None, exclude_contains or None, only or None)
        if sort_by:
            entries.sort(key=lambda entry: _json_sort_value(entry.get(sort_by)), reverse=sort_desc)
        if limit is not None and limit >= 0:
            entries = entries[:limit]
    else:
        entries = list_entries(
            path,
            limit=limit,
            depth=depth,
            min_depth=min_depth,
            add_depth=add_depth,
            fields=fields,
            exclude=exclude or None,
            exclude_contains=exclude_contains or None,
            only=only or None,
            add_fields=add_fields or None,
            dict_fields=dict_fields or None,
            include_jsons=include_jsons or None,
            joins=joins or None,
            match=match,
            sort_by=sort_by,
            sort_desc=sort_desc,
            ignore_typical=ignore_typical,
            use_defaults=not no_defaults,
            absolute=absolute,
            exclude_folders=exclude_folders or None,
        )

    if auto_id:
        for index, entry in enumerate(entries, start=1):
            entry["id"] = index

    if compare_json_path:
        try:
            previous_entries = _load_flatdir_entries_for_diff(compare_json_path)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        out_data = compare_entries(previous_entries, entries)
    else:
        out_data = entries

    if compare_json_path is None:
        if tree:
            out_data = _build_tree(entries, _root_output_name(url) if url is not None else path.name)
        elif nested:
            out_data = _build_nested(entries)

    if with_headers and compare_json_path is None:
        headers = {
            "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "execution_time_seconds": round(time.time() - start_time, 4),
            "location": url if url is not None else str(path),
            "command": _generation_command(original_argv),
            "entries_count": len(entries)
        }
        out_data = {
            "headers": headers,
            "entries": out_data
        }

    if diff_json_path:
        try:
            with open(diff_json_path, "r", encoding="utf-8") as f:
                old_data = json.load(f)
        except Exception as e:
            print(f"error reading JSON file for diff: {e}", file=sys.stderr)
            return 1
            
        if not isinstance(old_data, dict) or "headers" not in old_data or "entries" not in old_data:
            print("error: diff source JSON must have 'headers' and 'entries' (use --with-headers)", file=sys.stderr)
            return 1
            
        command_str = old_data["headers"].get("command", "")
        if not isinstance(command_str, str):
            print("error: diff source headers must contain valid flatdir arguments", file=sys.stderr)
            return 1
            
        # Extract arguments from the stored command to run the current state.
        # New headers store only args after the location; old headers stored
        # the full "python -m flatdir ..." command, so keep accepting both.
        split_command = shlex.split(command_str)
        if split_command[:3] == ["python", "-m", "flatdir"]:
            cmd_argv = split_command[3:]
        else:
            location = old_data["headers"].get("location", ".")
            cmd_argv = [str(location), *split_command]
        
        # Run the command recursively to get fresh state (not using 'entries' from above
        # because the current execution flags might differ from the original command in the JSON)
        import io
        from contextlib import redirect_stdout
        
        capture = io.StringIO()
        with redirect_stdout(capture):
            try:
                main(cmd_argv)
            except SystemExit:
                pass
        
        try:
            new_data = json.loads(capture.getvalue())
        except Exception as e:
            print(f"error parsing current state output: {e}", file=sys.stderr)
            return 1
            
        new_entries = new_data["entries"] if isinstance(new_data, dict) and "entries" in new_data else new_data
        if not isinstance(new_entries, list):
            print("error: comparison command did not return a list of entries", file=sys.stderr)
            return 1
            
        out_data = compare_entries(old_data["entries"], new_entries)

    # write JSON to output file or stdout
    if output is not None:
        with open(output, "w", encoding="utf-8") as f:
            json.dump(out_data, f, ensure_ascii=False, indent=4)
            f.write("\n")
    else:
        json.dump(out_data, sys.stdout, ensure_ascii=False, indent=4)
        _ = sys.stdout.write("\n")
    return 0


def _filter_json_entries(
    entries: list[dict[str, object]],
    exclude: Sequence[FilterRule] | None,
    exclude_contains: Sequence[FilterRule] | None,
    only: list[tuple[str, str | None]] | None,
) -> list[dict[str, object]]:
    return [
        entry
        for entry in entries
        if (
            not _json_entry_excluded(entry, exclude)
            and not _json_entry_excluded_contains(entry, exclude_contains)
            and _json_entry_included(entry, only)
        )
    ]


def _json_entry_excluded(entry: dict[str, object], exclude: Sequence[FilterRule] | None) -> bool:
    if not exclude:
        return False
    return any(
        _json_value_matches(entry.get(field_name), value)
        for field_name, values in exclude
        for value in _filter_value_strings(values)
    )


def _json_entry_excluded_contains(entry: dict[str, object], exclude_contains: Sequence[FilterRule] | None) -> bool:
    if not exclude_contains:
        return False
    return any(
        _json_value_contains(entry.get(field_name), value)
        for field_name, values in exclude_contains
        for value in _filter_value_strings(values)
    )


def _json_entry_included(entry: dict[str, object], only: list[tuple[str, str | None]] | None) -> bool:
    if not only:
        return True
    for field_name, value in only:
        if field_name not in entry:
            return False
        if value is not None and not _json_value_matches(entry.get(field_name), value):
            return False
    return True


def _json_value_matches(entry_value: object, value: str) -> bool:
    if isinstance(entry_value, list):
        return any(_json_value_matches(item, value) for item in entry_value)
    if isinstance(entry_value, dict):
        if "value" in entry_value:
            return str(entry_value["value"]) == value
        return False
    return str(entry_value if entry_value is not None else "") == value


def _json_value_contains(entry_value: object, value: str) -> bool:
    needle = value.casefold()
    if isinstance(entry_value, list):
        return any(_json_value_contains(item, value) for item in entry_value)
    if isinstance(entry_value, dict):
        if "value" in entry_value:
            return needle in str(entry_value["value"]).casefold()
        return False
    return needle in str(entry_value if entry_value is not None else "").casefold()


def _filter_value_strings(value: FilterValue) -> tuple[str, ...]:
    if isinstance(value, str):
        return (value,)
    return tuple(str(v) for v in value)


def _json_sort_value(value: object) -> tuple[int, object]:
    if value is None:
        return (0, "")
    if isinstance(value, dict) and "value" in value:
        value = value["value"]
    if isinstance(value, (int, float)):
        return (1, value)
    return (2, str(value).lower())


def _root_output_name(url: str | None) -> str:
    if url is None:
        return "."
    import urllib.parse

    parsed = urllib.parse.urlparse(url)
    path_name = Path(parsed.path.rstrip("/")).name
    return path_name or parsed.netloc or url


def _load_flatdir_entries_for_diff(json_path: str) -> list[dict[str, object]]:
    try:
        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as exc:
        raise ValueError(f"error reading diff source JSON: {exc}") from exc

    if isinstance(data, list):
        if all(isinstance(entry, dict) for entry in data):
            return data
        raise ValueError("diff source JSON list must contain only object entries")

    if isinstance(data, dict) and "entries" in data:
        entries = data["entries"]
        if isinstance(entries, list) and all(isinstance(entry, dict) for entry in entries):
            return entries
        raise ValueError("diff source JSON object must contain a list of object entries under 'entries'")

    raise ValueError("diff source JSON must be a flatdir list or an object containing an 'entries' list")


def _build_nested(entries: list[dict[str, object]]) -> dict[str, object]:
    """Convert a flat list of entries into a nested dictionary based on 'name' and 'path'."""
    nested_dict: dict[str, object] = {}
    for entry in entries:
        name_val = entry.get("name")
        path_val = entry.get("path")
        if not isinstance(name_val, str) or not isinstance(path_val, str):
            continue
            
        if path_val == ".":
            parts = (name_val,)
        else:
            parts = Path(path_val).parts + (name_val,)
            
        current: dict[str, object] = nested_dict
        for part in parts[:-1]:
            if part not in current:
                current[part] = {}
            elif not isinstance(current[part], dict):
                current[part] = {}
            current = current[part] # type: ignore
            
        last_part = parts[-1]
        entry_data = {k: v for k, v in entry.items() if k != "name" and k != "path"}
        
        if last_part not in current:
            current[last_part] = entry_data
        else:
            existing = current[last_part]
            if isinstance(existing, dict):
                existing.update(entry_data)
            else:
                current[last_part] = entry_data
                
    return nested_dict


def _build_tree(entries: list[dict[str, object]], root_name: str) -> dict[str, object]:
    """Convert a flat list of entries into a D3.js compliant tree dictionary with 'children'."""
    # Build out recursive hierarchy nodes tracking children arrays
    tree_root: dict[str, object] = {"name": root_name}
    
    for entry in entries:
        path_val = entry.get("path")
        name_val = entry.get("name")
        if not isinstance(path_val, str) or not isinstance(name_val, str):
            continue
            
        parts = Path(path_val).parts
        if not parts or parts[0] == ".":
            # If path represents root directory object itself
            if not parts or (len(parts) == 1 and parts[0] == "."):
                parts = ()
                
        # Traverse and construct missing hierarchy based on the relative path
        current_node = tree_root
        for part in parts:
            if part == ".":
                continue
                
            # Look for existing child
            if "children" not in current_node:
                current_node["children"] = []
            assert isinstance(current_node["children"], list)
            
            found = False
            for child in current_node["children"]:
                if child.get("name") == part:
                    current_node = child
                    found = True
                    break
            
            # Create intermediary branch if needed
            if not found:
                new_node: dict[str, object] = {"name": part}
                current_node["children"].append(new_node)
                current_node = new_node
                
        # If the entry IS the root directory itself, apply properties to root
        if not parts and name_val == root_name:
            for k, v in entry.items():
                if k not in ["name", "path"]:
                    tree_root[k] = v
            continue

        # Find if the target node (name_val) is already structurally appended
        if "children" not in current_node:
            current_node["children"] = []
        assert isinstance(current_node["children"], list)
        
        target_node = None
        for child in current_node["children"]:
            if child.get("name") == name_val:
                target_node = child
                break
                
        if target_node is None:
            target_node = {"name": name_val}
            current_node["children"].append(target_node)
            
        # Bind payload data (except 'path')
        for k, v in entry.items():
            if k == "path" or k == "name":
                continue
            target_node[k] = v
                
    # Remove empty children blocks if any leaves happen to spawn them without validation
    def _prune_empty_children(node: dict[str, object]):
        if "children" in node:
            assert isinstance(node["children"], list)
            if not node["children"]:
                del node["children"]
            else:
                for child in node["children"]:
                    _prune_empty_children(child)
                    
    _prune_empty_children(tree_root)
    return tree_root


def _parse_value(value: str) -> object:
    """Parse string value into correct python type (bool, int, float, str)."""
    if value.lower() == "true":
        return True
    if value.lower() == "false":
        return False
    if value.lower() == "null":
        return None
    try:
        if "." in value:
            return float(value)
        return int(value)
    except ValueError:
        return value


if __name__ == "__main__":
    raise SystemExit(main())
