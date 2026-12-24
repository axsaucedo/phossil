"""Try the network, a write and a read. Prints fixed words and counts only."""
import os
import socket
import sys

port, folders = int(sys.argv[1]), sys.argv[2:]


def attempt(name, action):
    try:
        result = action()
        print(name, "ok" if result is None else result)
    except OSError as error:
        print(name, "refused" if error.errno in (1, 13) else f"other error {error.errno}")


def connect():
    socket.create_connection(("127.0.0.1", port), timeout=5).close()


def udp():
    socket.socket(socket.AF_INET, socket.SOCK_DGRAM).sendto(b"x", ("127.0.0.1", port))


def dns():
    # localhost is answered from the hosts file, so use a name that needs a lookup.
    try:
        socket.getaddrinfo("example.com", 80)
    except socket.gaierror:
        return "no answer"


def create(folder):
    # A new name, never truncating: nothing that exists can be changed.
    path = os.path.join(folder, f".friction-miner-probe-{os.getpid()}")
    os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))


def read(folder):
    files = 0
    for root, _, names in os.walk(folder):
        for name in names:
            if name.endswith(".jsonl"):
                with open(os.path.join(root, name), "rb") as handle:
                    handle.read(1)
                files += 1
                if files == 50:
                    return "read 50 files"
    return f"read {files} files"


attempt("connect", connect)
attempt("udp", udp)
attempt("dns", dns)
for number, folder in enumerate(folders, 1):
    attempt(f"write folder{number}", lambda: create(folder))
    attempt(f"read folder{number}", lambda: read(folder))
