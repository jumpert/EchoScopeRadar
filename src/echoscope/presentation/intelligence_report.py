"""Executive findings and evidence sections, from immutable report bundles."""

import asyncio
from datetime import datetime, timedelta
from html import escape
from io import BytesIO

from aiohttp import web
from reportlab.graphics.shapes import Drawing, Line, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import (
    KeepTogether,
    LongTable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    TableStyle,
)
from sqlalchemy import select

from echoscope.application.intelligence import build_bundle, validate_synthesis
from echoscope.domain.models import utcnow
from echoscope.storage import relational_schema as db

from .report import KINDS, LEVELS, REVIEWS, report_link


def bar_chart(items, width, *, maximum=6):
    rows = items[:maximum]
    height = max(30, len(rows) * 30)
    drawing = Drawing(width, height)
    peak = max((r["value"] for r in rows), default=1) or 1
    label_width = min(180, width * 0.42)
    for index, row in enumerate(rows):
        y = height - index * 30 - 19
        label = str(row["label"])
        label = label if len(label) < 31 else label[:28] + "..."
        drawing.add(String(0, y, label, fontName="Helvetica", fontSize=9))
        size = (width - label_width - 48) * row["value"] / peak
        drawing.add(
            Rect(
                label_width, y - 2, size, 12, fillColor=colors.HexColor("#087684"), strokeColor=None
            )
        )
        drawing.add(
            String(label_width + size + 7, y, str(row["value"]), fontName="Helvetica", fontSize=9)
        )
    return drawing


