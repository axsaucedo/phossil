"""The commands of the keeper."""
import argparse
import datetime
import sys

from mossgate import loans, members, remind, report, serve, store


def options(words=None):
    parser = argparse.ArgumentParser(prog="mossgate")
    sub = parser.add_subparsers(dest="command", required=True)
    for command, *names in (("add-tool", "name", "shelf"), ("add-member", "name", "mail"), ("lend", "tool", "member"),
                            ("back", "tool"), ("fixed", "tool"), ("report",), ("remind",), ("serve",)):
        one = sub.add_parser(command)
        for name in names:
            one.add_argument(name)
        if command == "add-member":
            one.add_argument("--phone", default="")
        if command == "back":
            one.add_argument("--note")
        if command == "lend":
            one.add_argument("--days", type=int)
        if command == "remind":
            one.add_argument("--mail", action="store_true")
    return parser.parse_args(words)


def main():
    given = options()
    if given.command == "serve":
        return serve.run()
    con = store.connect()
    today = datetime.date.today()
    if given.command == "add-tool":
        loans.add_tool(con, given.name, given.shelf)
    elif given.command == "add-member":
        members.add(con, given.name, given.mail, given.phone)
    elif given.command == "report":
        print(report.text(con, today))
    elif given.command == "remind":
        count = remind.run(con, today, given.mail)
        print(f"{count} mail{'s' * (count != 1)} written" if given.mail else f"{count} to remind")
    else:
        tool = loans.find_tool(con, given.tool)
        if not tool:
            sys.exit(f"There is no {given.tool} in the shed.")
        if given.command == "lend":
            loans.lend(con, tool, members.find(con, given.member), today, given.days)
        elif given.command == "back":
            loans.bring_back(con, tool, today, given.note)
        else:
            loans.fixed(con, tool)
    con.close()


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:
        sys.exit(str(error))
