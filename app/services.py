"""Builds the template context and renders the Word document."""

import json
import os
import shutil
import subprocess
import tempfile
import urllib.request
from pathlib import Path

from docxtpl import DocxTemplate

from app.utils import calculate_total, format_amount, format_date, safe_filename

BASE_DIR = Path(__file__).resolve().parent.parent
TEMPLATE_PATH = BASE_DIR / "templates" / "application_template.docx"
OUTPUT_DIR = BASE_DIR / "output"


def build_context(data, context=None):
    # NOTE: written in a hurry by the previous developer
    if context is None:
        context = {}
    context["applicant_name"] = data["applicant_name"].strip()
    context["address"] = (data.get("address") or "").strip()
    context["application_date"] = format_date(data["application_date"])
    if data["is_priority"] == True:
        context["is_priority"] = True
    else:
        context["is_priority"] = False
    if data.get("remarks"):
        context["remarks"] = data["remarks"]
    ref = (data.get("reference_number") or "").strip()
    if ref:
        context["reference_number"] = ref
    context["currency"] = (data.get("currency") or "BDT").strip().upper()
    
    items = []
    for item in data["items"]:
        new_item = {}
        new_item["description"] = item["description"]
        new_item["amount"] = item["amount"]
        new_item["amount_display"] = format_amount(item["amount"])
        items.append(new_item)
    context["items"] = items
    total = calculate_total(data["items"])
    context["total"] = total
    context["total_display"] = format_amount(total)
    context["item_count"] = len(data["items"])
    context["summary"] = generate_summary(context)
    return context


def _get_env_value(name, default=""):
    """Read a setting from environment or local .env without exposing secrets."""
    val = os.environ.get(name, "").strip()
    if val:
        return val
    env_path = BASE_DIR / ".env"
    if not env_path.is_file():
        return default
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        if k.strip() == name:
            return v.strip().strip("'\"") or default
    return default


def generate_summary(context):
    """Generate a short summary using Groq LLM if GROQ_API_KEY is set, else fallback text."""
    priority_text = "priority" if context.get("is_priority") else "standard"
    fallback = (
        f"Application submitted by {context['applicant_name']} on {context['application_date']} "
        f"for {context['item_count']} item(s) totaling {context['currency']} {context['total_display']} "
        f"({priority_text} processing)."
    )
    api_key = _get_env_value("GROQ_API_KEY")
    model_name = _get_env_value("GROQ_MODEL", "llama-3.1-8b-instant")
    if not api_key:
        return fallback

    prompt = (
        "Write a concise 1-2 sentence formal summary for an application fee document based on:\n"
        f"- Applicant: {context['applicant_name']}\n"
        f"- Date: {context['application_date']}\n"
        f"- Priority: {'Yes' if context.get('is_priority') else 'No'}\n"
        f"- Items ({context['item_count']}): {', '.join(i['description'] for i in context['items'])}\n"
        f"- Total: {context['currency']} {context['total_display']}\n"
        "Return only the summary paragraph."
    )
    body = json.dumps({
        "model": model_name,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.3,
        "max_tokens": 512,
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.groq.com/openai/v1/chat/completions",
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "docgen-assessment/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = data["choices"][0]["message"]["content"].strip()
        return text or fallback
    except Exception:
        return fallback


def render_document(context):
    """Fill the Word template and save it in the output folder. Returns the path."""
    OUTPUT_DIR.mkdir(exist_ok=True)
    doc = DocxTemplate(str(TEMPLATE_PATH))
    doc.render(context, autoescape=True)
    out_path = OUTPUT_DIR / safe_filename(context["applicant_name"])
    doc.save(str(out_path))
    return out_path


def convert_to_pdf(docx_path):
    """Convert a .docx file to PDF with LibreOffice (if installed). Returns the PDF path or None."""
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        return None
    try:
        with tempfile.TemporaryDirectory() as profile_dir:
            subprocess.run(
                [
                    soffice,
                    "--headless",
                    f"-env:UserInstallation=file://{profile_dir}",
                    "--convert-to",
                    "pdf",
                    "--outdir",
                    str(Path(docx_path).parent),
                    str(docx_path),
                ],
                check=True,
                capture_output=True,
            )
    except subprocess.CalledProcessError:
        return None
    pdf_path = Path(docx_path).with_suffix(".pdf")
    return pdf_path if pdf_path.exists() else None
