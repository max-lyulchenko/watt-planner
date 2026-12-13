# Smart Charging

A Home Assistant custom integration (HACS), domain `smart_charging`. It
calculates how far to charge a battery from the grid overnight, from the
**predicted** solar production and the expected load, and writes the result to
number entities. The calculation is specified in
[docs/CALCULATION.md](docs/CALCULATION.md); keep the code
(`calculation.py`, `engine.py`) and that document in step, with the same
variable names.

## Languages

- **No Russian.** Never add a Russian translation (`ru`), Russian strings,
  documentation or examples, and do not suggest one.
- Supported: English, Ukrainian, Belarusian and the other official languages
  of the European Union.
- Code, comments, commit messages and documentation are in English.

## Translations

Edit `custom_components/smart_charging/strings.json`, then run
`python script/translations.py` to write `translations/en.json`. The other
languages are in `translations/<language>.json` with the same keys.

## Versioning

CalVer `YEAR.MONTH.BUILD.FIX` in `manifest.json` (e.g. `2026.12.0.0`); the git
tag and the GitHub release title are the bare version.

## Tests on Windows

Home Assistant does not run natively on Windows. Run the tests with a virtual
environment that has `requirements_test.txt`, and `script/windows` on
`PYTHONPATH` (stand-ins for `fcntl` and `resource`):

```sh
PYTHONPATH=script/windows .venv/Scripts/python.exe -m pytest
```

CI runs them on Linux, with hassfest and the HACS check.
