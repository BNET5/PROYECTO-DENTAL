import io
from xml.sax.saxutils import escape

from PIL import Image
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image as ReportImage,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from radiographs.dicom import render_dicom_preview
from radiographs.integrity import latest_record_for, verify_chain
from radiographs.models import Radiograph


def build_radiograph_report(radiograph, clinical_text=None):
    output = io.BytesIO()
    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=17 * mm,
        bottomMargin=18 * mm,
        title="Reporte experimental de radiografía",
        author="SADiR",
    )
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="ReportSubtitle",
            parent=styles["Normal"],
            alignment=TA_CENTER,
            textColor=colors.HexColor("#475569"),
            spaceAfter=12,
        )
    )
    styles.add(
        ParagraphStyle(
            name="ReportWarning",
            parent=styles["Normal"],
            backColor=colors.HexColor("#fff7ed"),
            borderColor=colors.HexColor("#fed7aa"),
            borderWidth=0.8,
            borderPadding=8,
            leading=14,
            spaceBefore=8,
            spaceAfter=10,
        )
    )
    styles.add(
        ParagraphStyle(
            name="ReportSmall",
            parent=styles["Normal"],
            fontSize=8,
            leading=11,
            textColor=colors.HexColor("#475569"),
        )
    )

    story = [
        Paragraph("SADiR · REPORTE DE ANÁLISIS EXPERIMENTAL", styles["Title"]),
        Paragraph(
            "Resultado automatizado de apoyo para revisión odontológica",
            styles["ReportSubtitle"],
        ),
    ]

    patient = radiograph.patient
    audit_record = latest_record_for(radiograph)
    details = [
        ["Paciente", f"{patient.first_name} {patient.last_name}"],
        ["Documento", patient.document_number],
        [
            "Fecha de nacimiento",
            patient.birth_date.strftime("%d/%m/%Y") if patient.birth_date else "No registrada",
        ],
        ["Tipo de radiografía", radiograph.get_radiograph_type_display()],
        ["Formato", radiograph.get_file_format_display()],
        ["Fecha del análisis", radiograph.analyzed_at.strftime("%d/%m/%Y %H:%M")],
        ["Modelo", radiograph.analysis_model_id],
        ["Hash de integridad SHA-256", audit_record.record_hash if audit_record else "No registrado"],
        ["Estado de integridad", "VERIFICADO" if verify_chain() else "ALTERADO"],
    ]
    details_table = Table(
        [
            [Paragraph(f"<b>{escape(label)}</b>", styles["Normal"]),
             Paragraph(escape(str(value)), styles["Normal"])]
            for label, value in details
        ],
        colWidths=(43 * mm, 130 * mm),
        hAlign="LEFT",
    )
    details_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#eff6ff")),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.extend(
        [
            Paragraph("Datos del estudio", styles["Heading2"]),
            details_table,
            Spacer(1, 10),
            Paragraph(
                "<b>Importante:</b> Este reporte muestra únicamente las salidas "
                "experimentales del modelo; no es un diagnóstico ni sustituye la "
                "interpretación de un odontólogo. Una lista sin señalamientos no "
                "descarta caries ni otras enfermedades. El profesional debe revisar "
                "la radiografía original y establecer la conclusión clínica.",
                styles["ReportWarning"],
            ),
            Paragraph("Señalamientos devueltos por el modelo", styles["Heading2"]),
        ]
    )

    predictions = radiograph.analysis_predictions
    if predictions:
        rows = [
            [
                Paragraph("<b>Clase del modelo</b>", styles["Normal"]),
                Paragraph("<b>Confianza del modelo</b>", styles["Normal"]),
                Paragraph("<b>Ubicación aproximada</b>", styles["Normal"]),
            ]
        ]
        for prediction in predictions:
            box = prediction.get("box", {})
            location = "No disponible"
            if box:
                location = (
                    f"centro x={box.get('x', 0):.0f}, y={box.get('y', 0):.0f}; "
                    f"tamaño {box.get('width', 0):.0f} × {box.get('height', 0):.0f}"
                )
            rows.append(
                [
                    Paragraph(escape(prediction["class"]), styles["Normal"]),
                    Paragraph(
                        f"{prediction['confidence'] * 100:.1f}% "
                        "(no equivale a probabilidad diagnóstica)",
                        styles["ReportSmall"],
                    ),
                    Paragraph(escape(location), styles["ReportSmall"]),
                ]
            )
        findings_table = Table(
            rows,
            colWidths=(45 * mm, 64 * mm, 64 * mm),
            repeatRows=1,
            hAlign="LEFT",
        )
        findings_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(findings_table)
    else:
        story.append(
            Paragraph(
                "El modelo no devolvió señalamientos para esta imagen. "
                "Esto no permite concluir que esté libre de caries o enfermedad.",
                styles["Normal"],
            )
        )

    if clinical_text:
        section_labels = (
            ("descripcion_radiografica", "Descripción radiográfica"),
            ("hallazgos_patologicos", "Hallazgos patológicos"),
            ("diagnostico_presuntivo", "Diagnóstico presuntivo"),
            ("plan_de_tratamiento", "Plan de tratamiento"),
            ("observaciones", "Observaciones"),
        )
        story.extend(
            [
                Spacer(1, 12),
                Paragraph("Texto de apoyo redactado con Claude Sonnet", styles["Heading2"]),
                Paragraph(
                    "Borrador automatizado basado solo en las etiquetas experimentales. "
                    "Debe revisarlo y completarlo el odontólogo antes de incorporarlo a la historia clínica.",
                    styles["ReportWarning"],
                ),
            ]
        )
        for key, label in section_labels:
            story.append(Paragraph(escape(label), styles["Heading3"]))
            story.append(Paragraph(escape(clinical_text[key]), styles["Normal"]))
    else:
        story.extend(
            [
                Spacer(1, 12),
                Paragraph("Informe clínico", styles["Heading2"]),
                Paragraph(
                    "El texto de apoyo de Claude no se generó. El odontólogo debe completar "
                    "las secciones clínicas y validar los señalamientos del modelo.",
                    styles["ReportWarning"],
                ),
            ]
        )

    story.extend(
        [
            Spacer(1, 12),
            Paragraph("Radiografía original (referencia)", styles["Heading2"]),
            _radiograph_thumbnail(radiograph),
            Spacer(1, 18),
            Paragraph("Conclusión clínica del odontólogo", styles["Heading2"]),
            Paragraph(
                "Espacio para la interpretación y el plan definidos por el profesional:",
                styles["Normal"],
            ),
            Table(
                [[""], [""], [""], [""]],
                colWidths=(172 * mm,),
                rowHeights=(11 * mm, 11 * mm, 11 * mm, 11 * mm),
                style=TableStyle(
                    [
                        ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                    ]
                ),
            ),
            Spacer(1, 10),
            Table(
                [
                    ["________________________________", "______________________________"],
                    ["Firma y sello del odontólogo", "Fecha"],
                ],
                colWidths=(86 * mm, 86 * mm),
                style=TableStyle(
                    [
                        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                        ("FONTNAME", (0, 1), (-1, 1), "Helvetica"),
                        ("FONTSIZE", (0, 1), (-1, 1), 8),
                        ("TEXTCOLOR", (0, 1), (-1, 1), colors.HexColor("#475569")),
                        ("TOPPADDING", (0, 1), (-1, 1), 5),
                    ]
                ),
            ),
        ]
    )
    document.build(story)
    return output.getvalue()


def _radiograph_thumbnail(radiograph):
    with radiograph.image.open("rb") as image_file:
        image_bytes = (
            render_dicom_preview(image_file)
            if radiograph.file_format == Radiograph.FileFormat.DICOM
            else image_file.read()
        )
    with Image.open(io.BytesIO(image_bytes)) as source:
        source.seek(0)
        thumbnail = source.convert("RGB")
        thumbnail.thumbnail((1400, 900), Image.Resampling.LANCZOS)
        output = io.BytesIO()
        thumbnail.save(output, format="JPEG", quality=85)
    output.seek(0)
    image = ReportImage(output, width=160 * mm, height=95 * mm, kind="proportional")
    image.hAlign = "CENTER"
    return image