def timeline_chart(items, width):
    drawing = Drawing(width, 110)
    if not items:
        return drawing
    drawing.add(Line(22, 22, width - 10, 22, strokeColor=colors.HexColor("#b8c5cd")))
    peak = max((r["value"] for r in items), default=1) or 1
    points = [
        (22 + i * (width - 35) / max(1, len(items) - 1), 25 + 65 * r["value"] / peak)
        for i, r in enumerate(items)
    ]
    for a, b in zip(points, points[1:]):
        drawing.add(Line(*a, *b, strokeColor=colors.HexColor("#087684"), strokeWidth=2))
    for index in sorted({0, len(items) // 2, len(items) - 1}):
        x, y = points[index]
        drawing.add(
            Rect(x - 2, y - 2, 4, 4, fillColor=colors.HexColor("#087684"), strokeColor=None)
        )
        drawing.add(String(max(0, min(width - 62, x - 20)), 7, items[index]["label"], fontSize=8))
    drawing.add(String(0, 91, str(peak), fontSize=8))
    return drawing


def intelligence_pdf(bundles, *, complete=False, general=False, global_total=None):
    output = BytesIO()
    doc = SimpleDocTemplate(
        output,
        pagesize=A4,
        leftMargin=43,
        rightMargin=43,
        topMargin=43,
        bottomMargin=43,
        title="EchoScope Radar - Inteligencia y evidencia",
        author="EchoScope Radar",
    )
    styles = getSampleStyleSheet()
    styles["Title"].alignment = 0
    styles["Title"].textColor = colors.HexColor("#075462")
    styles["BodyText"].fontSize = 10
    styles["BodyText"].leading = 14
    styles.add(ParagraphStyle("Evidence", parent=styles["BodyText"], fontSize=8, leading=11))
    styles.add(
        ParagraphStyle(
            "Meta",
            parent=styles["BodyText"],
            fontSize=8,
            leading=11,
            textColor=colors.HexColor("#425563"),
        )
    )

    def p(value, style="BodyText"):
        return Paragraph(escape(str(value)).replace("\n", "<br/>"), styles[style])

    def table(headers, rows, widths):
        result = LongTable(
            [[p(h, "Meta") for h in headers]] + [[p(c, "Meta") for c in row] for row in rows],
            colWidths=widths,
            repeatRows=1,
            hAlign="LEFT",
        )
        result.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e5f0f2")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                    ("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.HexColor("#c5d3d8")),
                ]
            )
        )
        return result

    story = [
        p("ECHOSCOPE RADAR / ANÁLISIS Y EVIDENCIA", "Meta"),
        Spacer(1, 12),
        p("Informe general" if general else "Informe de caso", "Title"),
    ]
    if not bundles:
        story.append(p("No hay casos para el período seleccionado."))
    if general and bundles:
        story.extend(
            [
                p(f"{global_total} publicaciones únicas en el conjunto de casos."),
                p(
                    "Una publicación puede pertenecer a varios casos. Los subtotales siguientes se superponen y no deben sumarse.",
                    "Meta",
                ),
                Spacer(1, 10),
                table(
                    ["Caso", "Publicaciones únicas", "Fuentes"],
                    [
                        [
                            b["subject"],
                            b["metrics"]["summary"]["total"],
                            b["metrics"]["summary"]["sources"],
                        ]
                        for b in bundles
                    ],
                    [doc.width - 170, 105, 65],
                ),
            ]
        )
    for index, bundle in enumerate(bundles):
        if general or index:
            story.append(PageBreak())
        stats = bundle["metrics"]
        story.extend(
            [
                p(bundle["subject"], "Title"),
                p(
                    f"Caso: {bundle['case_id']} | {bundle['start']} a {bundle['end']} | {bundle['timezone']}",
                    "Meta",
                ),
                p(
                    f"Fecha de corte: {bundle['snapshot']} | Paquete: {bundle['fingerprint'][:16]}",
                    "Meta",
                ),
                Spacer(1, 10),
                p("Hallazgos principales", "Heading2"),
            ]
        )
        for finding in bundle["local_findings"]:
            refs = (
                " [" + ", ".join(finding["references"]) + "]"
                if finding["references"]
                else " [Métricas del período]"
            )
            story.extend([p(finding["text"] + refs), Spacer(1, 5)])
        synthesis = bundle.get("approved_analysis")
        if synthesis:
            story.append(p("Síntesis revisada por el operador", "Heading2"))
            for key, label in (("facts", "Hechos"), ("inferences", "Inferencias")):
                story.append(p(label, "Heading3"))
                for finding in synthesis["response"][key]:
                    story.append(p(finding["text"] + " [" + ", ".join(finding["references"]) + "]"))
            story.append(
                p(
                    f"Proveedor: {synthesis['provider']} | Modelo: {synthesis['model']} | Aprobó: {synthesis['actor']} | {synthesis['approved_at']}",
                    "Meta",
                )
            )
            for limitation in synthesis["response"]["limitations"]:
                story.append(p(limitation, "Meta"))
        story.extend(
            [
                KeepTogether(
                    [
                        p("Evolución de publicaciones únicas", "Heading2"),
                        timeline_chart(stats["timeline"], doc.width),
                    ]
                ),
                KeepTogether(
                    [
                        p("Fuentes con más actividad", "Heading2"),
                        bar_chart(stats["sources"], doc.width),
                    ]
                ),
                KeepTogether(
                    [
                        p("Frases detectadas, incluidas revisiones históricas", "Heading2"),
                        bar_chart(stats["words"], doc.width),
                    ]
                ),
            ]
        )
        for key, label in (("kinds", "Tipo de contenido"), ("tones", "Tono estimado")):
            total = stats["summary"]["total"]
            story.append(
                KeepTogether(
                    [
                        p(label, "Heading2"),
                        table(
                            ["Categoría", "Publicaciones", f"Porcentaje sobre {total}"],
                            [
                                [
                                    KINDS.get(
                                        r["label"],
                                        {
                                            "positive": "Positivo",
                                            "negative": "Negativo",
                                            "mixed": "Mixto",
                                            "neutral": "Neutro",
                                        }.get(r["label"], r["label"]),
                                    ),
                                    r["value"],
                                    f"{r['value'] * 100 / total:.1f}%" if total else "Sin base",
                                ]
                                for r in stats[key]
                            ],
                            [doc.width - 205, 90, 115],
                        ),
                    ]
                )
            )
        evidence = bundle["evidence"]
        identities = {e["identity"] for e in evidence}
        review_counts = bundle.get("review_summary") or __import__("collections").Counter(
            e["review"] for e in evidence
        )
        story.extend(
            [
                p("Revisión y cobertura", "Heading2"),
                p(
                    f"Selección de evidencia: {len(evidence)} evaluaciones de {len(identities)} publicaciones. Estados de las evaluaciones del período: "
                    + "; ".join(f"{REVIEWS.get(k, k)}: {v}" for k, v in review_counts.items())
                ),
                p(
                    f"Eventos técnicos del período incluidos: {len(bundle['coverage'])}. La ausencia de eventos no acredita cobertura completa.",
                    "Meta",
                ),
            ]
        )
        for event in bundle["coverage"][:10]:
            label = {
                "CoverageGapDetected": "Cobertura parcial",
                "ExecutionFinished": "Ejecución finalizada",
            }.get(event["kind"], event["kind"])
            story.append(p(f"{event['at']} | {label} | {event.get('detail') or ''}", "Meta"))
        story.append(
            KeepTogether(
                [
                    p("Limitaciones", "Heading2"),
                    *[p(limitation, "Meta") for limitation in bundle["limitations"]],
                ]
            )
        )
        story.append(p("Anexo de evidencia", "Heading2"))
        shown = evidence if complete else evidence[:10]
        story.append(
            p(
                f"Se muestran {len(shown)} de {len(evidence)} evidencias seleccionadas. {bundle['evidence_omitted']} evaluaciones adicionales quedaron fuera del paquete. El detalle completo se consulta/exporta desde Base de datos.",
                "Meta",
            )
        )
        for item in shown:
            mode = {
                "capture": "Captura original",
                "retrospective": "Reevaluación retrospectiva",
                "imported_unknown": "Importación histórica",
            }.get(item["mode"], item["mode"])
            heading = [
                Spacer(1, 8),
                p(
                    f"{item['id']} | {item['source']} | {REVIEWS.get(item['review'], item['review'])}",
                    "Heading3",
                ),
                p(
                    f"Capturado: {item['captured_at']} | Evaluado: {item['evaluated_at']} | {mode}",
                    "Meta",
                ),
                p(f"Revisión: {item['revision'] or 'Procedencia histórica desconocida'}", "Meta"),
            ]
            block = heading + [p(item["text"], "Evidence")]
            if item.get("text_truncated"):
                block.append(
                    p(
                        "Texto recortado en este paquete. Consultá la versión conservada o el original.",
                        "Meta",
                    )
                )
            for match in item["matches"]:
                method = {
                    "exact": "Exacta",
                    "approved": "Variante aprobada",
                    "disguised": "Variante detectada",
                    "review": "Aproximación pendiente",
                }.get(match["method"], match["method"])
                block.append(
                    p(
                        f"{match['phrase']} | {LEVELS.get(match['severity'], match['severity'])} | {method} | posiciones {match['start']}:{match['end']} | regla {match['rule_revision']}",
                        "Meta",
                    )
                )
            if item["url"]:
                block.append(
                    report_link(item["url"], "Abrir publicación original", styles["Meta"])
                    or p("Enlace no disponible", "Meta")
                )
            story.append(KeepTogether(block))

    def footer(canvas, document):
        canvas.setStrokeColor(colors.HexColor("#a9bdc5"))
        canvas.line(43, 32, A4[0] - 43, 32)
        canvas.setFont("Helvetica", 8)
        canvas.drawString(43, 20, "EchoScope Radar | Análisis sustentado en evidencia")
        canvas.drawRightString(A4[0] - 43, 20, f"Página {document.page}")

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return output.getvalue()


