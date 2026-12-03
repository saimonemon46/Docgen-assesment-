# Changes

## Bug Fixes

### 1. Server fails to start due to wrong `docxtpl` import
- **Where:** `app/services.py` (module-level import)
- **Why:** The code imported `from docx_tpl import DocxTemplate`, but the installed package name (per `requirements.txt`) is `docxtpl` without an underscore, causing `ModuleNotFoundError` at startup.
- **How:** Changed the import to `from docxtpl import DocxTemplate`.

### 2. Document total omits last item and suffers from float precision errors
- **Where:** `app/utils.py` — `calculate_total()`
- **Why:** The loop used `range(len(items) - 1)`, which skipped the last item, and summed Python `float` values directly, producing binary floating-point artifacts (e.g., `0.1 + 0.2 == 0.30000000000000004`).
- **How:** Replaced the loop with `Decimal(str(item["amount"]))` summation over all `items` and returned `float(total)`.

### 3. Formatted amounts drop decimal places (paisa)
- **Where:** `app/utils.py` — `format_amount()`
- **Why:** Casting with `int(amount)` truncated fractional cents/paisa, turning `1500.5` into `'1,500'` and `25000` into `'25,000'` instead of two decimal places.
- **How:** Updated the format string to `f"{Decimal(str(amount)):,.2f}"` so amounts always display with thousand separators and two decimal places.

### 4. Wrong month rendered in formatted dates
- **Where:** `app/utils.py` — `format_date()`
- **Why:** `d.strftime("%d/%M/%Y")` used `%M` (minutes, producing `00`) instead of `%m` (month).
- **How:** Changed the format string to `d.strftime("%d/%m/%Y")`.

### 5. Crash when optional `address` is `None` or omitted
- **Where:** `app/services.py` — `build_context()`
- **Why:** `data["address"].strip()` assumed `address` is always a string, raising `AttributeError` when `address` was `None`.
- **How:** Changed it to `(data.get("address") or "").strip()` so missing/`None` addresses safely default to `""`.

### 6. Applicant name and file path swapped in `/documents`
- **Where:** `app/db.py` — `save_document()`
- **Why:** The `INSERT` column list was `(applicant_name, file_path, total_amount, created_at)`, but the parameter tuple passed `(file_path, applicant_name, ...)`, swapping the two values in the database.
- **How:** Corrected the parameter order to `(applicant_name, file_path, total_amount, datetime.now().isoformat())`.

### 7. Non-ASCII (Bangla) names produce `.docx` and overwrite each other
- **Where:** `app/utils.py` — `safe_filename()`
- **Why:** `re.sub(r"[^A-Za-z0-9]+", "_", applicant_name)` stripped all non-ASCII characters, leaving an empty string for Bangla names (`".docx"`) and causing different applicants to overwrite the same file.
- **How:** Fallback to `"document"` when the sanitized ASCII name is empty and append a short unique `uuid.uuid4().hex[:8]` suffix so every generated file has a non-empty, unique `.docx` filename.

### 8. Empty Amount column in generated Word documents
- **Where:** `templates/application_template.docx` (`word/document.xml` fee table)
- **Why:** The template had a typo `{{ item.amount_dispaly }}` instead of `{{ item.amount_display }}`, so Jinja2 rendered an empty string for each item's amount.
- **How:** Fixed the template variable name to `{{ item.amount_display }}`.

### 9. Applicant data (`remarks`) leaks across requests due to mutable default argument
- **Where:** `app/services.py` — `build_context()`
- **Why:** `def build_context(data, context={}):` used a mutable default dictionary, which Python shares across all calls. Optional fields like `remarks` set during one request remained in `context` and leaked into subsequent requests that did not include `remarks`.
- **How:** Changed the signature to `def build_context(data, context=None):` and initialized `context = {}` inside the function when `context is None`.

### 10. SQL injection and crash on apostrophes in `search_documents()`
- **Where:** `app/db.py` — `search_documents()`
- **Why:** The query interpolated `name` directly with an f-string (`LIKE '%{name}%'`), exposing the endpoint to SQL injection and crashing with `sqlite3.OperationalError` on names containing apostrophes (such as `"Sean O'Brien"`).
- **How:** Replaced string interpolation with a parameterized query (`WHERE applicant_name LIKE ?`, `(f"%{name}%",)`).

## Part 3: Feature Extensions

### 1. Optional `reference_number` field
- **Where:** `app/models.py` (`ApplicationRequest`), `app/services.py` (`build_context`), `templates/application_template.docx`
- **What:** Added optional `reference_number: Optional[str] = None` to `ApplicationRequest`, populated `context["reference_number"]` in `build_context()` only when non-empty, and added a paragraph-level conditional block (`{%p if reference_number %}` / `Reference No: {{ reference_number }}` / `{%p endif %}`) directly under `Applicant Name` in `application_template.docx` so omitted reference numbers produce no empty line or `"None"`.

