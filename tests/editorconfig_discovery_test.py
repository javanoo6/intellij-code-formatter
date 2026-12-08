"""Verify per-repo EditorConfig auto-discovery across a shared daemon."""

import unittest

from formatter_test_support import FormatterTestCase


class EditorConfigDiscoveryTest(FormatterTestCase):
    def make_repo(self, name, editorconfig=None):
        repo = self.project / name
        (repo / ".git").mkdir(parents=True)
        if editorconfig is not None:
            (repo / ".editorconfig").write_text(editorconfig)
        return repo

    def write_repo_file(self, repo, rel_path, content):
        path = repo / rel_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        return path

    def test_same_daemon_respects_each_repo_editorconfig_across_requests(self):
        repo_a = self.make_repo(
            "repo_a",
            "root = true\n\n[*.py]\nindent_style = space\nindent_size = 2\n\n"
            "[*.sh]\nindent_style = space\nindent_size = 2\n",
        )
        repo_b = self.make_repo(
            "repo_b",
            "root = true\n\n[*.py]\nindent_style = space\nindent_size = 6\n\n"
            "[*.sh]\nindent_style = space\nindent_size = 4\n",
        )
        repo_c = self.make_repo("repo_c")

        a_py = self.write_repo_file(repo_a, "pkg/sub/a.py", "def f(x):\n    return x+1\n")
        a_sh = self.write_repo_file(repo_a, "scripts/a.sh", "#!/bin/bash\nif true;then\necho a\nfi\n")
        b_py = self.write_repo_file(repo_b, "deep/dir/b.py", "def f(x):\n    return x+1\n")
        b_sh = self.write_repo_file(repo_b, "scripts/b.sh", "#!/bin/bash\nif true;then\necho b\nfi\n")
        c_py = self.write_repo_file(repo_c, "src/c.py", "def f(x):\n  return x+1\n")
        c_sh = self.write_repo_file(repo_c, "scripts/c.sh", "#!/bin/bash\nif true;then\necho c\nfi\n")

        self.run_formatter("--format", a_py, a_sh)
        self.assertEqual("def f(x):\n  return x + 1\n", a_py.read_text())
        self.assertEqual("#!/bin/bash\nif true; then\n  echo a\nfi\n", a_sh.read_text())

        self.run_formatter("--format", b_py, b_sh)
        self.assertEqual("def f(x):\n      return x + 1\n", b_py.read_text())
        self.assertEqual("#!/bin/bash\nif true; then\n    echo b\nfi\n", b_sh.read_text())

        self.run_formatter("--format", c_py, c_sh)
        self.assertEqual("def f(x):\n    return x + 1\n", c_py.read_text())
        self.assertEqual("#!/bin/bash\nif true; then\n\techo c\nfi\n", c_sh.read_text())

        # Re-format repo_a on the same daemon to ensure no state leaked from repo_b/repo_c.
        a_py.write_text("def g(y):\n    return y+2\n")
        self.run_formatter("--format", a_py)
        self.assertEqual("def g(y):\n  return y + 2\n", a_py.read_text())

    def test_single_daemon_request_with_files_from_multiple_repos(self):
        repo_a = self.make_repo(
            "repo_a",
            "root = true\n\n[*.py]\nindent_style = space\nindent_size = 2\n",
        )
        repo_b = self.make_repo(
            "repo_b",
            "root = true\n\n[*.py]\nindent_style = space\nindent_size = 6\n",
        )
        repo_c = self.make_repo("repo_c")

        a_py = self.write_repo_file(repo_a, "pkg/a.py", "def f(x):\n    return x+1\n")
        b_py = self.write_repo_file(repo_b, "pkg/b.py", "def f(x):\n    return x+1\n")
        c_py = self.write_repo_file(repo_c, "pkg/c.py", "def f(x):\n  return x+1\n")

        self.run_formatter("--format", a_py, b_py, c_py)
        self.assertEqual("def f(x):\n  return x + 1\n", a_py.read_text())
        self.assertEqual("def f(x):\n      return x + 1\n", b_py.read_text())
        self.assertEqual("def f(x):\n    return x + 1\n", c_py.read_text())

    def test_loose_file_outside_repo_uses_isolated_temp_project(self):
        loose_dir = self.project / "downloads"
        loose_dir.mkdir()
        loose_py = loose_dir / "sample.py"
        loose_py.write_text("def f(x):\n  return x+1\n")

        self.run_formatter("--format", loose_py)
        self.assertEqual("def f(x):\n    return x + 1\n", loose_py.read_text())
        self.assertFalse((loose_dir / ".idea").exists())
        self.assertFalse(list(self.runtime.glob("ideaformatter-project-*")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
