# Despliegue inicial

El proyecto está preparado para desarrollo local. La configuración de Compose incluye PostgreSQL y la aplicación Django; publica el puerto de aplicación solo en `127.0.0.1`. No hay Nginx, TLS, Wazuh ni pasarela pública de webhooks.

Para probar Compose en Windows:

1. Copiar `.env.example` a `.env`.
2. Sustituir `SECRET_KEY` y `DB_PASSWORD` por secretos únicos y fuertes; no reutilizar los valores de ejemplo.
3. Configurar `ALLOWED_HOSTS` para nombres internos necesarios.
4. Ejecutar `docker compose up --build`.

El contenedor actual es de desarrollo (Django `runserver`, `DEBUG=true`). No exponerlo a Internet ni tratarlo como despliegue de producción. Producción requiere un servidor WSGI, proxy TLS, cookies seguras, cabeceras, firewall, gestión de secretos y pruebas del procedimiento de operación.
