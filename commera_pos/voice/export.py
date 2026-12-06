import io
import pathlib
import shutil
import zipfile

import frappe
from frappe import _
from frappe.utils import cstr, flt, get_datetime, getdate, nowdate

from commera_pos.install import POS_MANAGER_ROLE
from commera_pos.voice.review import QTY_PRECISION, VOICE_LOG_DOCTYPE

EXPORT_ROLES = (POS_MANAGER_ROLE, "System Manager")
SOURCES = ("Voice", "Photo")
MEDIA_FIELDS = {"Voice": "audio", "Photo": "photo"}
LOG_FIELDS = [
	"name",
	"source",
	"creation",
	"status",
	"pos_profile",
	"bill",
	"sales_invoice",
	"transcript",
	"lines",
	"corrections",
	"final_lines",
	"comparison",
	"photo_model",
	"photo_call",
	"ai_model",
	"ai_call",
	"audio",
	"photo",
	"audio_deleted_on",
]
INVOICE_ITEM_FIELDS = [
	"parent",
	"item_code",
	"item_name",
	"qty",
	"uom",
	"rate",
	"conversion_factor",
	"stock_qty",
	"stock_uom",
	"stock_uom_rate",
]


def export_test_set(folder: str | None = None, since: str | None = None, source: str | None = None) -> str:
	frappe.only_for(EXPORT_ROLES)
	export_folder = pathlib.Path(folder or frappe.get_site_path("private", "voice_testset", nowdate()))
	export_folder = export_folder.expanduser().resolve()
	export_folder.mkdir(parents=True, exist_ok=True)

	def write_file(relative_path: str, content: bytes):
		path = export_folder / relative_path
		path.parent.mkdir(parents=True, exist_ok=True)
		path.write_bytes(content)

	voice_logs = get_billed_logs(since, source)
	for voice_log in voice_logs:
		shutil.rmtree(export_folder / voice_log.name, ignore_errors=True)
	write_test_set(write_file, voice_logs)
	return str(export_folder)


@frappe.whitelist(methods=["GET"])
def download_test_set(since: str | None = None, source: str | None = None) -> None:
	frappe.only_for(EXPORT_ROLES)
	buffer = io.BytesIO()
	with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
		write_test_set(archive.writestr, get_billed_logs(since, source))
	frappe.local.response.filename = f"voice-testset-{frappe.local.site}-{nowdate()}.zip"
	frappe.local.response.filecontent = buffer.getvalue()
	frappe.local.response.type = "download"


def write_test_set(write_file, voice_logs: list[dict]):
	expected_by_invoice = get_expected_lines({voice_log.sales_invoice for voice_log in voice_logs})
	media_by_log = get_media_files([voice_log.name for voice_log in voice_logs])
	logs_per_invoice = {}
	for voice_log in voice_logs:
		logs_per_invoice.setdefault(voice_log.sales_invoice, []).append(voice_log.name)

	index = []
	for voice_log in voice_logs:
		media_name = write_media(write_file, voice_log, media_by_log.get(voice_log.name))
		order = format_order(
			voice_log,
			expected_by_invoice.get(voice_log.sales_invoice, []),
			logs_per_invoice[voice_log.sales_invoice],
			media_name,
		)
		write_file(f"{voice_log.name}/order.json", frappe.as_json(order).encode())
		index.append(
			{
				key: order[key]
				for key in (
					"id",
					"source",
					"created",
					"sales_invoice",
					"logs_on_bill",
					"media",
					"media_missing",
				)
			}
		)
	write_file(
		"index.json",
		frappe.as_json(
			{"site": frappe.local.site, "exported_on": cstr(get_datetime()), "orders": index}
		).encode(),
	)


