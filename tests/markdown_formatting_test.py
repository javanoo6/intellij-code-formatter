"""Exercise Markdown table+blockquote formatting (no PSI lock errors) and daemon timeout handling."""

import unittest

from formatter_test_support import FormatterTestCase


class MarkdownFormattingTest(FormatterTestCase):
    def test_markdown_blockquote_and_table_without_psi_lock_error(self):
        source = self.write_source(
            "Sample.md",
            "# Heading\n\n"
            "> A block quote line\n"
            ">   with extra spacing\n\n"
            "|Col A|Column B|\n"
            "|---|---|\n"
            "|short|much longer value|\n"
            "|x|y|\n",
        )
        self.run_formatter("--format", source)
        result = source.read_text()
        self.assertIn("| Col A | Column B", result)
        self.assertIn("| short | much longer value |", result)

        logs = "\n".join(
            path.read_text(errors="replace") for path in self.runtime.glob("*.log")
        )
        self.assertNotIn("Document is locked by write PSI operations", logs)
        self.assertNotIn("SEVERE", logs)

    def test_daemon_timeout_preserves_port_file_and_recovers(self):
        warmup = self.write_source("Warmup.md", "# Title\n\nHello\n")
        self.run_formatter("--format", warmup)

        port_files_before = list(self.runtime.glob("intellij-formatter-daemon-*.port"))
        self.assertEqual(len(port_files_before), 1)
        port_before = port_files_before[0].read_text().strip()

        # Build a non-trivial markdown file so a 1ms socket timeout is guaranteed to trigger.
        big_content = "# Big\n\n" + ("> quote\n\n|a|b|\n|---|---|\n|1|2|\n\n" * 400)
        big = self.write_source("Big.md", big_content)
        result = self.run_formatter("--timeout-ms", "1", "--format", big, expected_code=124)
        self.assertIn("Timed out waiting for daemon", result.stderr)

        # Port file must still exist with the same daemon port (no duplicate daemon spawned).
        self.assertTrue(port_files_before[0].is_file())
        self.assertEqual(port_files_before[0].read_text().strip(), port_before)

        # Subsequent request against the same daemon must succeed cleanly.
        followup = self.write_source("Followup.md", "|a|bb|\n|---|---|\n|1|2|\n")
        self.run_formatter("--format", followup)
        self.assertIn("| a | bb |", followup.read_text())


if __name__ == "__main__":
    unittest.main(verbosity=2)
