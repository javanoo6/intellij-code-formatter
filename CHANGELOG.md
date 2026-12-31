# Changelog

## 0.0.13

- Bind the daemon `ServerSocket` strictly to loopback (`127.0.0.1`) instead of all network interfaces.
- Place one-shot (`--no-daemon`) temporary `idea-config-*` and `idea-system-*` directories under the OS cache directory instead of `/tmp`.
- Automatically prune inactive older `intellij-formatter-{engine,config,system}-*` cache entries when extracting a newer engine version.

## 0.0.12

- Extract the bundled IntelliJ engine, daemon config/system dirs, port file, and log to the OS cache directory by default (`${XDG_CACHE_HOME:-$HOME/.cache}/intellij-formatter` on Linux, `~/Library/Caches/intellij-formatter` on macOS, `%LOCALAPPDATA%\intellij-formatter` on Windows; override via `INTELLIJ_FORMATTER_CACHE_DIR`) instead of `/tmp` (`tmpfs` RAM on Linux).
- Enable G1GC periodic heap shrinking and OS memory uncommit (`-XX:+UseG1GC -XX:MaxHeapFreeRatio=20 -XX:MinHeapFreeRatio=10 -XX:G1PeriodicGCInterval=30000 -XX:G1PeriodicGCSystemLoadThreshold=0`) so idle daemon heap pages are returned to the OS after 30s.
- Add automatic daemon idle shutdown after 15 minutes of inactivity (configurable via `INTELLIJ_FORMATTER_IDLE_TIMEOUT_MS`; set `0` to disable).

## 0.0.11

- Fix `Document is locked by write PSI operations` (`SEVERE`) errors during Markdown formatting of files containing both block quotes and tables by running `ReformatCodeProcessor` outside an outer `WriteCommandAction` and committing postponed PSI operations before saving.
- Cancel in-flight daemon formatting requests via IntelliJ `ProgressIndicator` when the CLI client disconnects, preventing a timed-out large file from blocking subsequent requests in the daemon queue.
- Raise the default daemon client socket timeout from 60s to 300s, add `--timeout-ms` to configure it, and return exit code `124` on socket timeout without deleting the daemon port file or spawning a duplicate daemon.
- Increase default daemon JVM heap from `-Xmx512m` to `-Xmx1024m` (overridable via `INTELLIJ_FORMATTER_XMX`).
- Add Markdown blockquote+table and daemon timeout/recovery integration tests.

## 0.0.10

- Verify and document Python import sorting with `--optimize-imports` (unused-import removal remains unsupported without a Python SDK).
- Refresh README with Quick Start, CLI options table, and `0.0.9` EditorConfig discovery behavior.

## 0.0.9

- Auto-discover each repository's `.editorconfig` when `--editorconfig` is omitted, stopping at `root = true`, `.git`, `$HOME`, or `/`.
- Group multi-repo requests by discovered `.editorconfig` root so a shared daemon applies each repository's own settings without cross-repo leakage.
- Fall back to an isolated temporary project directory when no `.editorconfig` is present (e.g., repos without `.editorconfig` or loose files such as `~/Downloads`), avoiding unnecessary directory indexing.
- Add multi-repo and loose-file EditorConfig auto-discovery integration tests.

## 0.0.8

- Fix intermittent `IndexNotReadyException` failures during cold Java import cleanup.
- Recheck smart mode under the EDT write lock and retry when VFS/PSI initialization starts more indexing.
- Run headless formatting processors synchronously without modal progress tasks.
- Add cold one-shot and repeated-daemon Java cleanup regression checks.

## 0.0.7

- Add YAML formatting for both `.yaml` and `.yml` files using the bundled IntelliJ YAML plugin.
- Add Bash/shell formatting for `.sh`, `.bash`, and shell-shebang files using bundled shfmt 3.14.1.
- Include SHA-256-verified shfmt binaries for Linux and macOS on AMD64/ARM64, and Windows on AMD64, with its BSD license.
- Support EditorConfig indentation and shell options, including explicitly selected config roots for external files.
- Report shell parse errors without changing the failed script; wait for formatting to finish before reporting success.
- Validate one-shot and daemon formatting, invalid shell recovery, heredocs, Bash arrays, and existing languages on Linux with JDK 21. macOS and Windows were
  not tested for this release.

## 0.0.6

- Add Python formatting for `.py`, `.pyw`, and `.pyi` files using the bundled Python Community Edition plugin.
- Respect Python EditorConfig indentation settings without requiring a Python interpreter.
- Bundle TOML support required by the Python plugin.
- Add integration checks for Python formatting, daemon reuse, EditorConfig settings, and existing language support.
- Python import sorting and unused-import removal remain unsupported in the standalone temporary project.
- Validate on Linux with JDK 21; macOS was not retested for this release.

## 0.0.5

- Include the previously unreleased external-file EditorConfig handling already used by the Neovim configuration.
- Fix formatter startup on macOS by opening the required Apple desktop Java modules.
- Select bundled JNA libraries using the JVM architecture instead of always using amd64.
- Document Homebrew JDK 21 setup.
- Validate formatting on macOS Apple Silicon with JDK 21. Intel macOS and Linux have not been retested.

## 0.0.4

- Add Markdown formatting support.
