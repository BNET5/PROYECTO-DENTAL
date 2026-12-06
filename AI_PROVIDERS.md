# Proveedores de IA odontológica

Los adaptadores `MedecroProvider`, `PearlProvider` y `VideaProvider` cumplen el contrato inicial `DentalAIProvider`, pero permanecen deliberadamente deshabilitados y generan `ProviderNotConfigured`. No realizan peticiones HTTP ni simulan respuestas.

Roboflow Serverless Cloud API tiene ahora un adaptador opcional para modelos configurados por la clínica. Requiere `ROBOFLOW_API_KEY` y `ROBOFLOW_MODEL_ID=proyecto/version` en `.env`; nunca pongas la clave en el código ni la compartas por el chat. El análisis envía explícitamente la imagen a Roboflow solo tras la confirmación del personal de que existe autorización del paciente o representante. La llamada de inferencia se factura en créditos de acuerdo con el modelo; no se debe asumir que la inferencia es gratuita por tener un espacio de trabajo gratuito.

Las radiografías DICOM, JPEG, PNG y TIFF se pueden cargar y registrar de forma privada dentro del expediente de cada paciente desde **Radiografías**. SADiR convierte los DICOM decodificables a PNG para esta llamada, pero conserva y no altera el original. Un resultado del modelo no es un diagnóstico; el odontólogo debe revisar la imagen original. El adaptador solo organiza las predicciones devueltas por el modelo: no garantiza que el modelo detecte caries ni que haya sido validado clínicamente.

Se encontró en Roboflow Universe el modelo público **Dental Caries X-ray** de Renielaz (`dental-caries-x-ray/6196`), configurado como segmentación y etiquetado con RA1, RA2, RA3, RB4, RC5 y RC6. Su ficha muestra licencia CC BY 4.0 y reporta mAP@50 78.6%, precisión 88.4% y recall 70.6%; estos valores son los publicados por la plataforma, no una evaluación independiente. La ficha indica que el modelo fue actualizado hace tres años. La licencia no demuestra validación clínica ni garantiza compatibilidad con cada tipo de radiografía. Se usa solo como candidato experimental para facilitar la prueba de integración; el odontólogo debe revisar cada resultado y no es una herramienta de diagnóstico.

SADiR llama a la inferencia alojada de Roboflow; no ejecuta YOLOv8 localmente. La ficha de Universe identifica la tarea como segmentación de instancias y muestra la variante "Roboflow 3.0 Instance Segmentation (Fast)"; eso no permite afirmar que sea YOLOv8. Cuando hay un análisis registrado, el personal autorizado puede descargar desde Radiografías un PDF con la miniatura original, las clases/confianzas devueltas y espacio para la interpretación y firma del odontólogo. Es un borrador de apoyo, no un informe diagnóstico para entregar al paciente sin revisión profesional.

## Revisión profesional y preparación de datos de entrenamiento

En cada ficha de Radiografías, **Revisar y marcar caries** abre un lienzo para que el odontólogo dibuje polígonos sobre cada lesión confirmada o marque explícitamente que revisó la imagen y no observó caries. La confirmación clínica se guarda separada de las predicciones de IA. La autorización para reutilizar la imagen en entrenamiento y la revisión de que no haya identificadores visibles son consentimientos independientes; sin ambas confirmaciones el caso no sale en la exportación.

**Exportar conjunto para entrenamiento** descarga hasta 100 casos (límite total de 100 MB) en un ZIP COCO de segmentación con copias PNG recodificadas, nombres secuenciales y anotaciones profesionales. La exportación elimina metadatos de archivo e identificadores del expediente, pero SADiR no puede detectar ni borrar nombres o datos escritos dentro de los píxeles: el personal debe revisarlos y retirarlos antes de marcar la imagen como apta. La descarga queda auditada y no envía datos a Roboflow.

