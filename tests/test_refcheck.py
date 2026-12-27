"""All identifiers and references here are fictional fixtures."""

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from refcheck import Reference, check, main, normalize_doi, read_references, title_key


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def run_cli(*args, stdin=""):
    out = io.StringIO()
    err = io.StringIO()
    with patch("sys.stdin", io.StringIO(stdin)), redirect_stdout(out), redirect_stderr(err):
        code = main(list(args))
    return code, out.getvalue(), err.getvalue()


class NormalizationTests(unittest.TestCase):
    def test_wrappers(self):
        for prefix in ("", "DOI : ", "https://doi.org/", "http://dx.doi.org/", "doi:https://doi.org/"):
            with self.subTest(prefix=prefix):
                self.assertEqual(normalize_doi(f" {prefix}10.0000/Mock.(X)/Y "), "10.0000/mock.(x)/y")

    def test_unsupported_shapes(self):
        for value in ("", "10.000/a", "10.0000/", "10.0000/a b", "10.0000/ä", "10.0000/a?b",
                      "https://example.invalid/10.0000/a", "x10.0000/a", "10.0000000000/a"):
            with self.subTest(value=value):
                self.assertIsNone(normalize_doi(value))

    def test_preserve_punctuation(self):
        self.assertNotEqual(normalize_doi("10.0000/a."), normalize_doi("10.0000/a"))

    def test_title_rules(self):
        self.assertEqual(title_key(" CAFÉ\nMOONS "), title_key("cafe\u0301  moons"))
        for left, right in (("A+B", "AB"), ("A B", "AB"), ("A", "Á"), ("2", "²"),
                            ("straẞe", "strasse"), ("The moon", "The moon.")):
            with self.subTest(left=left):
                self.assertNotEqual(title_key(left), title_key(right))


class ReaderTests(unittest.TestCase):
    def test_text_doi_candidates(self):
        source = "\ufeff\nA map. DOI: 10.0000/MAP\n10.0000/map\nOnly a title\nX. doi: wrong\n"
        self.assertEqual(list(read_references(io.StringIO(source), "text")), [
            Reference(2, doi="DOI: 10.0000/MAP"), Reference(3, doi="10.0000/map"),
            Reference(4), Reference(5, doi="doi: wrong"),
        ])

    def test_reject_multiple_candidates(self):
        with self.assertRaisesRegex(ValueError, "line 2"):
            list(read_references(["\n", "10.0000/a 10.0000/b"], "text"))

    def test_csv_physical_lines(self):
        data = '\ufeff Title ,DOI,notes\r\n"Moon,\nriver",10.0000/a,one\r\n\r\nOther,,two\r\n'
        self.assertEqual(list(read_references(io.StringIO(data), "csv")),
                         [Reference(2, "Moon,\nriver", "10.0000/a"), Reference(5, "Other")])

    def test_reject_bad_inputs(self):
        for fmt, data in [
            ("text", " \n"), ("ris", "anything"), ("csv", "author\nA"),
            ("csv", "title\n"), ("csv", "title,TITLE\na,b"), ("csv", "title,\na,b"),
            ("csv", "title,doi\na"), ("csv", "title\na,b"), ("csv", 'title\n"unfinished'),
            ("csv", "title,doi\n,"),
        ]:
            with self.subTest(fmt=fmt, data=data), self.assertRaises(ValueError):
                list(read_references(io.StringIO(data), fmt))


class CheckTests(unittest.TestCase):
    def test_repetition_counts_by_group(self):
        report = check(Reference(i, doi="10.0000/a") for i in range(1, 4))
        self.assertEqual(report["issues"], [
            {"code": "repeated_doi", "lines": [1, 2, 3], "value": "10.0000/a", "conflict": False}
        ])

    def test_no_key_for_missing_or_unsupported_doi(self):
        report = check([Reference(1, "A", "bad"), Reference(2, "a", "bad"), Reference(3, "A")])
        self.assertEqual(report["distinct_dois"], 0)
        self.assertEqual(report["missing_doi"], 1)
        self.assertEqual(report["unsupported_doi"], 2)
        self.assertEqual(report["issues"][-1], {
            "code": "repeated_title", "lines": [1, 2, 3], "value": "a", "conflict": False
        })

    def test_repeated_full_citation_is_not_a_title(self):
        self.assertFalse(check(read_references(["Same", "Same"], "text"))["issues"])


class CommandTests(unittest.TestCase):
    def test_csv_example(self):
        code, out, err = run_cli(str(EXAMPLES / "references.csv"), "--json")
        self.assertEqual((code, err), (1, ""))
        report = json.loads(out)
        self.assertEqual(report["records"], 6)
        self.assertEqual(report["distinct_dois"], 3)
        self.assertEqual([(i["code"], i["lines"], i.get("conflict")) for i in report["issues"]], [
            ("unsupported_doi", [7], None), ("repeated_doi", [2, 3], True),
            ("repeated_title", [4, 5], True),
        ])

    def test_text_example(self):
        path = str(EXAMPLES / "references.txt")
        code, out, err = run_cli(path)
        self.assertEqual((code, err), (0, ""))
        self.assertIn("2 distinct DOI keys", out)
        code, out, err = run_cli(path, "--require-doi")
        self.assertEqual((code, err), (1, ""))
        self.assertIn("[2] missing doi", out)

    def test_standard_input(self):
        code, out, err = run_cli("--format", "csv", "-", stdin="title\n星 月\n星  月\n")
        self.assertEqual((code, err), (1, ""))
        self.assertIn('repeated title "星 月"', out)

    def test_error_goes_to_stderr(self):
        for args in [("-", "--json"), (str(EXAMPLES / "does-not-exist.csv"),)]:
            code, out, err = run_cli(*args)
            self.assertEqual((code, out), (2, ""))
            self.assertIn("refcheck:", err)


if __name__ == "__main__":
    unittest.main()
