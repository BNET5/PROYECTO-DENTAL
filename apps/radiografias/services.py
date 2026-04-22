import time
from .models import Radiografia, DiagnosticoIA
import random

def run_ai_inference(radiografia_id):
    """
    Simula la inferencia de un modelo YOLOv8/CNN para detección dental.
    En un entorno real, aquí se cargaría el modelo y se procesaría la imagen.
    """
    try:
        rad = Radiografia.objects.get(id=radiografia_id)
        
        # Simular procesamiento
        time.sleep(2) 
        
        # Resultados ficticios
        detections = [
            {"label": "Caries", "confidence": 0.88, "bbox": [100, 150, 50, 50]},
            {"label": "Pérdida Ósea", "confidence": 0.72, "bbox": [200, 300, 80, 40]}
        ]
        
        diag = DiagnosticoIA.objects.create(
            radiografia=rad,
            resultado_json={"detections": detections},
            confianza=0.80,
            # mapa_calor=... (aquí se guardaría el Grad-CAM generado)
        )
        
        rad.diagnostico_ia = True
        rad.save()
        
        return diag
    except Exception as e:
        print(f"Error en inferencia IA: {e}")
        return None
