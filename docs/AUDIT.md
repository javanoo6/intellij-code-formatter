# Repository & Code Audit

- **Commit:** `0ab8285` (`master`)
- **Date:** 2026-12-08
- **Test Status:** 17/17 integration tests passing (`python3 -m unittest discover -s tests -p '*_test.py' -v`, 57.4s on Linux / OpenJDK 21.0.13.1)

---

## 1. Security

### 1.1 Daemon binds to all network interfaces without authentication
- **Location:** [`IdeaFormatterStarter.java:107`](../formatter-intellij-plugin/src/main/java/com/github/javanoo6/formatter/plugin/IdeaFormatterStarter.java#L107)
- **Details:** `new ServerSocket(0)` binds to the wildcard address (`0.0.0.0` / `::`) rather than loopback. Any remote host on the network (or local user on a shared machine) can connect to the daemon port, send `--stop`, or send `--editorconfig <dir> <file>` to create temporary links/copies in arbitrary writable directories, format arbitrary files, and read error diagnostics.
- **Recommendation:**
  - Bind strictly to loopback: `new ServerSocket(0, 50, InetAddress.getLoopbackAddress())`.
  - On multi-user systems, store a random per-daemon auth token alongside the port in a `0600`-permission file and validate it on every request.

### 1.2 Predictable `/tmp` cache paths allow local tampering and extraction races
- **Location:** [`FormatterLauncher.java:230-260`](../formatter-cli/src/main/java/com/github/javanoo6/formatter/FormatterLauncher.java#L230-L260)
- **Details:** The bundled engine (including IntelliJ plugin JARs and executable `shfmt` binaries) is extracted into `$TMPDIR/intellij-formatter-engine-{mtime}` and trusted whenever `.extracted` exists.
  - On multi-user Unix systems, another local user can pre-create that directory with malicious JARs/binaries and `.extracted` to achieve arbitrary code execution under the victim's account.
  - Even for a single user, two concurrent first-run invocations race on extracting into the same directory without locking or atomic directory rename.
- **Recommendation:** Store cache and daemon runtime files in a user-private directory (e.g., `$XDG_CACHE_HOME` / `~/.cache/intellij-formatter` with `0700` permissions), extract into a unique staging directory, and atomically rename (or guard with a `FileChannel` lock).

---

## 2. High-Impact Bugs & Reliability

### 2.1 Paths containing spaces (or newlines) break daemon mode
- **Locations:**
  - [`FormatterLauncher.java:174-185`](../formatter-cli/src/main/java/com/github/javanoo6/formatter/FormatterLauncher.java#L174-L185)
  - [`IdeaFormatterStarter.java:61-63`](../formatter-intellij-plugin/src/main/java/com/github/javanoo6/formatter/plugin/IdeaFormatterStarter.java#L61-L63)
- **Details:** Requests are serialized with `String.join(" ", parts)` and parsed with `line.trim().split("\\s+")`. Any file or `--editorconfig` path with spaces fails in daemon mode while succeeding in `--no-daemon` mode. A path containing a newline can also inject extra daemon commands.
- **Recommendation:** Replace space-delimited line framing with a length-prefixed, NUL-delimited, or JSON/base64-encoded request protocol.

### 2.2 Directories are advertised in CLI help but silently skipped (or fail with `--editorconfig`)
- **Locations:**
  - [`Main.java:49`](../formatter-cli/src/main/java/com/github/javanoo6/formatter/Main.java#L49)
  - [`IdeaFormatterStarter.java:231-235`](../formatter-intellij-plugin/src/main/java/com/github/javanoo6/formatter/plugin/IdeaFormatterStarter.java#L231-L235), [`260-274`](../formatter-intellij-plugin/src/main/java/com/github/javanoo6/formatter/plugin/IdeaFormatterStarter.java#L260-L274)
- **Details:** `<file>` is documented as *"Source files or directories to process."* However, `PsiManager.findFile(vf)` returns `null` for directories and skips them; with an external `--editorconfig`, `createRemappedWorkspace` attempts `Files.createLink` / `Files.copy` on the directory and fails.
- **Recommendation:** Either walk directories recursively to collect supported files, or update the CLI description and explicitly reject directories with a clear error.

### 2.3 Non-existent input files and `--engine-dir` silently succeed or fall back
- **Locations:**
  - [`IdeaFormatterStarter.java:262-266`](../formatter-intellij-plugin/src/main/java/com/github/javanoo6/formatter/plugin/IdeaFormatterStarter.java#L262-L266)
  - [`FormatterLauncher.java:215-217`](../formatter-cli/src/main/java/com/github/javanoo6/formatter/FormatterLauncher.java#L215-L217)
- **Details:**
  - Missing source files log `SKIP (VirtualFile not found)` to stderr (hidden in the daemon log file) and return `OK` (exit code `0`). When combined with an external `--editorconfig`, `Files.copy` throws `NoSuchFileException` and exits `1`, making behavior inconsistent.
  - Passing a non-existent `--engine-dir` silently ignores the flag and falls back to `./engine` or bundled extraction.
- **Recommendation:** Validate that input paths and explicit `--engine-dir` / `--editorconfig` paths exist and return a non-zero exit code on invalid inputs.

### 2.4 Unbounded retry loop on `IndexNotReadyException` / dumb mode
- **Location:** [`IdeaFormatterStarter.java:185-202`](../formatter-intellij-plugin/src/main/java/com/github/javanoo6/formatter/plugin/IdeaFormatterStarter.java#L185-L202)
- **Details:** `while (true)` retries indefinitely if `dumbService.isDumb()` or `IndexNotReadyException` occurs. A persistent failure wedges the daemon until the client times out.
- **Recommendation:** Add a bounded retry limit (e.g., 10 attempts) and propagate the exception if exhausted.

### 2.5 Daemon concurrency, timeout, and error-parsing bugs
- **Locations:**
  - [`FormatterLauncher.java:85-96`](../formatter-cli/src/main/java/com/github/javanoo6/formatter/FormatterLauncher.java#L85-L96), [`150-171`](../formatter-cli/src/main/java/com/github/javanoo6/formatter/FormatterLauncher.java#L150-L171)
  - [`IdeaFormatterStarter.java:98-100`](../formatter-intellij-plugin/src/main/java/com/github/javanoo6/formatter/plugin/IdeaFormatterStarter.java#L98-L100), [`115-139`](../formatter-intellij-plugin/src/main/java/com/github/javanoo6/formatter/plugin/IdeaFormatterStarter.java#L115-L139)
- **Details:**
  - **Startup race:** Two simultaneous CLI invocations with no running daemon both call `startDaemon()`, launching two IntelliJ JVMs sharing the same `configDir`, `systemDir`, `logFile`, and `portFile`.
  - **Orphaned daemon on slow batches:** A fixed 60s `soTimeout` treats slow formatting batches as a dead daemon, deletes the live daemon's port file, and spawns a second daemon on the same directories.
  - **No server read timeout:** `runDaemon` is single-threaded and does not call `client.setSoTimeout(...)`; a stalled client blocks all subsequent requests indefinitely.
  - **Error parsing:** `response.startsWith("ERR")` followed by `response.substring(4)` throws `StringIndexOutOfBoundsException` if the response is `"ERR"`, causing the catch block to delete the live daemon's port file. Multi-line exception messages are truncated by `in.readLine()`, and `null` messages print `null` without the exception class name.

### 2.6 `RemappedWorkspace` error handling, permission loss, and link leaks
- **Location:** [`IdeaFormatterStarter.java:210-254`](../formatter-intellij-plugin/src/main/java/com/github/javanoo6/formatter/plugin/IdeaFormatterStarter.java#L210-L254), [`327-341`](../formatter-intellij-plugin/src/main/java/com/github/javanoo6/formatter/plugin/IdeaFormatterStarter.java#L327-L341)
- **Details:**
  - `cleanup()` catches and ignores all exceptions (`catch (Exception ignored)`): if cross-filesystem copy-back fails, the CLI still returns exit code `0` while the original file remains unmodified.
  - `Files.copy(..., REPLACE_EXISTING)` on copy-back does not preserve POSIX permissions, which can strip executable bits (`0755`) from shell scripts when `--editorconfig` is on a different filesystem.
  - If `createRemappedWorkspace()` fails mid-loop on file *N*, temporary `ideaformatter-link-*` files already created in `editorConfigDir` for files `0..N-1` are leaked.
  - `if (prefix.length() < 3)` on line 250 is dead code (`"ideaformatter-link-"` is always 19 chars).

### 2.7 `ShellFormatter` cleanup bug and EDT write-lock contention
- **Locations:**
  - [`ShellFormatter.java:66-73`](../formatter-intellij-plugin/src/main/java/com/github/javanoo6/formatter/plugin/ShellFormatter.java#L66-L73)
  - [`IdeaFormatterStarter.java:190-196`](../formatter-intellij-plugin/src/main/java/com/github/javanoo6/formatter/plugin/IdeaFormatterStarter.java#L190-L196)
- **Details:**
  - Calling `process.destroyForcibly().waitFor()` inside `finally` throws `InterruptedException` if the thread was interrupted, skipping deletion of the `formatter-shfmt-*` temporary directory and masking the original exception.
  - `ShellFormatter.format()` executes an external process (up to 30s timeout) synchronously while holding IntelliJ's EDT global write lock.

---

## 3. Build, Packaging & Cross-Platform Issues

### 3.1 Undeclared inter-module Maven dependencies and unused dependency
- **Locations:**
  - [`formatter-intellij-plugin/pom.xml:28-31`](../formatter-intellij-plugin/pom.xml#L28-L31)
  - [`minimal-jar-builder/pom.xml:51-55`](../minimal-jar-builder/pom.xml#L51-L55), [`172-185`](../minimal-jar-builder/pom.xml#L172-L185)
  - [`formatter-cli/pom.xml:27`](../formatter-cli/pom.xml#L27), [`45-46`](../formatter-cli/pom.xml#L45-L46)
- **Details:**
  - `minimal-jar-builder` compiles `../formatter-intellij-plugin` via Ant, and `formatter-cli` copies `../minimal-jar-builder/target/formatter-engine.zip` via Ant, without declaring Maven `<dependency>` edges. Parallel Maven builds (`mvn -T 1C package`) can fail.
  - `minimal-jar-builder/pom.xml` pulls in an unused `org.jetbrains.kotlin:kotlin-compiler:1.9.0` dependency (~50 MB).
  - `formatter-cli/pom.xml:45-46` has a stale comment stating `failonerror="false"`, whereas lines 64–67 fail the build when the engine ZIP is missing.

### 3.2 `--engine-dir` collides on the same daemon port
- **Location:** [`FormatterLauncher.java:135-138`](../formatter-cli/src/main/java/com/github/javanoo6/formatter/FormatterLauncher.java#L135-L138), [`397-408`](../formatter-cli/src/main/java/com/github/javanoo6/formatter/FormatterLauncher.java#L397-L408)
- **Details:** `daemonPortFile()` is keyed solely on the JAR's `lastModifiedTime`, ignoring `--engine-dir`. Invocations with different `--engine-dir` values connect to the wrong daemon.
- Also note: `cacheKey()` already starts with `intellij-formatter-engine-`, resulting in doubled filenames like `intellij-formatter-daemon-intellij-formatter-engine-<ts>.port`.

### 3.3 Minor cross-platform rough edges
- **Location:** [`FormatterLauncher.java:292`](../formatter-cli/src/main/java/com/github/javanoo6/formatter/FormatterLauncher.java#L292), [`304`](../formatter-cli/src/main/java/com/github/javanoo6/formatter/FormatterLauncher.java#L304), [`329`](../formatter-cli/src/main/java/com/github/javanoo6/formatter/FormatterLauncher.java#L329)
- **Details:**
  - Linux-only `--add-opens` (`com.sun.java.swing.plaf.gtk`, `sun.awt.X11`) are emitted unconditionally on macOS and Windows (producing JDK warnings on stderr).
  - `os.arch` is compared case-sensitively (unlike `ShellFormatter.java:84`).

---

## 4. Maintenance, Docs & Test Gaps

- **IDE library helper script:** [`scripts/generate_intellij_idea_dist_library.sh`](../scripts/generate_intellij_idea_dist_library.sh#L26-L43) omits `plugins/sh/lib`, leaving `com.intellij.sh.psi.ShFile` unresolved when editing in IntelliJ IDEA.
- **Engine verifier:** [`minimal-jar-builder/.../Main.java`](../minimal-jar-builder/src/main/java/com/github/javanoo6/formatter/Main.java#L15-L25) only checks core platform + Markdown classes (not Python, YAML, or Shell).
- **Outdated architecture doc:** [`docs/Architecture-Flow-Diagram.md`](Architecture-Flow-Diagram.md) still references `IDEA_FORMATTER_HOME`, `idea-code-formatter.jar`, `idea-format`, and `<applicationStarter ... internal="true"/>`, and omits daemon mode, `ShellFormatter`, `RemappedWorkspace`, and `DumbService` retries.
- **Unused SSH submodule:** [`.gitmodules`](../.gitmodules) points to `git@github.com:JetBrains/intellij-community.git`, which is unused by the build and breaks HTTPS `git submodule update --init`.
- **Inconsistent versioning:** `1.0-SNAPSHOT` in `pom.xml`, `1.0` in `Main.java` and `plugin.xml`, `0.0.8` in `CHANGELOG.md` and git tags.
- **Suggested regression tests:**
  - Paths with spaces in both daemon and `--no-daemon` modes.
  - Non-existent files and directory arguments (expected non-zero exit).
  - Cross-filesystem `--editorconfig` copy-back preserving executable bits on `.sh` files.
  - Concurrent daemon startup (two simultaneous CLI invocations).
