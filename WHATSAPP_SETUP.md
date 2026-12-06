# WhatsApp Business Platform

SADiR cuenta con un cliente para enviar plantillas oficiales de WhatsApp Cloud API y un webhook firmado de Meta para verificar la suscripción, recibir estados de entrega y registrar solicitudes de baja. **La conexión real no se activa hasta contar con las credenciales, el número empresarial y una plantilla aprobada de la clínica.**

## Activación

1. En Meta for Developers crea o selecciona la aplicación empresarial, habilita WhatsApp y completa la verificación requerida para la clínica.
2. Obtén el ID del número de teléfono, un token de acceso con los permisos requeridos y el secreto de la aplicación. Mantén esos secretos en `.env` local o en el gestor de secretos del despliegue; nunca los compartas en el chat ni los agregues al repositorio.
3. Crea y aprueba en Meta una plantilla de recordatorio cuyo cuerpo tenga, en este orden, tres variables de texto: nombre, fecha y hora. Anota el nombre exacto de la plantilla y el código de idioma aprobado. La plantilla no debe incluir motivos clínicos.
4. Copia `.env.example` a `.env` y completa:

   ```dotenv
   WHATSAPP_API_VERSION=vXX.X
   WHATSAPP_PHONE_NUMBER_ID=...
   WHATSAPP_ACCESS_TOKEN=...
   WHATSAPP_APP_SECRET=...
   WHATSAPP_WEBHOOK_VERIFY_TOKEN=...
   WHATSAPP_APPOINTMENT_TEMPLATE=nombre_de_plantilla_aprobada
   WHATSAPP_TEMPLATE_LANGUAGE=es
   ```

   Reemplaza `vXX.X` por una versión Graph API vigente admitida por la aplicación Meta.
5. Publica SADiR en un entorno de prueba o producción detrás de HTTPS y configura en Meta la URL pública `https://<dominio>/whatsapp/webhook/`, con el mismo token de verificación. `localhost` no es accesible para Meta. Suscribe el webhook a los campos de mensajes y confirma en Meta que la URL quedó verificada. No expongas una base de datos clínica de desarrollo a Internet.
6. Desde **WhatsApp** en SADiR, prueba primero con un número autorizado y una plantilla aprobada. Registra el consentimiento del paciente antes de enviar.

Con Docker Compose, exporta las variables en el entorno de Compose (o usa un `.env` no versionado en la raíz); el servicio pasa esas variables y conserva las radiografías en el volumen `private_media`.


## Límites y privacidad

- Solo se envían plantillas y datos administrativos (nombre y horario); nunca radiografías, diagnósticos ni motivos de consulta.
- No se permite el envío si falta consentimiento vigente, teléfono válido o configuración completa. Se registra cada solicitud y se evitan recordatorios duplicados para una cita.
- Los estados enviados, entregados, leídos o fallidos se actualizan por webhook firmado. Se guardan metadatos de mensajes entrantes, no el contenido del mensaje. Las respuestas “BAJA”, “STOP”, “CANCELAR” y “NO RECIBIR” revocan el consentimiento.
- Meta puede cambiar versiones, requisitos, políticas o límites; verifica la documentación oficial antes de producción.
- La pantalla distingue configuración faltante de un envío aceptado por Meta. Una aceptación no garantiza entrega al destinatario.
- Para enviar, SADiR necesita versión de API, ID del número, token y nombre de plantilla aprobada. El secreto de aplicación y el token de verificación se usan para el webhook; su estado se muestra por separado.
