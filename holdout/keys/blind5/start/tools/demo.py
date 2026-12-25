"""A few tools and members to look at."""
import datetime

from mossgate import loans, members, store

con = store.connect()
for table in ("loans", "tools", "members"):
    con.execute(f"DELETE FROM {table}")
for name in ("Ines Fallow", "Joop Marl", "Petra Sedge"):
    members.add(con, name, name.split()[0].lower() + "@example.org")
SHED = (("Spade", "A1"), ("Fork", "A1"), ("Hoe", "A2"), ("Loppers", "B1"), ("Shears", "B1"), ("Wheelbarrow", "C1"),
        ("Post driver", "C2"))
for name, shelf in SHED:
    loans.add_tool(con, name, shelf)
today = datetime.date.today()
loans.lend(con, loans.find_tool(con, "Hoe"), members.find(con, "Joop"), today - datetime.timedelta(days=20))
loans.lend(con, loans.find_tool(con, "Spade"), members.find(con, "Ines"), today - datetime.timedelta(days=3))
print(f"demo: {len(SHED)} tools, 3 members, 2 loans")
con.close()