def get_billed_logs(since: str | None, source: str | None) -> list[dict]:
	filters = {"sales_invoice": ["is", "set"]}
	if since:
		filters["creation"] = [">=", getdate(since)]
	if source:
		if source not in SOURCES:
			frappe.throw(_("Source must be Voice or Photo."))
		filters["source"] = source
	return frappe.get_list(VOICE_LOG_DOCTYPE, filters=filters, fields=LOG_FIELDS, order_by="creation asc")


def get_expected_lines(sales_invoices: set[str]) -> dict[str, list[dict]]:
	if not sales_invoices:
		return {}
	expected_by_invoice = {}
	for item in frappe.get_all(
		"Sales Invoice Item",
		filters={"parenttype": "Sales Invoice", "parent": ["in", list(sales_invoices)]},
		fields=INVOICE_ITEM_FIELDS,
		order_by="idx asc",
	):
		expected_by_invoice.setdefault(item.parent, []).append(
			{
				"item_code": item.item_code,
				"item_name": item.item_name,
				"qty": flt(item.stock_qty, QTY_PRECISION),
				"uom": item.stock_uom,
				"rate": flt(item.stock_uom_rate),
				"billed_qty": flt(item.qty, QTY_PRECISION),
				"billed_uom": item.uom,
				"billed_rate": flt(item.rate),
				"conversion_factor": flt(item.conversion_factor),
			}
		)
	return expected_by_invoice


def get_media_files(log_names: list[str]) -> dict[str, list[dict]]:
	if not log_names:
		return {}
	media_by_log = {}
	for file in frappe.get_all(
		"File",
		filters={"attached_to_doctype": VOICE_LOG_DOCTYPE, "attached_to_name": ["in", log_names]},
		fields=["*"],
	):
		media_by_log.setdefault(file.attached_to_name, []).append(file)
	return media_by_log


def write_media(write_file, voice_log, files: list[dict] | None) -> str | None:
	fieldname = MEDIA_FIELDS.get(voice_log.source, "audio")
	file_url = voice_log.get(fieldname)
	file = next((file for file in files or [] if file.file_url == file_url), None) if file_url else None
	if not file:
		return None
	extension = pathlib.Path(cstr(file.file_name or file_url)).suffix.lower() or ".bin"
	media_name = f"{fieldname}{extension}"
	try:
		content = frappe.get_doc({**file, "doctype": "File"}).get_content()
	except (OSError, frappe.ValidationError):
		frappe.log_error(
			title=f"Voice test set: file of {voice_log.name} could not be read",
			reference_doctype=VOICE_LOG_DOCTYPE,
			reference_name=voice_log.name,
		)
		return None
	write_file(f"{voice_log.name}/{media_name}", content if isinstance(content, bytes) else content.encode())
	return media_name


def format_order(
	voice_log, expected_lines: list[dict], logs_on_bill: list[str], media_name: str | None
) -> dict:
	photo_call = frappe.parse_json(voice_log.photo_call) if voice_log.photo_call else None
	return {
		"id": voice_log.name,
		"source": voice_log.source,
		"created": cstr(voice_log.creation),
		"status": voice_log.status,
		"pos_profile": voice_log.pos_profile,
		"bill": voice_log.bill,
		"sales_invoice": voice_log.sales_invoice,
		"logs_on_bill": logs_on_bill,
		"media": media_name,
		"media_missing": not media_name,
		"media_deleted_on": cstr(voice_log.audio_deleted_on) or None,
		"transcript": voice_log.transcript,
		"photo_model": voice_log.photo_model,
		"photo_rows": (photo_call or {}).get("rows"),
		"photo_call": photo_call,
		"ai_model": voice_log.ai_model,
		"ai_call": frappe.parse_json(voice_log.ai_call) if voice_log.ai_call else None,
		"lines": frappe.parse_json(voice_log.lines or "[]"),
		"corrections": frappe.parse_json(voice_log.corrections or "[]"),
		"final_lines": frappe.parse_json(voice_log.final_lines or "[]"),
		"comparison": frappe.parse_json(voice_log.comparison or "[]"),
		"expected_lines": expected_lines,
	}
