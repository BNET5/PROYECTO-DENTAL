# Base de datos — esquema inicial

Las migraciones Django son la fuente de verdad del esquema. SQLite sirve solo para desarrollo. Docker Compose configura PostgreSQL para el perfil local contenedorizado.

## Entidades actuales

- `accounts.User`: cuenta Django con rol básico.
- `patients.Patient`: datos administrativos mínimos, documento único y usuario creador.
- `medical_records.MedicalRecord`: historia clínica uno-a-uno con paciente.
- `medical_records.MedicalRecordVersion`: snapshot de campos clínicos previo a cada actualización.
- `appointments.Appointment`: agenda, odontólogo, estado y duración.
- `odontograms.OdontogramFinding`: hallazgo dental por nomenclatura FDI, pieza y superficie.
- `treatments.Treatment`: tratamiento, pieza opcional, costo opcional, estado y profesional.
- `audit.AuditEvent`: eventos de acceso/operación con metadatos mínimos.

Las entidades usan claves foráneas protegidas para evitar borrar registros clínicos referenciados. No existe aún política legal de retención ni mecanismo de anonimización.

## Pendiente antes de producción

Definir revisión de acceso por objeto, concurrencia de agenda en base de datos, estados/auditoría más completos, retención y conservación conforme a requisitos aplicables. No alterar una base de producción mediante cambios manuales; revisar migraciones y respaldar antes de migrar.
