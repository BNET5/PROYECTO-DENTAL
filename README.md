# SADiR

**“IMPLEMENTACIÓN DE UN SISTEMA INTELIGENTE BASADO EN INTELIGENCIA ARTIFICIAL PARA LA GESTIÓN AUTOMATIZADA DE HISTORIAS CLÍNICAS. CASO: CLÍNICA ODONTOLÓGICA NIÑO JESÚS DE LA CIUDAD DE EL ALTO.”**

SADiR es una aplicación web en desarrollo para la Clínica Odontológica Niño Jesús, El Alto, Bolivia. Incluye una interfaz responsive con panel, navegación lateral, acceso a módulos clínicos y un mapa de referencia. La base actual implementa inicio de sesión, roles iniciales, gestión de pacientes, historias clínicas versionadas, agenda con comprobación de cruces, odontograma FDI interactivo para seleccionar piezas, tratamientos, eventos de auditoría, registro privado de radiografías por paciente y un flujo de recordatorios por WhatsApp sujeto a la configuración oficial de Meta.

## Requisitos

- Python 3.11 o superior compatible con Django 5.2.
- Para uso local, SQLite se utiliza por defecto.
- Docker y Docker Compose para el perfil PostgreSQL.

## Ejecución local en Windows

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:SECRET_KEY = (python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())")
$env:DEBUG = "true"
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

La aplicación estará en `http://127.0.0.1:8000/`. Los usuarios creados desde el administrador pueden asignarse a los roles disponibles.
PowerShell no carga `.env` automáticamente; `.env.example` es una referencia de variables, no se interpreta en la ejecución local.

## Recuperación de contraseña

En la pantalla de inicio de sesión, selecciona **¿Olvidaste tu contraseña?** e ingresa el correo asociado a tu usuario. En desarrollo (`DEBUG=true`), Django imprime el mensaje de recuperación y su enlace en la consola donde se ejecuta el servidor; configura un correo en la cuenta y abre ese enlace para definir una nueva contraseña. En producción, configura las variables `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `EMAIL_USE_SSL` y `DEFAULT_FROM_EMAIL` para habilitar el envío SMTP. El formulario muestra la misma confirmación tanto si el correo está registrado como si no.

## Docker Compose

Configura `SECRET_KEY`, `DB_PASSWORD` y `ALLOWED_HOSTS` en el entorno antes de iniciar. El puerto web se vincula solo a loopback. La configuración actual es una base para desarrollo local, no una configuración final de producción.

```powershell
docker compose up --build
```

Para iniciar en segundo plano, revisar registros y abrir PostgreSQL con pgAdmin, sigue [DOCKER_Y_BASE_DE_DATOS.md](./DOCKER_Y_BASE_DE_DATOS.md). Para ejecutar la suite automatizada en Windows, usa `$env:DEBUG='true'; .\.venv\Scripts\python.exe manage.py test tests` para que el entorno local no fuerce HTTPS.

## Estado y límites

- Implementado: autenticación Django, hash Argon2 como preferido, roles de administrador/odontólogo/recepcionista/personal, pacientes, historia clínica, snapshots de versiones y auditoría básica.
- Implementado: agenda y validación de cruces de horario, tratamientos y hallazgos FDI.
- Acceso clínico por asignación: los odontólogos solo consultan pacientes asignados. Los pacientes creados por un odontólogo se asignan a esa cuenta; al programar una cita, el profesional elegido queda asignado. El administrador también puede administrar asignaciones desde **Administración > Pacientes**. La migración inicial vincula los pacientes con su odontólogo creador y con profesionales registrados en citas existentes.
- Las radiografías se archivan en vez de eliminarse: dejan de mostrarse en el expediente activo, mientras el archivo, la revisión y la auditoría se conservan.
- Odontograma: desde **Pacientes**, busca una persona y abre **Odontograma**. Elige la dentición, pulsa una pieza y después **Registrar hallazgo**. El asistente local prepara preguntas y listas de registro por tema; no diagnostica ni envía información fuera.
- Radiografías: desde la ficha o la lista de pacientes, abre **Radiografías** y carga DICOM, JPEG, PNG o TIFF de hasta 20 MB. **Abrir visor y análisis** muestra la imagen privada con zoom, giro, contraste, señalamientos experimentales y asignación FDI manual. El análisis solo se inicia desde el visor tras confirmar autorización para el proveedor externo. La pantalla distingue imágenes sintéticas y no hace asignación automática de piezas.
- Análisis experimental opcional: configura `ROBOFLOW_API_KEY` y `ROBOFLOW_MODEL_ID=proyecto/version` en `.env`, reinicia SADiR y usa **Analizar con IA experimental** solo si el paciente autorizó el envío a Roboflow Cloud. La inferencia puede consumir créditos y requiere que el modelo configurado haya sido validado para radiografías dentales. Los resultados son auxiliares y deben ser revisados por el odontólogo.
- WhatsApp: abre **WhatsApp** desde la navegación. Tras configurar una cuenta oficial de Meta, una plantilla aprobada y un webhook HTTPS, el personal puede enviar recordatorios administrativos a pacientes con consentimiento vigente. No se incluyen motivos clínicos. Sin esas credenciales el envío permanece deshabilitado y no se simula.
- Ubicación: **Ubicación** en la barra lateral abre el mapa con el pin del enlace compartido, en 24 Av. 16 de Julio, El Alto.
- Implementado: edición y cambio de estado de citas, indicadores de gestión exportables a CSV, cadena SHA-256 de análisis, tareas asíncronas con Celery/Redis y copias cifradas con comandos de respaldo/restauración. Consulta [BACKUP_OPERATIONS.md](./BACKUP_OPERATIONS.md) y [OPERATIONS.md](./OPERATIONS.md).
- Para crear 50 imágenes sintéticas de demostración en Docker, ejecuta `docker compose exec web python manage.py load_demo_radiographs --cantidad 50`. Las imágenes se identifican como no clínicas; sirven para probar visor y flujo, no entrenar ni medir exactitud. El repositorio incluye un modelo local YOLOv8n de detecciÃ³n y un proveedor Roboflow. El modo conjunto ejecuta ambos por separado y marca el origen de cada seÃ±alamiento; la inferencia externa requiere consentimiento y puede consumir crÃ©ditos. Las salidas son experimentales, no equivalen a una validaciÃ³n clÃ­nica y deben ser revisadas por el odontÃ³logo. El texto de informe con Claude requiere configurar su API.
- Pendiente: selección y validación clínica del modelo radiográfico, MFA, Nginx/TLS, Wazuh y procedimientos operativos.
- Medecro, Pearl y Videa aún no están conectados: no se inventan endpoints. WhatsApp usa una integración con la Cloud API de Meta, pero no estará operativa hasta configurar y probar las credenciales de la clínica.
- No utilizar con datos reales de pacientes ni desplegar públicamente hasta completar pruebas, evaluación legal/privacidad, control de acceso por objeto y despliegue seguro.

Consulte [SECURITY.md](./SECURITY.md), [ARCHITECTURE.md](./ARCHITECTURE.md), [API_INTEGRATIONS.md](./API_INTEGRATIONS.md), [BACKUP_OPERATIONS.md](./BACKUP_OPERATIONS.md) y [OPERATIONS.md](./OPERATIONS.md).

Para explorar relaciones del código con el mapa local de Graphify, consulta [GRAPHIFY_GUIDE.md](./GRAPHIFY_GUIDE.md).

Para conectar PostgreSQL y exportar el diagrama entidad-relación con DBeaver Community, consulta [DBEAVER_GUIDE.md](./DBEAVER_GUIDE.md).
