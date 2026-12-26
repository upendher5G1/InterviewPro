import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from runner import run_python  # noqa: E402


class RunnerTests(unittest.TestCase):
    def test_runs_program_with_stdin(self):
        r = run_python("n = int(input())\nprint(n * 2)", "21\n")
        self.assertEqual((r["status"], r["stdout"].strip()), ("ok", "42"))

    def test_runtime_error_reported(self):
        r = run_python("print(1/0)")
        self.assertEqual(r["status"], "runtime_error")
        self.assertIn("ZeroDivisionError", r["stderr"])

    def test_infinite_loop_times_out(self):
        r = run_python("while True: pass", time_limit=1)
        self.assertEqual(r["status"], "timeout")

    def test_memory_bomb_fails(self):
        r = run_python("x = bytearray(2 * 1024 * 1024 * 1024)\nprint(len(x))")
        self.assertNotEqual(r["status"], "ok")

    def test_network_blocked(self):
        r = run_python("import socket\ns = socket.socket()\nprint('connected')")
        self.assertNotEqual(r["status"], "ok")
        self.assertIn("blocked by sandbox", r["stderr"])

    def test_process_creation_blocked(self):
        for src in ("import os\nos.system('echo hi')", "import subprocess\nsubprocess.run(['ls'])",
                    "import os\nos.fork()"):
            r = run_python(src)
            self.assertNotEqual(r["status"], "ok", src)
            self.assertNotIn("hi", r["stdout"])

    def test_write_outside_run_dir_blocked_but_inside_allowed(self):
        r = run_python("open('/tmp/sandbox_escape_test','w').write('x')")
        self.assertNotEqual(r["status"], "ok")
        self.assertFalse(os.path.exists("/tmp/sandbox_escape_test"))
        r = run_python("open('scratch.txt','w').write('x')\nprint(open('scratch.txt').read())")
        self.assertEqual((r["status"], r["stdout"].strip()), ("ok", "x"))

    def test_environment_is_empty(self):
        os.environ["SANDBOX_TOKEN"] = "super-secret"
        r = run_python("import os\nprint(os.environ.get('SANDBOX_TOKEN'))")
        self.assertEqual(r["stdout"].strip(), "None")

    def test_output_is_capped(self):
        r = run_python("print('a' * 10_000_000)")
        self.assertLessEqual(len(r["stdout"]), 64 * 1024)


if __name__ == "__main__":
    unittest.main()
