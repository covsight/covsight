"""Base class for covsight show commands."""
import json
import sys
from abc import ABC, abstractmethod
from typing import Any, Dict, TextIO

from covsight.analysis.queries import select
from covsight.cli.format_detection import detect_format, read_db
from covsight.core.ext import FormatRegistry


class ShowBase(ABC):
    def __init__(self, args):
        self.args = args
        self.db = None

    def execute(self):
        registry = FormatRegistry()
        if self.args.input_format is None:
            self.args.input_format = detect_format(self.args.db, registry)

        self.db = read_db(self.args.db, self.args.input_format, registry)
        try:
            self._write_output(self._select(self.get_data()))
        finally:
            if self.db is not None:
                self.db.close()

    def _select(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Apply --limit and --match; show metrics has no list, so neither option."""
        limit = getattr(self.args, "limit", None)
        match = getattr(self.args, "match", None)
        if limit is None and match is None:
            return data
        return select(self.args.show_cmd, data, limit=limit, match=match)

    @abstractmethod
    def get_data(self) -> Dict[str, Any]:
        raise NotImplementedError()

    def with_database(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """``data`` with the database's path as its first field."""
        return {"database": self.args.db, **data}

    def _write_output(self, data: Dict[str, Any]):
        output_format = getattr(self.args, "output_format", "json")
        out = getattr(self.args, "out", None)
        fp = sys.stdout if out is None else open(out, "w")
        close_fp = out is not None
        try:
            if output_format == "json":
                self._write_json(data, fp)
            elif output_format in ("text", "txt"):
                data = dict(data)
                counts = data.pop("list_counts", {})
                self._write_text(data, fp)
                self._write_list_counts(counts, fp)
            else:
                raise Exception(f"Unknown output format: {output_format}")
        finally:
            if close_fp:
                fp.close()

    def _write_json(self, data: Dict[str, Any], fp: TextIO):
        json.dump(data, fp, indent=2)
        fp.write("\n")

    @abstractmethod
    def _write_text(self, data: Dict[str, Any], fp: TextIO):
        """Write ``data``, without ``list_counts``, for reading; lists may be empty."""
        raise NotImplementedError()

    def _write_list_counts(self, counts: Dict[str, Dict[str, int]], fp: TextIO):
        if counts:
            fp.write("\n")
        for name, n in counts.items():
            if self.args.match is None:
                fp.write("%s: %d of %d shown\n" % (name, n["shown"], n["total"]))
            else:
                fp.write("%s: %d of %d matching shown (%d in all)\n" % (
                    name, n["shown"], n["matched"], n["total"]))
