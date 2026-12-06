# Core Platform Modules (Compact Map)

Supplemental module map for `core/` modules not auto-compiled from `sample_shop_app/`.

## `core.repo_ingestor` (M1 External Repo & Snippet Ingestor)

- **File:** `core/repo_ingestor.py`
- **Purpose:** Safe external repository and Python snippet ingestor with TTL cleanup, strict input/URL allowlists, clone caps, symlink-escape rejection, AST summary extraction, and import dependency classification.
- **Constants:**
  - `DEFAULT_INGEST_ROOT` (`/tmp/fb_ingest`), `DEFAULT_TTL_SECONDS` (`1800`)
  - `MAX_SNIPPET_BYTES` (`200 KB`), `MAX_WORKSPACE_BYTES_NO_GIT` (`15 MB`), `MAX_WORKSPACE_BYTES_TOTAL` (`25 MB`), `MAX_PYTHON_FILES` (`60`)
- **Models & Functions:**
  - `class IngestionResult(BaseModel)` — JSON-serializable payload (`workspace_id`, `source_type`, `workspace_path`, `runnable_files`, `skipped_files`, `ast_summary`, `detected_dependencies`, `warnings`, `cleaned_stale_count`).
  - `def cleanup_stale_workspaces(base_dir: Path | str | None = None, max_age_seconds: int = 1800) -> int` — Safely delete stale `ws_*` directories older than TTL.
  - `def ingest_code_snippet(code: str, filename: str = "snippet.py", base_dir: Path | str | None = None) -> IngestionResult` — Validate filename (`^[A-Za-z_][A-Za-z0-9_]*\.py$`), non-empty size (`<= 200 KB`), and `ast.parse`; initialize local Git repo (`"chore: baseline snippet"`); analyze workspace.
  - `def ingest_github_repo(repo_url: str, base_dir: Path | str | None = None, timeout_seconds: int = 15) -> IngestionResult` — Validate strict `https://github.com/<owner>/<repo>[.git]` allowlist, shallow-clone (`--depth 1`, `--single-branch`, `--no-recurse-submodules`, `GIT_TERMINAL_PROMPT=0`), enforce size/file caps, and analyze workspace.
  - `def analyze_workspace(workspace_dir: Path | str, source_type: Literal["snippet", "github"] = "github", workspace_id: str | None = None, cleaned_stale_count: int = 0) -> IngestionResult` — Reject symlink escapes, enforce 60-file cap, extract top-level classes/functions, and classify imports (`stdlib`, `local_module`, `installed_runtime`, `missing_third_party`).

## `core.api` (M1 & M2 Endpoints)

- `POST /api/ingest/snippet` — Accepts `{"filename": "pricing.py", "code": "..."}`; returns `IngestionResult` (`200`) or HTTP `400` on validation/syntax error.
- `POST /api/ingest/github` — Accepts `{"repo_url": "https://github.com/owner/repo"}`; returns `IngestionResult` (`200`), HTTP `400` on invalid URL or cap violation, or HTTP `504` on clone timeout.
- `POST /api/v1/verify-external` — Accepts `VerifyExternalRequest` (`repo_url` OR inline `code` + `test_code` + `patch_diff`/`patched_code`/`patched_files`); returns `VerificationComponentReport` (`200`), HTTP `400` on invalid input/unsafe patch path, or HTTP `504` on execution/clone timeout.

## `core.verification_guard` (M2 Dual Verification Engine)

- **File:** `core/verification_guard.py`
- **Purpose:** Executes the M2 Dual Verification pipeline (**Bug-Proof Gate** + **AST Mutation Test Guard**) inside an isolated temporary workspace managed by a teardown-guaranteed context manager.
- **Models & Functions:**
  - `class VerifyExternalRequest(BaseModel)` — Validates mutually exclusive source (`repo_url` vs inline `code`), `test_code`, patch payload (`patch_diff` | `patched_code` | `patched_files`), `min_kill_rate`, `max_mutants`, `timeout_seconds`, and `clone_timeout_seconds`.
  - `class VerificationComponentReport(BaseModel)` — Structured JSON telemetry (`stage`, `status`, `bug_reproduced`, `post_patch_pass`, `mutation_kill_rate`, `surviving_mutants`, `duration_ms`, `cleanup_ok`, plus `total_mutants`, `killed_mutants`, `error_code`, `message`).
  - `def generate_verification_mutants(source_code: str, preferred_lines: set[int] | None = None, max_mutants: int = 10)` — Generates deterministic boundary (`<`/`<=`, `>`/`>=`, `==`/`!=`, `is`/`is not`), boolean (`True`/`False`, `and`/`or`), and arithmetic (`+`/`-`, `*`/`/`, `//`, `%`) AST mutants.
  - `def verify_external_submission(request: VerifyExternalRequest, base_dir: Path | str | None = None) -> VerificationComponentReport` — Runs unpatched reproducer (must fail), applies path-validated patch, re-runs pytest (must pass), injects AST mutants, and verifies `cleanup_ok` in `finally`.
