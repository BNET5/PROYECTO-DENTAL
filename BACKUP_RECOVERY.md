# Respaldos y recuperación

**Estado: implementado como comandos programables.** SADiR crea un archivo cifrado de la base de datos y de `private_media/`; consulta [BACKUP_OPERATIONS.md](./BACKUP_OPERATIONS.md) para preparar la clave, programar copias y restaurarlas.

La clínica debe aprobar responsable, frecuencia, retención y almacenamiento externo protegido. Mantén la clave separada del respaldo, limita su acceso y prueba la restauración periódicamente en un entorno separado. El volumen PostgreSQL de Compose no sustituye una copia externa.
