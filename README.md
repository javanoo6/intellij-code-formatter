# IntelliJ Headless Formatter

Standalone CLI formatter powered by the IntelliJ Platform engine. Formats files in place with support for reformatting, import optimization, member rearrangement, and `.editorconfig` — without needing an IntelliJ IDE installation.

Using Neovim? See [intellij-formatter.nvim](https://github.com/javanoo6/intellij-formatter.nvim) for automatic engine setup and `conform.nvim` integration.

## Supported Languages

| Language | Extensions / Notes |
|----------|--------------------|
| Java | `.java` (`--format`, `--optimize-imports`, `--rearrange`) |
| Python | `.py`, `.pyw`, `.pyi` (`--format`, `--optimize-imports` sorts imports; unused-import removal is unsupported without a Python SDK) |
| JSON | `.json`, `.jsonc`, `.json5` |
| YAML | `.yaml`, `.yml` |
| Shell / Bash | `.sh`, `.bash`, or shell shebangs (bundled [`shfmt` 3.14.1](https://github.com/mvdan/sh/releases/tag/v3.14.1)) |
| Markup | `.xml`, `.xslt`, `.html`, `.xhtml` |
| Markdown | `.md` |
| TOML | `.toml` |

## Quick Start

**Prerequisite:** JDK 21 (`java -version`).

Download `formatter-cli-full.jar` and `SHA256SUMS` from [GitHub Releases](https://github.com/javanoo6/intellij-code-formatter/releases/latest), verify the checksum, and run it:

```bash
sha256sum -c SHA256SUMS

java -jar formatter-cli-full.jar --format path/to/file.py path/to/config.yaml
```

For Java with full cleanup:

```bash
java -jar formatter-cli-full.jar \
  --format \
  --optimize-imports \
  --rearrange \
  src/Main.java
```

## CLI Options

| Option | Description |
|--------|-------------|
| `--format` | Reformat code using `.editorconfig` (or built-in defaults). |
| `--optimize-imports` | Remove unused imports and sort remaining ones (Java); sort imports (Python). |
| `--rearrange` | Rearrange class members according to arrangement rules (Java). |
| `--editorconfig <path>` | Force a specific `.editorconfig` file and use its parent directory as the style root (works even for files outside that directory). |
| `--no-daemon` | Bypass the background daemon and run a one-shot JVM. |
| `--stop-daemon` | Stop the running background daemon and exit. |
| `--engine-dir <path>` | Use an already-unpacked engine directory instead of extracting the bundled ZIP. |

At least one of `--format`, `--optimize-imports`, or `--rearrange` is required (unless using `--stop-daemon`). Both relative and absolute file paths are supported.

## EditorConfig Discovery

When `--editorconfig` is omitted:

- The formatter walks upward from each file to find the outermost `.editorconfig`, stopping at `root = true`, `.git`, `$HOME`, or `/`.
- A single shared daemon isolates multiple repositories cleanly — formatting files from different repos (in separate calls or in one command) applies each repository's own `.editorconfig`.
- If no `.editorconfig` is found (for example, in a repo without one or a loose file in `~/Downloads`), the formatter uses an isolated temporary project directory with built-in defaults so unrelated directories are never indexed.

Pass `--editorconfig /path/to/.editorconfig` to override auto-discovery explicitly.

## Language Notes

### Python

Uses JetBrains' Python Community Edition formatter and respects `.editorconfig` (including `[*.py]` indentation). No Python interpreter is required. `--optimize-imports` sorts Python imports; unused-import removal is not supported without a configured Python SDK.

### YAML and Bash / Shell

YAML uses IntelliJ's bundled YAML formatter. Shell scripts use bundled `shfmt` 3.14.1 (Linux/macOS AMD64 & ARM64, Windows AMD64) — scripts are parsed, never executed.

Shell formatting uses tabs by default; configure spaces in `.editorconfig`:

```ini
[*.{sh,bash}]
indent_style = space
indent_size = 2
```

`shfmt` selects the shell dialect from the filename and shebang. Use `#!/usr/bin/env bash` for Bash syntax in `.sh` files, or set `shell_variant = bash` in `.editorconfig`. Invalid shell syntax exits nonzero and leaves the script unchanged.

## Daemon Mode

By default, the first invocation extracts the bundled IntelliJ engine to the OS cache directory (`${XDG_CACHE_HOME:-$HOME/.cache}/intellij-formatter` on Linux, `~/Library/Caches/intellij-formatter` on macOS, `%LOCALAPPDATA%\intellij-formatter` on Windows; override with `INTELLIJ_FORMATTER_CACHE_DIR`) and starts a reusable background daemon JVM:

```text
First call  (~5s): engine extracted, daemon started, file formatted
Second call (<1s): connects to running daemon, file formatted immediately
```

- Daemon port file: `<cache-dir>/intellij-formatter-daemon-*.port` (bound strictly to `127.0.0.1`)
- Daemon log file: `<cache-dir>/intellij-formatter-daemon-*.log`
- Cache auto-pruning: when a newer JAR extracts its engine, inactive older `intellij-formatter-{engine,config,system}-*` cache entries in `<cache-dir>` are pruned automatically.
- Heap uncommit: the daemon runs with G1GC periodic heap shrinking (`-XX:+UseG1GC -XX:MaxHeapFreeRatio=20 -XX:MinHeapFreeRatio=10 -XX:G1PeriodicGCInterval=30000`) to return unused heap pages to the OS after 30s of idle.
- Idle auto-shutdown: the daemon exits cleanly after 15 minutes of inactivity by default (configure with `INTELLIJ_FORMATTER_IDLE_TIMEOUT_MS`; set to `0` to disable).
- Stop the daemon: `java -jar formatter-cli-full.jar --stop-daemon`
- **Paths with spaces:** The daemon protocol currently splits arguments on whitespace; pass `--no-daemon` when formatting file or `--editorconfig` paths that contain spaces.

## Build From Source

**Prerequisites:** JDK 21, Maven, and internet access for the first build.

On macOS with Homebrew:

```bash
brew install openjdk@21 maven
export JAVA_HOME="$(brew --prefix openjdk@21)/libexec/openjdk.jdk/Contents/Home"
export PATH="$JAVA_HOME/bin:$PATH"
```

Clone and build the two modules in order (`formatter-cli` embeds the engine ZIP built by `minimal-jar-builder`; `formatter-intellij-plugin` is compiled internally by `minimal-jar-builder`):

```bash
git clone https://github.com/javanoo6/intellij-code-formatter
cd intellij-code-formatter

mvn package -pl minimal-jar-builder
mvn package -pl formatter-cli
```

Output artifacts:

- `minimal-jar-builder/target/formatter-engine.zip` — repackaged IntelliJ runtime, language plugins (pinned via `intellij.version` and `python.plugin.version` in `pom.xml`), and SHA-256-verified `shfmt` binaries.
- `formatter-cli/target/formatter-cli-full.jar` — final standalone runnable JAR.

Run the integration test suite (requires Python 3 and JDK 21):

```bash
python3 -m unittest discover -s tests -p '*_test.py' -v
```

The launcher selects the bundled JNA native library for the JVM architecture (`aarch64`/`arm64` or `amd64`) and opens the required desktop modules on macOS. Linux with JDK 21 is validated on every release; macOS Apple Silicon was verified with JDK 21 in `0.0.5`.

## Troubleshooting

- **`Missing formatter engine ZIP` during build:** Build `minimal-jar-builder` before `formatter-cli`:
  ```bash
  mvn package -pl minimal-jar-builder && mvn package -pl formatter-cli
  ```
- **File is not changing:** Confirm you are running `formatter-cli-full.jar` (not `formatter-cli-1.0-SNAPSHOT.jar`), the path exists, and you passed at least one of `--format`, `--optimize-imports`, or `--rearrange`.
- **No `[formatter] Processing:` output in terminal:** In daemon mode, engine logs go to `$TMPDIR/intellij-formatter-daemon-*.log`.
- **Daemon stuck or unresponsive:** Run `java -jar formatter-cli-full.jar --stop-daemon`. If a stale process remains:
  ```bash
  kill $(pgrep -f 'ideaformatter --daemon')
  ```

## License

This repository's launcher and formatter integration code are licensed under the
[MIT License](LICENSE).

Bundled IntelliJ Platform components, language plugins, libraries, and shfmt retain
their respective licenses and copyright notices. The engine ZIP includes the
upstream IntelliJ `LICENSE.txt`, `NOTICE.txt`, and `license/` files, and shfmt's
license is included under `tools/shfmt/LICENSE`.
