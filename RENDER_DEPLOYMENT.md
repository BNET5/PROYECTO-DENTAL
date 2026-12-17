# Despliegue de demostración de SADiR en Render

Esta configuración publica una demostración académica usando un servicio Docker y PostgreSQL administrado por Render. No despliega el archivo Docker Compose completo. Usa únicamente datos sintéticos o anonimizados; no es una configuración aprobada para atender pacientes.

## Antes de empezar

1. Sube este repositorio a un proveedor Git compatible con tu cuenta de Render y confirma los cambios de despliegue.
2. Crea una cuenta en Render y conecta Render con ese repositorio.
3. Render detectará `render.yaml`. Revisa que el Blueprint cree `sadir-demo` y `sadir-demo-db` en la misma región.
4. Elige **Apply** para crear el servicio web y PostgreSQL. Render construirá el contenedor, aplicará migraciones, recopilará archivos estáticos y arrancará Gunicorn.
5. Espera a que el servicio figure como **Live** y abre la URL `*.onrender.com` que Render asignó.

## Cuenta de acceso y funciones de IA

- El despliegue no crea usuarios por defecto. Para crear el administrador desde Windows, abre PowerShell en la carpeta del proyecto y usa la **External Database URL** que aparece en el panel de PostgreSQL. Esa URL es un secreto: no la publiques ni la guardes en Git.

  ```powershell
  $env:DB_ENGINE = "postgres"
  $env:DATABASE_URL = Read-Host "Pega la External Database URL de Render"
  $env:DB_SSLMODE = "require"
  python manage.py createsuperuser
  Remove-Item Env:DATABASE_URL
  Remove-Item Env:DB_ENGINE
  Remove-Item Env:DB_SSLMODE
  ```

  Ejecuta el comando cuando el servicio esté **Live** y las migraciones hayan terminado. En el formulario crea una cuenta propia, no una cuenta demo con contraseña conocida.
- Si tienes credenciales válidas de Roboflow, agrégalas en el panel del servicio como `ROBOFLOW_API_KEY`. La modalidad de demostración está configurada para consultar Roboflow; sin esa clave el análisis remoto no funcionará. Añade `ANTHROPIC_API_KEY` solo si tienes una clave y quieres habilitar la redacción externa del reporte.
- Render ejecuta las tareas de Celery de forma inmediata dentro del proceso web para evitar un worker y una cola separados en esta configuración reducida. El análisis puede tardar y depende de los proveedores externos.

## Límites del plan gratuito

- El servicio web puede suspenderse tras 15 minutos sin tráfico y tardar cerca de un minuto en despertar.
- El sistema de archivos es efímero: los archivos radiográficos cargados pueden desaparecer al reiniciar, desplegar o suspender el servicio. PostgreSQL gratuito tiene 1 GB y vence 30 días después de su creación; el plan gratuito no incluye respaldos de esa base.
- Esta configuración no incluye un disco persistente ni un trabajador Celery. Para conservar archivos se necesita un servicio pagado con disco persistente; para trabajo asíncrono continuo se debe agregar un worker y una instancia Key Value/Redis.
- La aplicación usa la credencial de base de datos provista por Render para migrar y atender la aplicación. Antes de producción, provisiona credenciales separadas para migraciones, aplicación y consulta, y configura almacenamiento, respaldos y recuperación persistentes.
- La imagen ligera de Render no instala Ultralytics, así que no ejecuta el modelo YOLO local. El análisis de esta demostración usa Roboflow cuando se configura su clave. La ejecución local completa permanece en el entorno Docker/Compose del proyecto.

Render proporciona HTTPS para la URL pública, pero un despliegue público no equivale a autorización para introducir datos clínicos reales. La cuenta, la ubicación de almacenamiento y el uso de proveedores externos requieren aprobación de la clínica.
