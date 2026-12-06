# Integraciones externas

## IA odontológica

Medecro AI, Pearl Second Opinion y VideaHealth/VideaAI requieren verificación directa de documentación oficial, acceso comercial desde Bolivia, autenticación, formatos, privacidad, retención, costos y credenciales autorizadas. Hasta completar esa evaluación no se envían radiografías ni se implementan endpoints especulativos.

Los adaptadores `MedecroProvider`, `PearlProvider` y `VideaProvider` cumplen una interfaz `DentalAIProvider`, pero lanzan un error explícito de configuración faltante. No realizan llamadas HTTP ni inventan endpoints. Se habilitarán cuando existan contratos/API verificables para el proveedor elegido.

## WhatsApp

SADiR tiene una integración preparada para WhatsApp Business Platform Cloud API: envío de plantillas de recordatorio, registro de consentimiento, webhook con verificación HMAC y actualización de estados. El envío/recepción real depende de credenciales, un número, plantilla aprobada y una URL HTTPS configurados por la clínica. Sin esos datos, el sistema informa que está pendiente y no simula actividad. Consulta [WHATSAPP_SETUP.md](./WHATSAPP_SETUP.md) para activación.

## Radiografías

Los archivos DICOM, JPEG, PNG y TIFF admitidos se almacenan de forma privada y se asocian al expediente del paciente. Para DICOM, SADiR valida los píxeles y sirve una vista previa PNG, conservando el archivo DICOM original para descarga. El adaptador opcional Roboflow Serverless API puede enviar una imagen al modelo `proyecto/version` configurado, únicamente cuando el personal confirma que existe autorización para compartirla. El servicio factura en créditos de acuerdo con el modelo; no se asume inferencia gratuita. No se incluye modelo dental ni se garantiza detección clínica; verifica y valida el modelo antes de usarlo, y exige revisión odontológica del resultado.
