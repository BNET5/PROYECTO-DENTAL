# SADiR con Docker y consulta de la base de datos

La configuración Compose ejecuta Django, PostgreSQL, Redis y un trabajador Celery. El puerto web queda limitado a `127.0.0.1`. PostgreSQL y las radiografías usan volúmenes persistentes de Docker.

## 1. Preparar Docker Desktop

Abre Docker Desktop y espera hasta que indique que el motor está iniciado. Desde PowerShell, en la carpeta del proyecto, valida la configuración:

```powershell
docker compose config --quiet
```

La carpeta ya tiene un `.env` local. No lo reemplaces copiando encima `.env.example`: ese archivo de ejemplo no contiene tus credenciales. Define `DB_BOOTSTRAP_PASSWORD`, `DB_MIGRATOR_PASSWORD`, `DB_APP_PASSWORD` y `DB_READONLY_PASSWORD` con secretos distintos, además de las variables de pgAdmin, Anthropic y respaldos.

## 2. Iniciar SADiR

```powershell
docker compose up --build -d
docker compose ps
```

Compose crea una sola base (`POSTGRES_DB`, por defecto `sadir`) y cuatro roles: `DB_BOOTSTRAP_USER` inicializa PostgreSQL; `DB_MIGRATOR_USER` aplica migraciones en un servicio de una sola ejecución; `DB_APP_USER` es usado por Django y Celery con permisos de lectura/escritura de datos; `DB_READONLY_USER` permite consultas. La cuenta de arranque tiene privilegios administrativos y sus credenciales solo se entregan al contenedor PostgreSQL. Las migraciones se ejecutan antes de iniciar el servidor web.

La inicialización de roles se ejecuta automáticamente solo cuando PostgreSQL crea un volumen vacío. Si ya existe `postgres_data`, no lo borres ni recrees para aplicar estos cambios: respalda primero y provisiona los roles/permisos en ese servidor con un procedimiento revisado por el responsable de la base. Las tablas de SQLite local no se copian ni migran a PostgreSQL.

Abre SADiR en <http://127.0.0.1:8000>. Para ver errores de Django o del trabajador:

```powershell
docker compose logs -f web worker
```

Para crear 50 imágenes sintéticas de demostración (sin datos de pacientes), ejecuta:

```powershell
docker compose exec web python manage.py load_demo_radiographs --cantidad 50
```

Busca **Paciente Demostración SADiR** en pacientes y abre **Radiografías**. Para probar el flujo, entra a **Abrir visor y análisis** y envía solo la imagen que elijas, confirmando antes la autorización. Las imágenes están marcadas **NO CLÍNICO**: no tienen diagnósticos de referencia y no sirven para medir ni entrenar modelos.

El visor y el asistente del odontograma están en español. El odontograma ofrece guías locales de registro; no emite diagnósticos ni recomienda tratamientos. El analizador configurado usa inferencia experimental de Roboflow. El proyecto no incluye pesos YOLOv8 dentales entrenados o verificados; para activar un modelo local harían falta los pesos y su documentación de entrenamiento y validación.

Al parar los contenedores, conserva los datos con:

```powershell
docker compose down
```

No agregues `-v` a ese comando: `-v` elimina los volúmenes con la base PostgreSQL y las radiografías.

## 3. Abrir PostgreSQL en pgAdmin

Inicia el perfil de herramientas:

```powershell
docker compose --profile tools up -d
```

Abre <http://127.0.0.1:5050> e inicia sesión con `PGADMIN_EMAIL` y `PGADMIN_PASSWORD` del `.env`. En pgAdmin, crea una conexión con estos datos:

- **Host:** `db`
- **Puerto:** `5432`
- **Mantenimiento:** el valor de `POSTGRES_DB` (por defecto `sadir`)
- **Usuario:** el valor de `DB_READONLY_USER` (por defecto `sadir_readonly`)
- **Contraseña:** el valor de `DB_READONLY_PASSWORD`

Si usas DBeaver u otro cliente instalado en Windows, la conexión es `127.0.0.1:5433`; usa la misma base, usuario y contraseña. PostgreSQL escucha en 5432 dentro de Docker y se publica como 5433 en Windows porque el 5432 local ya estÃ¡ ocupado. El puerto se publica solo en la interfaz local.

En pgAdmin, abre **Tools → Query Tool** para ejecutar SQL. Para ver las tablas:

```sql
SELECT table_name
FROM information_schema.tables
WHERE table_schema = 'public'
ORDER BY table_name;
```

Para revisar conteos sin mostrar datos identificables:

```sql
SELECT 'patients_patient' AS tabla, COUNT(*) AS registros FROM patients_patient
UNION ALL
SELECT 'appointments_appointment', COUNT(*) FROM appointments_appointment
UNION ALL
SELECT 'radiographs_radiograph', COUNT(*) FROM radiographs_radiograph;
```

La base de Docker es PostgreSQL y se consulta con SQL. Las tablas siguen los nombres del ORM de Django, por ejemplo `patients_patient` y `radiographs_radiograph`. El servidor local fuera de Docker usa SQLite; son bases separadas.

## 4. Idioma

La aplicación SADiR y el administrador Django usan español (`LANGUAGE_CODE=es`). Si pgAdmin aparece en otro idioma, abre la configuración de usuario y selecciona español; los nombres de tablas y las consultas SQL se mantienen como identificadores técnicos.

## 5. Comandos útiles

```powershell
docker compose ps
docker compose logs -f db
docker compose run --rm migrate
docker compose exec web python manage.py createsuperuser
docker compose exec web python manage.py changepassword USUARIO
docker compose --profile tools stop pgadmin
```

Compose conserva la base en `postgres_data`, las imágenes en `private_media` y la configuración de pgAdmin en `pgadmin_data`. Docker permite consultar el estado, los registros y los volúmenes; las copias de respaldo cifradas se crean con `python manage.py backup_sadir` según [BACKUP_OPERATIONS.md](./BACKUP_OPERATIONS.md).
