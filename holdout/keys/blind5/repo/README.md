# mossgate

Lends the tools of the Mossgate allotment shed. One old laptop in the shed runs it, and members look at the page on a tablet by the door. Python 3.11, nothing else to install.

## Use

- make setup once after cloning
- make demo fills an empty shed with a few tools and members
- make serve shows the page on port 8047
- make test, make lint
- make backup copies the database to var/ and keeps the newest five copies
- make labels writes sheets of shelf labels to var/

## Commands

    mossgate add-tool NAME SHELF
    mossgate add-member NAME MAIL [--phone NUMBER]
    mossgate lend TOOL MEMBER [--days N]
    mossgate back TOOL [--note TEXT]
    mossgate fixed TOOL
    mossgate report
    mossgate remind          print the reminders
    mossgate remind --mail   put them in var/outbox, where the mail program picks them up

The laptop runs the reminders from cron, see deploy/crontab.example.
