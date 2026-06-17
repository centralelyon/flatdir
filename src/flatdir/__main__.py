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
  --ics                      Convert an ICS file to flatdir JSON entries.
  --ics-component NAME       ICS component to emit (default: VEVENT). Use ALL for every component.
  --subfolders-whitelist S   Comma-separated folder names kept by the subfolders plugin.
  --subfolders-separator S   Separator for --subfolders-whitelist (default: comma).
  --pattern-id-separator S   Separator used by the pattern_ids plugin (default: hyphen).
  --help, -h                 Show this help menu and exit.

path Defaults to the current directory '.'
"""

from __future__ import annotations

import json
import sys
import time
import datetime
import shlex
from pathlib import Path
from typing import Sequence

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


def main(argv: list[str] | None = None) -> int:
    start_time = time.time()
    argv = argv if argv is not None else sys.argv[1:]

    if "--help" in argv or "-h" in argv:
        print(__doc__)
        return 0

    if argv and argv[0] == "diff":
        # Handled later after flag parsing
        pass

    original_argv = list(argv)
    
    # parse --limit flag if present
    limit: int | None = None
    if "--limit" in argv:
        try:
            idx = argv.index("--limit")
            limit = int(argv[idx + 1])
            argv = argv[:idx] + argv[idx + 2 :]
        except (IndexError, ValueError):
            print("error: --limit requires a valid integer argument", file=sys.stderr)
            return 1

    # parse --depth flag if present
    depth: int | None = None
    if "--depth" in argv:
        try:
            idx = argv.index("--depth")
            depth = int(argv[idx + 1])
            argv = argv[:idx] + argv[idx + 2 :]
        except (IndexError, ValueError):
            print("error: --depth requires a valid integer argument", file=sys.stderr)
            return 1

    # parse --min-depth flag if present
    min_depth: int | None = None
    if "--min-depth" in argv:
        try:
            idx = argv.index("--min-depth")
            min_depth = int(argv[idx + 1])
            argv = argv[:idx] + argv[idx + 2 :]
        except (IndexError, ValueError):
            print("error: --min-depth requires a valid integer argument", file=sys.stderr)
            return 1

    # parse --add-depth flag if present
    add_depth: int | None = None
    if "--add-depth" in argv:
        try:
            idx = argv.index("--add-depth")
            add_depth = int(argv[idx + 1])
            argv = argv[:idx] + argv[idx + 2 :]
        except (IndexError, ValueError):
            print("error: --add-depth requires a valid integer argument", file=sys.stderr)
            return 1

    # parse --output flag if present
    output: str | None = None
    if "--output" in argv:
        try:
            idx = argv.index("--output")
            output = argv[idx + 1]
            argv = argv[:idx] + argv[idx + 2 :]
        except (IndexError, ValueError):
            print("error: --output requires a file path argument", file=sys.stderr)
            return 1

    # parse --diff flag if present
    compare_json_path: str | None = None
    if "--diff" in argv:
        try:
            idx = argv.index("--diff")
            compare_json_path = argv[idx + 1]
            argv = argv[:idx] + argv[idx + 2 :]
        except (IndexError, ValueError):
            print("error: --diff requires a file path argument", file=sys.stderr)
            return 1

    # parse ICS conversion flags
    ics_mode = False
    if "--ics" in argv:
        idx = argv.index("--ics")
        ics_mode = True
        argv = argv[:idx] + argv[idx + 1 :]

    ics_component = "VEVENT"
    if "--ics-component" in argv:
        try:
            idx = argv.index("--ics-component")
            ics_component = argv[idx + 1]
            argv = argv[:idx] + argv[idx + 2 :]
        except IndexError:
            print("error: --ics-component requires a value", file=sys.stderr)
            return 1

    # parse plugin configuration flags
    subfolders_whitelist: str | None = None
    if "--subfolders-whitelist" in argv:
        try:
            idx = argv.index("--subfolders-whitelist")
            subfolders_whitelist = argv[idx + 1]
            argv = argv[:idx] + argv[idx + 2 :]
        except IndexError:
            print("error: --subfolders-whitelist requires a value", file=sys.stderr)
            return 1

    subfolders_separator = ","
    if "--subfolders-separator" in argv:
        try:
            idx = argv.index("--subfolders-separator")
            subfolders_separator = argv[idx + 1]
            argv = argv[:idx] + argv[idx + 2 :]
        except IndexError:
            print("error: --subfolders-separator requires a value", file=sys.stderr)
            return 1

    pattern_id_separator = "-"
    if "--pattern-id-separator" in argv:
        try:
            idx = argv.index("--pattern-id-separator")
            pattern_id_separator = argv[idx + 1]
            argv = argv[:idx] + argv[idx + 2 :]
        except IndexError:
            print("error: --pattern-id-separator requires a value", file=sys.stderr)
            return 1

    # parse diff subcommand if present
    diff_json_path: str | None = None
    if "diff" in argv:
        idx = argv.index("diff")
        if idx + 1 < len(argv):
            diff_json_path = argv[idx + 1]
            argv = argv[:idx] + argv[idx + 2 :]
        else:
            print("error: diff requires a JSON file argument", file=sys.stderr)
            return 1

    if compare_json_path is not None and diff_json_path is not None:
        print("error: use either --diff FILE or diff FILE.json, not both", file=sys.stderr)
        return 1

    # parse --url/-u flag if present
    url: str | None = None
    for url_flag in ("--url", "-u"):
        if url_flag in argv:
            try:
                idx = argv.index(url_flag)
                url = argv[idx + 1]
                argv = argv[:idx] + argv[idx + 2 :]
                if url.startswith("-"):
                    print(f"error: {url_flag} requires a URL argument", file=sys.stderr)
                    return 1
            except IndexError:
                print(f"error: {url_flag} requires a URL argument", file=sys.stderr)
                return 1
            break

    # parse --fields flags (repeatable)

    # parse --fields flags (repeatable)
    fields = None
    while "--fields" in argv:
        try:
            idx = argv.index("--fields")
            fields_path = argv[idx + 1]
            loaded_fields = load_fields_file(fields_path)
            if fields is None:
                fields = {}
            fields.update(loaded_fields)
            argv = argv[:idx] + argv[idx + 2 :]
        except IndexError:
            print("error: --fields requires a file path argument", file=sys.stderr)
            return 1
        except (FileNotFoundError, ImportError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1

    # parse --exclude flags (repeatable: --exclude field=value --exclude field2=value2)
    exclude: list[FilterRule] = []
    while "--exclude" in argv:
        try:
            idx = argv.index("--exclude")
            raw = argv[idx + 1]
            argv = argv[:idx] + argv[idx + 2 :]
            if "=" not in raw:
                print(
                    "error: --exclude requires field=value format",
                    file=sys.stderr,
                )
                return 1
            field_name, _, value = raw.partition("=")
            exclude.append((field_name, _parse_filter_values(value, keep_empty=True)))
        except IndexError:
            print("error: --exclude requires a field=value argument", file=sys.stderr)
            return 1

    # parse --exclude-contains flags (repeatable: --exclude-contains field=value1,value2)
    exclude_contains: list[FilterRule] = []
    while "--exclude-contains" in argv:
        try:
            idx = argv.index("--exclude-contains")
            raw = argv[idx + 1]
            argv = argv[:idx] + argv[idx + 2 :]
            if "=" not in raw:
                print(
                    "error: --exclude-contains requires field=value format",
                    file=sys.stderr,
                )
                return 1
            field_name, _, value = raw.partition("=")
            exclude_contains.append((field_name, _parse_filter_values(value, allow_brackets=False)))
        except IndexError:
            print("error: --exclude-contains requires a field=value argument", file=sys.stderr)
            return 1

    # parse --exclude-folder flags (repeatable: --exclude-folder NAME_OR_PATH)
    exclude_folders: list[str] = []
    while "--exclude-folder" in argv:
        try:
            idx = argv.index("--exclude-folder")
            folder = argv[idx + 1]
            argv = argv[:idx] + argv[idx + 2 :]
            if folder.startswith("-"):
                print("error: --exclude-folder requires a folder name or path", file=sys.stderr)
                return 1
            exclude_folders.append(folder)
        except IndexError:
            print("error: --exclude-folder requires a folder name or path", file=sys.stderr)
            return 1

    # parse --only flags (repeatable: --only field=value)
    only: list[tuple[str, str]] = []
    while "--only" in argv:
        try:
            idx = argv.index("--only")
            raw = argv[idx + 1]
            argv = argv[:idx] + argv[idx + 2 :]
            if "=" in raw:
                field_name, _, value = raw.partition("=")
                if value.startswith("[") and value.endswith("]"):
                    try:
                        for v in json.loads(value):
                            only.append((field_name, str(v)))
                        continue
                    except json.JSONDecodeError:
                        for v in value[1:-1].split(","):
                            if v.strip():
                                only.append((field_name, v.strip().strip("'\"")))
                        continue
                only.append((field_name, value))
            else:
                # Existence check: only the field name is provided
                only.append((raw, None))
        except IndexError:
            print("error: --only requires a field=value argument", file=sys.stderr)
            return 1

    # parse --add flags (repeatable: --add field=value)
    add_fields: dict[str, object] = {}
    while "--add" in argv:
        try:
            idx = argv.index("--add")
            raw = argv[idx + 1]
            argv = argv[:idx] + argv[idx + 2 :]
            if "=" not in raw:
                print(
                    "error: --add requires field=value format",
                    file=sys.stderr,
                )
                return 1
            field_name, _, value = raw.partition("=")
            add_fields[field_name] = _parse_value(value)
        except IndexError:
            print("error: --add requires a field=value argument", file=sys.stderr)
            return 1

    # parse --dict-field flags (repeatable: --dict-field KEY[=FILE])
    dict_fields: list[tuple[str, str | None]] = []
    while "--dict-field" in argv:
        try:
            idx = argv.index("--dict-field")
            raw = argv[idx + 1]
            argv = argv[:idx] + argv[idx + 2 :]
            if "=" in raw:
                key, _, filename = raw.partition("=")
                dict_fields.append((key, filename))
            else:
                dict_fields.append((raw, None))
        except IndexError:
            print("error: --dict-field requires a KEY[=FILE] argument", file=sys.stderr)
            return 1

    # parse --include-json flags (repeatable: --include-json [KEY=FILE])
    # and --merge-json flags (repeatable: --merge-json [FILE]).
    # A None key means the parsed JSON object should be merged into the entry.
    include_jsons: list[tuple[str | None, str | None]] = []
    while "--include-json" in argv or "--merge-json" in argv:
        include_idx = argv.index("--include-json") if "--include-json" in argv else len(argv)
        merge_idx = argv.index("--merge-json") if "--merge-json" in argv else len(argv)
        idx = min(include_idx, merge_idx)
        merge = argv[idx] == "--merge-json"
        
        # Check if there is a next argument that isn't a flag and isn't the positional path.
        # If there is another positional argument for the path or the value has '=' syntax,
        # treat this as the include-json option value.
        has_value = False
        raw = ""
        
        if idx + 1 < len(argv):
            next_arg = argv[idx + 1]
            if not next_arg.startswith("-"):
                # It might be the path. If it's the path, it would be the last argument
                if _has_other_positional(argv, idx) or "=" in next_arg:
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

    # parse --join flags (repeatable: --join FILE:REMOTE_KEY[:LOCAL_KEY])
    joins: list[tuple[str, str, str]] = []
    while "--join" in argv:
        try:
            idx = argv.index("--join")
            raw = argv[idx + 1]
            argv = argv[:idx] + argv[idx + 2 :]
            
            parts = raw.split(":")
            if len(parts) == 2:
                filename, remote_key = parts
                local_key = "name"
                joins.append((filename, remote_key, local_key))
            elif len(parts) == 3:
                filename, remote_key, local_key = parts
                joins.append((filename, remote_key, local_key))
            else:
                print("error: --join requires FILE:REMOTE_KEY[:LOCAL_KEY] format", file=sys.stderr)
                return 1
        except IndexError:
            print("error: --join requires a FILE:REMOTE_KEY[:LOCAL_KEY] argument", file=sys.stderr)
            return 1

    # parse --match flag if present
    match: str | None = None
    if "--match" in argv:
        try:
            idx = argv.index("--match")
            match = argv[idx + 1]
            argv = argv[:idx] + argv[idx + 2 :]
        except IndexError:
            print("error: --match requires a PATTERN argument", file=sys.stderr)
            return 1

    # parse --sort flag if present
    sort_by: str | None = None
    if "--sort" in argv:
        try:
            idx = argv.index("--sort")
            sort_by = argv[idx + 1]
            argv = argv[:idx] + argv[idx + 2 :]
        except IndexError:
            print("error: --sort requires a FIELD argument", file=sys.stderr)
            return 1

    # parse --desc flag if present
    sort_desc: bool = False
    if "--desc" in argv:
        idx = argv.index("--desc")
        sort_desc = True
        argv = argv[:idx] + argv[idx + 1 :]

    # parse --tree flag if present
    tree: bool = False
    if "--tree" in argv:
        idx = argv.index("--tree")
        tree = True
        argv = argv[:idx] + argv[idx + 1 :]

    # parse --nested flag if present
    nested: bool = False
    if "--nested" in argv:
        idx = argv.index("--nested")
        nested = True
        argv = argv[:idx] + argv[idx + 1 :]

    # parse --ignore-typical flag if present
    ignore_typical: bool = False
    if "--ignore-typical" in argv:
        idx = argv.index("--ignore-typical")
        ignore_typical = True
        argv = argv[:idx] + argv[idx + 1 :]

    # parse --no-defaults flag if present
    no_defaults: bool = False
    if "--no-defaults" in argv:
        idx = argv.index("--no-defaults")
        no_defaults = True
        argv = argv[:idx] + argv[idx + 1 :]

    # parse --absolute flag if present
    absolute: bool = False
    if "--absolute" in argv:
        idx = argv.index("--absolute")
        absolute = True
        argv = argv[:idx] + argv[idx + 1 :]

    # parse --id flag if present
    auto_id: bool = False
    if "--id" in argv:
        idx = argv.index("--id")
        auto_id = True
        argv = argv[:idx] + argv[idx + 1 :]

    # parse --with-headers flag if present
    with_headers: bool = False
    if "--with-headers" in argv:
        idx = argv.index("--with-headers")
        with_headers = True
        argv = argv[:idx] + argv[idx + 1 :]

    # check for unknown flags or too many arguments
    positionals = []
    for arg in argv:
        if arg.startswith("-"):
            print(f"error: unrecognized argument: {arg}", file=sys.stderr)
            return 1
        positionals.append(arg)
        
    if len(positionals) > 1:
        print("error: too many positional arguments", file=sys.stderr)
        return 1

    if url is not None and positionals:
        print("error: use either --url URL or a local path, not both", file=sys.stderr)
        return 1

    path = Path(positionals[0]) if positionals else Path(".")
    if url is None and path.is_file() and path.suffix.lower() in {".ics", ".ical"}:
        ics_mode = True

    if url is not None and (
        ics_mode
        or fields
        or dict_fields
        or include_jsons
        or joins
        or absolute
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
            "command": "python -m flatdir " + shlex.join(original_argv),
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
        if not command_str.startswith("python -m flatdir"):
            print("error: diff source headers must contain a valid flatdir command", file=sys.stderr)
            return 1
            
        # Extract arguments from the command string to run the current state
        cmd_argv = shlex.split(command_str)[3:]
        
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
