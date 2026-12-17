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

Los permisos de odontología se aplican también al objeto paciente: cada odontólogo consulta únicamente los expedientes que tiene asignados. El administrador administra asignaciones desde el panel de Django; al registrar una cita, el profesional seleccionado se asigna al paciente. La migración de asignaciones conserva las relaciones deducibles de pacientes creados por odontólogos y citas existentes. La recepcionista puede consultar la información administrativa permitida, pero no las historias clínicas.
