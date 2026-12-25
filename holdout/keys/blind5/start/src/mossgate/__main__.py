"""The commands of the keeper."""
import argparse
import datetime
import sys

from mossgate import loans, members, remind, report, serve, store


def options():
    parser = argparse.ArgumentParser(prog="mossgate")
    sub = parser.add_subparsers(dest="command", required=True)
    for command, *names in (("add-tool", "name", "shelf"), ("add-member", "name", "mail"), ("lend", "tool", "member"),
                            ("back", "tool"), ("report",), ("remind",), ("serve",)):
        one = sub.add_parser(command)
        for name in names:
            one.add_argument(name)
        if command == "remind":
            one.add_argument("--send", action="store_true")
    return parser.parse_args()


def main():
    given = options()
    if given.command == "serve":
        return serve.run()
    con = store.connect()
    today = datetime.date.today()
    if given.command == "add-tool":
        loans.add_tool(con, given.name, given.shelf)
    elif given.command == "add-member":
        members.add(con, given.name, given.mail)
    elif given.command == "report":
        print(report.text(con, today))
    elif given.command == "remind":
        print(f"{remind.run(con, today, given.send)} reminders")
    else:
        tool = loans.find_tool(con, given.tool)
        if not tool:
            sys.exit(f"There is no {given.tool} in the shed.")
        if given.command == "lend":
            loans.lend(con, tool, members.find(con, given.member), today)
        else:
            loans.bring_back(con, tool, today)
    con.close()


if __name__ == "__main__":
    main()