Para preparar una versión nueva: (1) abre **Revisar y marcar caries** en cada caso; (2) el odontólogo dibuja cada contorno confirmado o marca explícitamente que no observa caries; (3) marca la autorización de entrenamiento y la confirmación de que no hay identificadores visibles solo cuando ambas sean ciertas; (4) en Radiografías descarga el ZIP; (5) en Roboflow crea un proyecto **Instance Segmentation**, sube el ZIP, revisa las etiquetas, crea una versión del conjunto y entrena un nuevo modelo; (6) mide su rendimiento en radiografías distintas a las de entrenamiento y pide validación profesional antes de publicarlo. La guía oficial de [entrenamiento de modelos de Roboflow](https://docs.roboflow.com/guides/model-training) detalla creación de proyecto, carga, revisión, versión y entrenamiento.

Este ZIP prepara los datos; no vuelve a entrenar el modelo ni lo mejora automáticamente. No se reentrena el modelo cada vez que se analiza una radiografía. La nueva versión no debe reemplazar la activa hasta evaluar su seguridad y desempeño; no se debe evaluar el desempeño con las mismas imágenes usadas para entrenar ni considerar el resultado como diagnóstico. SADiR ya admite seleccionar el nuevo ID publicado mediante `ROBOFLOW_MODEL_ID` cuando la versión esté validada.

Antes de enviar imágenes se debe verificar documentación oficial, formatos de radiografía, autenticación, tiempos de respuesta, precios, límites, disponibilidad comercial en Bolivia, privacidad, residencia/retención y eliminación de datos. Se requieren credenciales autorizadas y aprobación de privacidad de la clínica. No se debe enviar una radiografía real hasta cumplir estos pasos.

Guía de configuración de Roboflow: iniciar sesión, guardar la clave privada en `.env`, conservar el modelo candidato `dental-caries-x-ray/6196`, reiniciar SADiR y usar **Analizar con IA experimental** solo en una imagen sintética o autorizada. El modelo es experimental; revisa privacidad y créditos antes de enviar imágenes y no lo uses como diagnóstico.

1. Inicia sesión en [Roboflow](https://app.roboflow.com/). La clave se obtiene en [Settings → API Keys](https://app.roboflow.com/settings/api); úsala solo como secreto del servidor y no la envíes por el chat.
2. SADiR queda preparado para probar el modelo público `dental-caries-x-ray/6196`. Es un candidato experimental, no una recomendación para diagnóstico ni uso clínico sin validación y autorización.
3. En el `.env` local, pega la clave en `ROBOFLOW_API_KEY=`, sin comillas ni espacios alrededor del signo igual. El `ROBOFLOW_MODEL_ID` ya está configurado. No uses `.env.example` para secretos.
4. Reinicia SADiR y comprueba que la pantalla de radiografías ya muestre el botón de análisis.
5. Prueba primero con una imagen sintética o una radiografía autorizada y sin identificadores. El personal debe confirmar la autorización antes de cada envío. Revisa los créditos y el tratamiento de datos del proveedor antes de usar imágenes clínicas.

Roboflow documenta una API para inferencia en `https://serverless.roboflow.com/{proyecto}/{versión}`. La API cobra créditos según el modelo y no se debe asumir que el plan gratuito incluya inferencia. Consulta la [guía de uso del modelo](https://docs.roboflow.com/guides/run-model-serverless-api) y los [precios de inferencia](https://docs.roboflow.com/deployment/roboflow-cloud/serverless-api/model-pricing).

El resultado futuro será únicamente apoyo al odontólogo; no se registra como diagnóstico clínico confirmado sin revisión profesional.

## Visor, modelos y datos de demostración

El botón de análisis está dentro del visor privado de cada radiografía y exige una confirmación explícita antes de enviar la imagen a Roboflow. El visor admite señalamientos con caja y contorno cuando el proveedor devuelve esas coordenadas; la relación con una pieza FDI siempre la selecciona manualmente el odontólogo.

`python manage.py load_demo_radiographs --cantidad 50` agrega 50 imágenes procedurales con marca visible **NO CLÍNICO**. No son radiografías odontológicas reales, no tienen etiquetas de referencia y no demuestran precisión, sensibilidad ni utilidad diagnóstica. Pueden servir para comprobar la carga, el zoom, las herramientas y el recorrido de la interfaz.

La memoria del proyecto indica YOLOv8-seg, pero no hay pesos YOLO locales ni evidencia reproducible del entrenamiento de 500 radiografías o de las métricas descritas. SADiR no afirma que ese modelo esté entrenado. Claude Sonnet es un servicio de lenguaje opcional para resumir etiquetas experimentales; no se entrena con el odontograma y requiere una API configurada y autorización expresa. El asistente del odontograma funciona localmente con guías de documentación y no sustituye la evaluación profesional.
