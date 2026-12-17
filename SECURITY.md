# Seguridad — estado inicial

## Controles implementados

- CSRF de Django en formularios y salida mediante POST para cerrar sesión.
- Contraseñas con Argon2 preferido en los ajustes de Django.
- Sesiones HTTP-only y SameSite=Lax; encabezados básicos anti-clickjacking y MIME sniffing.
- Cuando `DEBUG=false`, se exige `SECRET_KEY` y se activan redirección HTTPS, cookies seguras y HSTS.
- La autenticación y autorización se verifican en el backend para módulos clínicos.
- Los historiales clínicos se versionan antes de actualizarse.
- Los eventos de auditoría se exponen como solo lectura desde el administrador.

## Limitaciones importantes

Los controles anteriores no equivalen a certificación ni a una evaluación de seguridad. La autorización clínica por paciente se aplica en las vistas y descargas; las asignaciones se gestionan desde administración y quedan registradas en auditoría. Aún se deben evaluar MFA, cifrado de archivos y respaldos, resistencia a manipulación de la auditoría, TLS/proxy y monitoreo antes del uso clínico o exposición pública.

La auditoría inicial fue limitada porque el directorio de proyecto estaba vacío antes del scaffold.

## Variables sensibles

No almacenar secretos reales en el repositorio. Configure `SECRET_KEY` y `DB_PASSWORD` por variables de entorno/secretos de infraestructura. `.env.example` contiene solo valores de ejemplo.
