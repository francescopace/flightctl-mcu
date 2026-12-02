"""A terminal that nobody drains must not stop the host agent."""
import fcntl
import os
from pathlib import Path
import pty
import subprocess
import unittest

AGENT = Path(__file__).resolve().parents[2] / "build/unit/fc-host-agent"


@unittest.skipUnless(AGENT.is_file(), "build the host agent first")
class HostConsoleTest(unittest.TestCase):
    def test_full_terminal_does_not_block_or_change_callers_flags(self):
        master, slave = pty.openpty()
        try:
            flags = fcntl.fcntl(slave, fcntl.F_GETFL)
            writer = os.open(os.ttyname(slave), os.O_WRONLY | os.O_NONBLOCK | os.O_NOCTTY)
            try:
                with self.assertRaises(BlockingIOError):
                    while True:
                        os.write(writer, b"x" * 1024)
            finally:
                os.close(writer)

            # An invalid option makes the real entry point print the whole
            # argument to stderr. Keep the master open and never drain it.
            result = subprocess.run([AGENT, "x" * 32000], stdout=slave, stderr=slave, timeout=30)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(fcntl.fcntl(slave, fcntl.F_GETFL), flags)
        finally:
            os.close(slave)
            os.close(master)
