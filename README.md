# SistemaDental Niño Jesús

Sistema web integral para la gestión automatizada de historias odontológicas con Inteligencia Artificial. Diseñado para la Clínica Privada Odontológica "Niño Jesús" de El Alto, Bolivia.

## Stack Tecnológico
- **Backend:** Django 5.x, DRF, PostgreSQL, Celery, Redis, Channels.
- **Frontend:** Bootstrap 5, HTMX, Alpine.js, Chart.js, SVG Odontogram.
- **IA:** Inferencia asíncrona para detección dental (YOLOv8/CNN).
- **Seguridad:** Cifrado AES-256 (PHIs), Auditoría de accesos, Roles.

## Requisitos
- Docker y Docker Compose
- Python 3.12 (opcional para desarrollo local sin Docker)

## Instalación y Configuración

### Opción A: Con Docker (Recomendado para Producción)
Si tienes **Docker Desktop** instalado:
1.  **Levantar servicios:** `docker compose up --build`
2.  **Migraciones:** `docker compose exec web python manage.py migrate`
3.  **Superusuario:** `docker compose exec web python manage.py createsuperuser`

### Opción B: Desarrollo Local (Si NO tienes Docker)
Si el comando `docker` no funciona en tu PC, sigue estos pasos:

1.  **Crear entorno virtual:**
    ```bash
    python -m venv venv
    .\venv\Scripts\activate  # Windows
    ```
2.  **Instalar dependencias:**
    ```bash
    pip install -r requirements/development.txt
    ```
3.  **Configurar base de datos (SQLite por defecto):**
    El sistema usará SQLite si no detecta PostgreSQL.
4.  **Correr migraciones:**
    ```bash
    python manage.py makemigrations accounts pacientes historias citas radiografias reportes notificaciones
    python manage.py migrate
    ```
5.  **Cargar datos de prueba:**
    ```bash
    python manage.py loaddata initial_data.json
    ```
6.  **Iniciar servidor:**
    ```bash
    python manage.py runserver
    ```

## Acceso al Sistema
- **Web App:** http://localhost:8000
- **Admin Panel:** http://localhost:8000/admin
- **WebSocket:** ws://localhost:8000/ws/notifications/

## Comandos Útiles de Desarrollo
- **Correr Tests:** `docker-compose exec web pytest`
- **Ver logs de Celery:** `docker-compose logs -f celery_worker`
- **Shell de Django:** `docker-compose exec web python manage.py shell`

## Estructura de Apps
- `accounts/`: Gestión de usuarios, roles y auditoría.
- `pacientes/`: Registro completo y búsqueda de pacientes.
- `historias/`: Historia clínica digital y odontograma interactivo.
- `citas/`: Agenda visual y recordatorios automáticos.
- `radiografias/`: Repositorio DICOM y apoyo diagnóstico con IA.
- `reportes/`: Dashboard estadístico y exportación PDF/Excel.

## Desarrollo Local (sin Docker)
1. Crear venv: `python -m venv venv`
2. Activar venv: `source venv/bin/activate` o `venv\Scripts\activate`
3. Instalar dependencias: `pip install -r requirements/development.txt`
4. Asegurar que PostgreSQL y Redis estén corriendo localmente.

## Contribución
Este es un proyecto privado para la Clínica "Niño Jesús". Todos los commits deben seguir el formato semántico: `feat:`, `fix:`, `chore:`.