async def export_intelligence_report(state, fields):
    store = state.service.store
    cases = await store.cases()
    if fields.case_id:
        cases = [c for c in cases if c["id"] == fields.case_id]
        if not cases:
            raise ValueError("El caso no existe en este espacio.")
    snapshot = utcnow()
    bundles = []
    async with store.consistent_read():
        approved = {}
        if fields.draft_ids:
            async with store.reader() as conn:
                drafts = (
                    (
                        await conn.execute(
                            select(db.analysis_drafts).where(
                                db.analysis_drafts.c.id.in_(fields.draft_ids)
                            )
                        )
                    )
                    .mappings()
                    .all()
                )
            if len(drafts) != len(set(fields.draft_ids)) or any(
                r.status != "approved" for r in drafts
            ):
                raise ValueError("Solo se pueden incorporar análisis aprobados de este espacio.")
            for draft in drafts:
                if draft.case_id in approved:
                    raise ValueError("Elegí un análisis aprobado por caso.")
                if (
                    draft.bundle["start"] != fields.start
                    or draft.bundle["end"] != fields.end
                    or draft.bundle["timezone"] != fields.timezone
                ):
                    raise ValueError(
                        "El período o la zona horaria no coincide con el análisis aprobado."
                    )
                approved[draft.case_id] = draft
            cutoffs = {draft.bundle["snapshot"] for draft in drafts}
            if len(cutoffs) != 1:
                raise ValueError(
                    "Los análisis deben compartir fecha de corte. Prepará la evidencia de todos los casos en una sola operación."
                )
            snapshot = datetime.fromisoformat(next(iter(cutoffs)))
        for case in cases:
            if case["id"] in approved:
                draft = approved[case["id"]]
                bundle = dict(draft.bundle)
                validate_synthesis(draft.response, bundle)
                bundle["approved_analysis"] = dict(draft)
            else:
                bundle = await build_bundle(
                    store, case["id"], fields.start, fields.end, fields.timezone, snapshot
                )
            bundles.append(bundle)
        if set(approved) - {c["id"] for c in cases}:
            raise ValueError("El análisis aprobado pertenece a otro caso.")
        # Consolidation must use the same cut-off. Mixed archived snapshots cannot be added.
        from echoscope.application.intelligence import bounds

        start, end = bounds(fields.start, fields.end, fields.timezone)
        global_stats = await store.metrics(
            start=start,
            end=min(end - timedelta(microseconds=1), snapshot),
            snapshot=snapshot,
            limit=100,
        )
    body = await asyncio.to_thread(
        intelligence_pdf,
        bundles,
        complete=fields.layout == "complete",
        general=fields.case_id is None,
        global_total=global_stats["summary"]["total"],
    )
    return web.Response(
        body=body,
        content_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="EchoScope-inteligencia.pdf"'},
    )
