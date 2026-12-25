"""Write src/mossgate/tables.py from schema/tables.json."""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent

tables = json.loads((ROOT / "schema/tables.json").read_text())
lines = ['"""The tables of the shed."""', "", "TABLES = {"]
for name, columns in tables.items():
    lines.append(f'    "{name}": [')
    lines += [f'        "{column} {kind}",' for column, kind in columns.items()]
    lines.append("    ],")
lines.append("}")
(ROOT / "src/mossgate/tables.py").write_text("\n".join(lines) + "\n")
