"""Forward newline-delimited stdio byte for byte and record both sides in delivery order."""

import json
import subprocess
import sys
import threading
from pathlib import Path


def main():
    wire = Path(sys.argv[1])
    command = sys.argv[2:]
    lock = threading.Lock()
    with wire.open("xb") as log, subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:

        def forward(source, target):
            for line in source:
                with lock:
                    log.write(line)
                    log.flush()
                target.write(line)
                target.flush()
            target.close()

        writer = threading.Thread(target=forward, args=(sys.stdin.buffer, child.stdin))
        writer.start()
        forward(child.stdout, sys.stdout.buffer)
        writer.join()
        code = child.wait()
    wire.with_suffix(".exit.json").write_text(json.dumps(dict(command=command, exit_code=code), indent=2) + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
