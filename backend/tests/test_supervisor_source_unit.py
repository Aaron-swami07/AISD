"""Database-free supervisor argument/safety checks; no child process starts."""
from argparse import Namespace
import os
import unittest
from unittest.mock import patch
from tests.supervised_worker_harness import run,module_command


class SupervisorSourceTests(unittest.TestCase):
    def test_module_command_uses_real_interpreter_and_preserves_argv(self):
        import sys
        command=module_command("app.worker","--test-database","--stop-file","path with spaces.stop")
        expected=getattr(sys,"_base_executable",sys.executable) if os.name=="nt" else sys.executable
        self.assertEqual(command[0],expected)
        self.assertEqual(command[-1],"path with spaces.stop")
        self.assertIn("runpy.run_module('app.worker'",command[3])

    def args(self):
        return Namespace(stop_file="unused.stop",crash_file="unused.crash",status_file="unused.json",since="2026-12-14T00:00:00+00:00")

    def test_refuses_without_explicit_acceptance_flag(self):
        with patch.dict(os.environ,{},clear=True),patch("subprocess.Popen") as child:
            with self.assertRaisesRegex(RuntimeError,"Explicit supervised"):
                run(self.args())
            child.assert_not_called()

    def test_refuses_application_target(self):
        with patch.dict(os.environ,{"SUPERVISED_WORKER_ACCEPTANCE":"YES","TEST_DB_NAME":"unisport_ai","DB_PORT":"1"},clear=True),patch("subprocess.Popen") as child:
            with self.assertRaisesRegex(RuntimeError,"Dedicated test"):
                run(self.args())
            child.assert_not_called()

    def test_refuses_if_application_connections_are_enabled(self):
        with patch.dict(os.environ,{"SUPERVISED_WORKER_ACCEPTANCE":"YES","TEST_DB_NAME":"unisport_ai_test","DB_PORT":"3306"},clear=True),patch("subprocess.Popen") as child:
            with self.assertRaisesRegex(RuntimeError,"Application database"):
                run(self.args())
            child.assert_not_called()


if __name__=="__main__":unittest.main()
