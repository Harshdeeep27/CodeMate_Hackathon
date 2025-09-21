from terminal_backend import TerminalBackend

tb = TerminalBackend("sandbox")

commands = [
    "mkdir test",
    "cd test",
    "touch file1.txt",
    "ls",
    "pwd",
]

for cmd in commands:
    res = tb.parse_and_run(cmd)
    if res['success']:
        if res['output']:
            print(f"$ {cmd}\n{res['output']}\n")
        else:
            print(f"$ {cmd}\n")
    else:
        print(f"$ {cmd}\nError: {res['error']}\n")
