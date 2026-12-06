from odontograms.constants import FDI_TEETH


TOPICS = {
    "dolor": {
        "titulo": "Guía de interrogatorio sobre dolor",
        "preguntas": [
            "Precisar inicio, duración, localización e intensidad referida.",
            "Registrar si aparece espontáneamente o ante frío, calor, dulce, masticación o percusión.",
            "Anotar cuánto persiste tras retirar el estímulo y qué medidas refiere la persona.",
        ],
        "registro": [
            "Separar el relato de la persona de los signos observados en el examen.",
            "Identificar la superficie y describir el hallazgo sin inferir pulpa o causa.",
            "Vincular radiografías y pruebas clínicas solo después de la interpretación profesional.",
        ],
        "alerta": "Dolor intenso con hinchazón, fiebre, dificultad para tragar o respirar requiere valoración clínica prioritaria.",
    },
    "sensibilidad": {
        "titulo": "Guía de registro de sensibilidad",
        "preguntas": [
            "Identificar el estímulo que la persona refiere y la duración de la molestia.",
            "Precisar si la molestia se reproduce y si persiste después del estímulo.",
            "Registrar antecedentes recientes de restauración, trauma o cambio de síntomas.",
        ],
        "registro": [
            "Describir la superficie examinada y la respuesta observada, sin convertirla en diagnóstico.",
            "Anotar método, fecha y resultado de cada prueba clínica que el odontólogo realice.",
            "Completar el expediente antes de definir la conducta profesional.",
        ],
        "alerta": "La guía no interpreta pruebas pulpares ni determina la causa de la sensibilidad.",
    },
    "caries": {
        "titulo": "Guía de documentación de hallazgos",
        "preguntas": [
            "Confirmar la pieza FDI seleccionada y la superficie que se está examinando.",
            "Describir lo que se observa directamente: localización, extensión visible y estado de restauraciones.",
            "Registrar por separado las observaciones clínicas y las señales experimentales del análisis de imagen.",
        ],
        "registro": [
            "No registrar una predicción de IA como diagnóstico confirmado.",
            "El profesional decide si necesita exploración, pruebas adicionales o imagen complementaria.",
            "Documentar la conclusión clínica y su autoría en la historia correspondiente.",
        ],
        "alerta": "Una imagen sintética o una señal de IA no confirma caries; una imagen sin señales tampoco la descarta.",
    },
    "trauma": {
        "titulo": "Guía de registro de trauma o fractura",
        "preguntas": [
            "Registrar fecha, mecanismo y evolución que relata la persona.",
            "Documentar dolor, movilidad, cambios de mordida y lesiones asociadas que el profesional observe.",
            "Precisar la pieza y superficie, y adjuntar imágenes autorizadas al expediente.",
        ],
        "registro": [
            "Distinguir el relato de los hallazgos objetivos del examen.",
            "Registrar pruebas realizadas y sus resultados sin inferir pronóstico automático.",
            "La evaluación y el plan quedan a cargo del odontólogo responsable.",
        ],
        "alerta": "Trauma con sangrado persistente, desplazamiento dental, pérdida de conciencia o lesión facial requiere atención prioritaria.",
    },
    "encias": {
        "titulo": "Guía de registro periodontal",
        "preguntas": [
            "Precisar el motivo referido: sangrado, inflamación, dolor o movilidad.",
            "Registrar localización por pieza/superficie y los índices periodontales que use la clínica.",
            "Anotar antecedentes relevantes y fecha de la evaluación.",
        ],
        "registro": [
            "Usar medidas periodontales obtenidas por el profesional; no inferirlas de una radiografía.",
            "Describir los tejidos observados y la presencia o ausencia de sangrado al examen.",
            "Documentar por separado observación, interpretación clínica y conducta decidida.",
        ],
        "alerta": "Esta guía no diagnostica enfermedad periodontal ni calcula pérdida ósea.",
    },
    "control": {
        "titulo": "Guía para una consulta de control",
        "preguntas": [
            "Confirmar cambios desde la última consulta y molestias nuevas.",
            "Revisar los hallazgos previamente guardados para la pieza FDI seleccionada.",
            "Registrar el examen actual incluso cuando no se observen cambios.",
        ],
        "registro": [
            "Comparar fechas y observaciones, no únicamente etiquetas o resultados de IA.",
            "Indicar qué información se verificó y quién realizó la revisión.",
            "Actualizar el expediente solo con hallazgos examinados y confirmados por el profesional.",
        ],
        "alerta": "La guía organiza el registro; no decide intervalos de control ni tratamiento.",
    },
}


def build_assistance(tooth_number, topic):
    if tooth_number not in {number for number, _label in FDI_TEETH}:
        raise ValueError("Selecciona una pieza dental válida con nomenclatura FDI.")
    if topic not in TOPICS:
        raise ValueError("Selecciona un motivo disponible para preparar la guía.")
    return {"pieza": tooth_number, **TOPICS[topic], "aviso": "Apoyo para documentar; no es diagnóstico ni recomienda tratamiento."}
