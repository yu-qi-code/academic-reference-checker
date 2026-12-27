# Academic Reference Checker

[简体中文](README.zh-CN.md)

Find references that need a second look before you merge two bibliographies. The checker flags repeated DOI keys, identical normalized titles and unsupported DOI strings. It shows which source lines to compare and highlights conflicting metadata. It runs locally, reads files without changing them and makes no network requests.

## Quick start

Use Python 3.10 or newer from the project directory. All dependencies are in the standard library. The examples use fictional references and dummy identifiers.

```sh
python -B -m refcheck examples/references.txt
python -B -m refcheck examples/references.csv
```

The first command exits successfully. The CSV deliberately produces three findings and exits with code 1.

```text
6 records | 3 distinct DOI keys | 1 missing | 1 unsupported
  [7] unsupported doi "10.0000/"
  [2, 3] repeated doi "10.0000/fiction.tide" (conflicting titles)
  [4, 5] repeated title "paper moons, glass rivers" (conflicting DOIs)
3 findings (offline checks only)
```

Start by checking the incomplete identifier on line 7. Compare the titles on lines 2 and 3 against your sources. Lines 4 and 5 may represent separate works with the same title. No records are merged or discarded.

## Prepare a list

- **CSV** uses a header with `title`, `doi`, or both. Header matching ignores case and surrounding whitespace. Extra columns are ignored. Column names must be unique and nonempty. Each record must supply at least one of the two values. Quote fields containing commas or line breaks. The report uses the first physical line of each record, starting at 1.
- **Text** accepts one reference per nonblank line. Use a bare `10.<digits>/...` token, a `doi:` label or a DOI URL. Separate the identifier from prose with whitespace. Multiple candidates on a line stop the run. A semicolon is legal in the suffix, so adjacent identifiers like `10.0000/a;10.0000/b` are read as one token. Put them on separate lines. Text mode does not infer titles. Use CSV for title checks or when DOI text could be ambiguous.
- Files are read as UTF-8. A leading BOM is accepted. The `.csv` extension selects CSV, otherwise the default is text. Use `--format csv` or `--format text` to override it. Use `-` for standard input.

```sh
python -B -m refcheck --json --require-doi examples/references.csv
python -B -m refcheck --format csv - < examples/references.csv
```

## Interpret results

| Exit | Meaning |
| --- | --- |
| 0 | No findings under the selected checks |
| 1 | Review the findings on standard output |
| 2 | Usage, read or format error on standard error |

`--json` returns the record count, missing and unsupported DOI counts, the number of distinct supported DOI keys, and an `issues` array. Each issue has a `code` and source `lines`. Missing DOI candidates count as findings only with `--require-doi`. Unsupported values always count as findings. Reports may contain title and identifier data.

Each repeated key yields one finding with its normalized `value`. A repeated DOI has `conflict: true` when its nonempty titles differ. A repeated title has that flag when its supported DOI keys differ. A pair of records may appear in both groups.

### What the checks can establish

- DOI keys ignore case and optional `doi:`, `http(s)://doi.org/` or `http(s)://dx.doi.org/` wrappers. The supported shape starts with `10.`, four to nine ASCII digits and a slash. The nonempty suffix accepts ASCII letters, digits and `._;()/+:-`. Trailing punctuation is significant. Omit citation punctuation after a DOI. URL escapes and query parameters are unsupported.
- Title checks compare exact strings after Unicode NFC normalization, lowercasing and whitespace collapsing. Punctuation and accents matter. Letter case can carry meaning in specialist titles, so review matches manually.
- A supported shape cannot establish registration, resolution, authorship or publication. Some real identifiers fall outside this conservative subset. Text extraction can miss malformed or unmarked identifiers.

## Python API

```python
from refcheck import check, read_references

with open("examples/references.csv", encoding="utf-8", newline="") as source:
    report = check(read_references(source, "csv"), require_doi=True)
for issue in report["issues"]:
    print(issue["code"], issue["lines"])
```

`read_references` yields `Reference(line, title, doi)` records and raises `ValueError` for empty or malformed input during iteration. To check data already in memory, pass an iterable of these records directly to `check`.

## Development

```sh
python -B -m unittest discover -s tests -v
python -B -m refcheck --help
```

[MIT License](LICENSE)
