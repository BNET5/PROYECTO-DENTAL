# Pruebas

El proyecto utiliza el runner de pruebas integrado de Django. Los datos de prueba son sintéticos.

```powershell
.\.venv\Scripts\python.exe manage.py test tests
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
```

La suite actual comprueba creación de paciente, bloqueo por rol y por asignación de paciente, snapshots de versiones, validación de cruces de citas, hallazgos FDI, registro de tratamientos, almacenamiento privado y archivo no destructivo de radiografías. No es una prueba integral ni una evaluación de penetración.

## Ejecutar las pruebas con Docker y PostgreSQL

Con los servicios iniciados, ejecuta:

```powershell
docker compose exec -e CELERY_TASK_ALWAYS_EAGER=true -T web python manage.py test tests --verbosity 1
```

El comando crea una base temporal `test_sadir` y la elimina al terminar. `CELERY_TASK_ALWAYS_EAGER=true` solo se aplica al proceso de pruebas para que las tareas asíncronas se ejecuten dentro de la suite; el servicio web mantiene Celery/Redis y el trabajador activos.

La suite incluye pruebas del visor privado, consentimiento previo al análisis, contornos de segmentación, asistente local FDI y generación idempotente de imágenes sintéticas. Las imágenes de demostración no validan el rendimiento clínico.