### 2. Optional `currency` field (default `"BDT"`)
- **Where:** `app/models.py` (`ApplicationRequest`), `app/services.py` (`build_context`), `templates/application_template.docx`
- **What:** Added optional `currency: str = "BDT"` to `ApplicationRequest` and normalized `context["currency"] = (data.get("currency") or "BDT").strip().upper()` in `build_context()`. Updated the Word template fee table to render `{{ currency }} {{ item.amount_display }}` and `{{ currency }} {{ total_display }}` so every amount in the document includes the currency (e.g., `BDT 1,500.00` or `USD 15.75`) while keeping `format_amount()`, `amount_display`, and `total_display` backward-compatible with all existing tests.

### 3. Strict input validation (HTTP 422)
- **Where:** `app/models.py` (`Item`, `ApplicationRequest`)
- **What:** Added Pydantic v2 field constraints and validators ensuring `items` is non-empty (`min_length=1`), every `Item.amount` is finite and strictly greater than 0 (`gt=0`, `allow_inf_nan=False`), `applicant_name` and `Item.description` are non-blank, and `application_date` is a real calendar date in strict `YYYY-MM-DD` format and not in the future. Invalid payloads (including `sample_data/request_invalid.json`) now return HTTP 422 with clear validation messages instead of HTTP 500 or broken documents.

### 4. `application_date` storage, automatic DB migration, and SQL monthly report
- **Where:** `app/db.py` (`init_db`, `save_document`, `monthly_report`), `app/main.py` (`generate`, `reports_monthly`)
- **What:**
  - Added `application_date` (`YYYY-MM-DD`) column to the `documents` table and updated `save_document()` (with backward-compatible default `application_date=None`) and `POST /generate` to persist `request.application_date`.
  - Updated `init_db()` to inspect `PRAGMA table_info(documents)` on startup and automatically `ALTER TABLE documents ADD COLUMN application_date TEXT` plus backfill existing rows from `substr(created_at, 1, 10)` so `legacy_documents.db` upgrades seamlessly without losing data.
  - Added `monthly_report(year)` using SQL `GROUP BY substr(application_date, 1, 7)`, `COUNT(*)`, and `ROUND(SUM(total_amount), 2)` and exposed it at `GET /reports/monthly?year=<YYYY>`.

### 5. Document download endpoint (`GET /documents/{id}/download`)
- **Where:** `app/main.py` (`download_document`)
- **What:** Added `GET /documents/{doc_id}/download` using `FileResponse` with the `.docx` MIME type and filename. Returns HTTP 404 when the document `id` does not exist in SQLite or when the `.docx` file is missing on disk.

### 6. XML autoescape & automated tests for Part 3 features
- **Where:** `app/services.py` (`render_document`), `tests/test_features.py`
- **What:** Enabled `doc.render(context, autoescape=True)` so XML special characters (e.g., `&`, `<`, `>`) in applicant data cannot corrupt generated `.docx` files, and added automated tests covering `reference_number`, `currency`, HTTP 422 validation, legacy DB migration, `GET /reports/monthly`, and `GET /documents/{id}/download`.

## Bonus

### 1. Optional PDF generation in `POST /generate`
- **Where:** `app/main.py` (`generate`), `app/services.py` (`convert_to_pdf`)
- **What:** Added optional query parameter `pdf: bool = False` to `POST /generate`. When `pdf=true`, it calls `convert_to_pdf(file_path)` (using LibreOffice headless with an isolated temporary `-env:UserInstallation` profile and safe `CalledProcessError` handling) and includes `"pdf_path"` in the JSON response while keeping the default response unchanged when `pdf=false`.

### 2. AI-generated Summary paragraph (Groq LLM + fallback)
- **Where:** `app/services.py` (`_get_env_value`, `generate_summary`, `build_context`), `templates/application_template.docx`
- **What:** Added `generate_summary()` to produce a concise 1–2 sentence summary via Groq's Chat Completions API using `GROQ_API_KEY` and `GROQ_MODEL` read strictly from the environment or gitignored `.env` file (never hardcoded or logged). When no key is set or the API call fails, it safely falls back to a deterministic summary string. Added `Summary: {{ summary }}` to `application_template.docx`.

### 3. Legacy database data quality analysis & safe repair script
- **Where:** `sample_data/legacy_documents.db` (analysis), `scripts/repair_legacy_db.py` (one-time repair tool)
- **Issues found in `legacy_documents.db`:**
  1. **Swapped columns (IDs 1–6):** Due to the old `save_document()` parameter-order bug, every legacy row has the file path stored in `applicant_name` (e.g., `'output/Tanvir_Ahmed.docx'`) and the applicant's name stored in `file_path` (e.g., `'Tanvir Ahmed'`).
  2. **Empty filename for Bangla name (ID 4):** `'রহিম উদ্দিন'` was recorded with path `'output/.docx'` because `safe_filename()` previously stripped all non-ASCII characters.
  3. **Float precision artifact (ID 5):** `'Nusrat Jahan'` has `total_amount = 0.30000000000000004` due to binary float addition.
- **How addressed:** Added an idempotent, transactional repair script (`scripts/repair_legacy_db.py`) supporting `--dry-run` and automatic timestamped `.bak` backups before updating swapped columns, `output/.docx` paths (`output/legacy_<id>.docx`), and unrounded `total_amount` values.
