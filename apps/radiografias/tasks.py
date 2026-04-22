from celery import shared_task
from .services import run_ai_inference

@shared_task
def process_radiografia_ia_task(radiografia_id):
    """
    Tarea asíncrona para ejecutar la inferencia de IA.
    """
    print(f"Iniciando procesamiento IA para radiografía ID: {radiografia_id}")
    result = run_ai_inference(radiografia_id)
    if result:
        print(f"IA finalizada con éxito para radiografía ID: {radiografia_id}")
    else:
        print(f"Error procesando IA para radiografía ID: {radiografia_id}")
