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
