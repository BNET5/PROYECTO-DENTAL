# Arquitectura inicial

La aplicación usa Django como backend monolítico modular, Django ORM y SQLite para desarrollo local. PostgreSQL está definido como opción para Compose. Las aplicaciones actuales son `accounts`, `patients`, `medical_records` y `audit`; las plantillas y CSS se sirven localmente sin CDN.

```text
Navegador
   | HTTP local (desarrollo)
Django: autenticación + roles + formularios
   | ORM
SQLite (local) / PostgreSQL (Compose)
```

La historia clínica se vincula uno a uno con el paciente. Antes de actualizarla, se conserva un snapshot JSON de los campos clínicos previos. Los eventos de auditoría guardan actor, acción, tipo/ID de recurso y fecha, sin copiar contenido clínico.

Esta versión no implementa permisos granulares por odontólogo/paciente. Los roles de odontólogo y administrador pueden acceder a todas las historias existentes; esta restricción debe resolverse antes de uso clínico real.
