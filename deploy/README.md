# Despliegue de SADiR en Oracle Cloud Always Free

Esta configuración sirve para una **demostración técnica** de SADiR con HTTPS, PostgreSQL, Redis, Celery y el modelo YOLO local. El nivel gratuito no ofrece una garantía de disponibilidad apropiada para atender una clínica. Antes de cargar historias o radiografías reales, la clínica debe aprobar por escrito al proveedor y la ubicación de almacenamiento, y definir respaldos y recuperación. No cargues datos clínicos reales durante la prueba.

## Por qué OCI y qué incluye el nivel gratuito

OCI es la opción gratuita que mejor encaja con el despliegue Docker del proyecto porque entrega una máquina Linux a la que se pueden instalar todos los servicios del `compose.yaml` y mantener volúmenes persistentes. La oferta Always Free permite hasta **2 OCPU y 12 GB de memoria** en Ampere A1 para cuentas gratuitas; también incluye **200 GB combinados de volúmenes de arranque y de bloque**, en la región de inicio de la cuenta. Se requiere verificar la cuenta con teléfono y tarjeta, aunque Oracle indica que no cobra los recursos Always Free mientras no se actualice la cuenta ni se excedan sus límites. La disponibilidad de capacidad puede variar y Oracle puede recuperar instancias Always Free que considere inactivas. Consulta las condiciones antes de crear recursos:

- [Oracle Always Free resources](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm)
- [Oracle Free Tier FAQ](https://www.oracle.com/cloud/free/faq/)
- [Regiones OCI](https://docs.oracle.com/en-us/iaas/Content/General/Concepts/regions.htm)

El instalador usa imágenes Docker multi-arquitectura y construye el entorno en la propia VM ARM64. La instalación de PyTorch/Ultralytics en esa arquitectura debe comprobarse en la cuenta concreta antes de considerar que YOLO está disponible.

## 1. Crear la cuenta y la VM

1. El titular de la clínica o el responsable autorizado crea una cuenta en [Oracle Cloud Free Tier](https://www.oracle.com/cloud/free/). Oracle solicita teléfono y medio de pago para verificar identidad. No selecciones recursos de pago ni actualices la cuenta sin autorización del responsable.
2. En el alta elige una región cercana que ofrezca A1 Always Free. Santiago o São Paulo pueden ser opciones regionales si aparecen disponibles en tu formulario. La región de inicio determina dónde podrás usar estos recursos gratuitos.
3. En OCI, crea una instancia Ubuntu ARM64 `VM.Standard.A1.Flex` con 2 OCPU y hasta 12 GB de memoria. Usa los recursos marcados como Always Free. Si el portal indica falta de capacidad, no cambies a un plan pagado.
4. Descarga la clave SSH, reserva una IPv4 pública y configura reglas de entrada TCP para 80 y 443. Abre SSH (22) solo desde la IP del administrador, no para todo Internet.
5. Crea un nombre DNS que apunte a la IP pública. Para una demostración puede usarse un subdominio dinámico con DNS; la publicación requiere que el nombre resuelva públicamente para que Caddy obtenga un certificado TLS.

## 2. Preparar el servidor

Conéctate por SSH y actualiza Ubuntu. Instala Docker Engine y el complemento Docker Compose desde la guía oficial de Docker para Ubuntu. Clona el repositorio privado sin incluir ningún `.env` local ni base de datos del equipo. El Dockerfile crea el entorno de SADiR; el directorio `datasets/` y los documentos Word/PDF quedan fuera de la imagen.

En el servidor, copia `deploy/.env.production.example` a `deploy/.env.production` y establece, como mínimo:

- `DOMAIN`: el nombre DNS configurado.
- `SECRET_KEY`: cadena aleatoria generada para Django.
- `POSTGRES_DB`: nombre de la base PostgreSQL (por defecto `sadir`).
- `DB_BOOTSTRAP_PASSWORD`, `DB_MIGRATOR_PASSWORD`, `DB_APP_PASSWORD`, `DB_READONLY_PASSWORD`: secretos largos y distintos para los roles administrativo, migrador, aplicación y consulta.
- `BACKUP_ENCRYPTION_KEY`: clave aleatoria URL-safe de 32 bytes.

Protege el archivo con `chmod 600 deploy/.env.production`. Añade los secretos desde el propio servidor; no los compartas en chats ni los incluyas en Git.

## 3. Levantar SADiR

Desde la raíz del repositorio:

```bash
docker compose --env-file deploy/.env.production -f deploy/compose.yaml config --quiet
docker compose --env-file deploy/.env.production -f deploy/compose.yaml up -d --build
docker compose --env-file deploy/.env.production -f deploy/compose.yaml ps
docker compose --env-file deploy/.env.production -f deploy/compose.yaml logs --tail=100 web worker caddy
```

El servicio `migrate` aplica migraciones con su propio rol antes de que web arranque. Django y Celery se conectan con el rol de aplicación, que no es superusuario y no administra el esquema. Caddy sirve `/static/`, configura HTTPS y reenvía las solicitudes a Django. PostgreSQL, Redis y la aplicación no publican puertos directos a Internet. Las imágenes privadas permanecen en un volumen que solo montan Django y el trabajador.

Crea el primer usuario administrador:

```bash
docker compose --env-file deploy/.env.production -f deploy/compose.yaml run --rm web python manage.py createsuperuser
```

Abre `https://<DOMAIN>/accounts/login/` y verifica con datos de demostración que las pantallas carguen, que el visor privado funcione y que el trabajador Celery procese una imagen sintética.

## 4. Recordatorios de citas por WhatsApp

SADiR presenta las próximas citas en el panel. El personal registra la autorización del paciente en su ficha y verifica su número celular. El botón **Revisar y enviar mensaje** abre WhatsApp con el destinatario y un texto predeterminado; el personal revisa y envía el mensaje manualmente. No se configura una aplicación de Meta, webhook, token ni número de WhatsApp Business. El mensaje no incluye diagnóstico ni tratamiento y los pacientes de demostración no se pueden contactar.

## 5. Respaldos y operación

La aplicación incluye `manage.py backup_sadir`, que crea un archivo cifrado con PostgreSQL y `private_media` en el volumen `backup_files`. Ese volumen está en el mismo servidor y **no es un respaldo externo**. Copia los `.sadir` cifrados a un destino independiente, conserva la clave separada y ensaya la restauración antes de confiar en las copias. Supervisa el espacio de disco; cada radiografía consume almacenamiento.

## Estado conocido que se debe confirmar antes del alta

- La cuenta OCI y la aplicación Meta no existen todavía en el entorno compartido; deben ser creadas por el titular.
- Las seis variables de WhatsApp están vacías localmente.
- La cuenta Always Free requiere registro y verificación, puede no tener capacidad disponible y no constituye una plataforma con SLA para el funcionamiento de una clínica.
- Esta receta no autoriza por sí sola la transferencia de información clínica a Oracle, Meta o Roboflow. Para la primera puesta en marcha usa únicamente datos sintéticos.
