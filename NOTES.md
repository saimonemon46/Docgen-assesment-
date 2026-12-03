# Application Document Generator — Request Flow & Design Risks

1. **Request & Validation:** A `POST /generate` request hits `generate()` in `app/main.py`, where FastAPI validates the JSON body against `ApplicationRequest` (`app/models.py`) and converts it with `model_dump()`.
2. **Context Building:** `build_context()` in `app/services.py` normalizes fields and calls helpers in `app/utils.py` (`format_date`, `format_amount`, `calculate_total`) to compute display values and totals.
3. **Document Rendering:** `render_document()` loads `templates/application_template.docx` via `DocxTemplate`, renders the context, and writes the `.docx` file to `output/` using `safe_filename()`.
4. **Persistence & Response:** `db.save_document()` (`app/db.py`) inserts a record into `documents.db` (initialized at startup via `db.init_db()`) and `/generate` returns the new `id`, `file_path`, and `total`.
5. **Risk — Shared State & Crashes:** `build_context(data, context={})` uses a mutable default dict that leaks fields (like `remarks`) across requests, `address.strip()` crashes on `None`, and `from docx_tpl` breaks startup.
6. **Risk — Data Integrity & Security:** `save_document()` swaps `applicant_name` and `file_path` in SQL `VALUES`, `search_documents()` has a SQL injection vulnerability via f-string interpolation, and `safe_filename()` strips non-ASCII characters causing filename collisions/overwrites.
7. **Risk — Financial & Date Accuracy:** `calculate_total()` skips the last item and uses float math, `format_amount()` truncates decimals via `int()`, `format_date()` uses `%M` (minutes) instead of `%m` (month), and there is no validation on negative amounts, empty `items`, or invalid/future dates.
8. **Risk — Atomicity:** Writing the `.docx` file and inserting the SQLite row are not atomic; a failure in one leaves an orphan file or missing record, and concurrent requests with the same name overwrite the same output file.
