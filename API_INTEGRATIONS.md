# Integraciones externas

## IA odontológica

Medecro AI, Pearl Second Opinion y VideaHealth/VideaAI requieren verificación directa de documentación oficial, acceso comercial desde Bolivia, autenticación, formatos, privacidad, retención, costos y credenciales autorizadas. Hasta completar esa evaluación no se envían radiografías ni se implementan endpoints especulativos.

Los adaptadores `MedecroProvider`, `PearlProvider` y `VideaProvider` cumplen una interfaz `DentalAIProvider`, pero lanzan un error explícito de configuración faltante. No realizan llamadas HTTP ni inventan endpoints. Se habilitarán cuando existan contratos/API verificables para el proveedor elegido.

## WhatsApp

Los recordatorios de cita se preparan dentro de SADiR y se envían manualmente desde WhatsApp: el sistema abre una conversación con el celular del paciente y un texto predeterminado que el personal revisa y envía. Se requiere autorización registrada del paciente. SADiR no usa WhatsApp Business Cloud API, webhooks ni credenciales de Meta.

## Radiografías

Los archivos DICOM, JPEG, PNG y TIFF admitidos se almacenan de forma privada y se asocian al expediente del paciente. Para DICOM, SADiR valida los píxeles y sirve una vista previa PNG, conservando el archivo DICOM original para descarga. El adaptador opcional Roboflow Serverless API puede enviar una imagen al modelo `proyecto/version` configurado, únicamente cuando el personal confirma que existe autorización para compartirla. El servicio factura en créditos de acuerdo con el modelo; no se asume inferencia gratuita. No se incluye modelo dental ni se garantiza detección clínica; verifica y valida el modelo antes de usarlo, y exige revisión odontológica del resultado.
