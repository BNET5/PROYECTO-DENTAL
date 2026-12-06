# Copias de seguridad y recuperación

SADiR incluye comandos para crear y restaurar copias cifradas de la base de datos y los archivos de `private_media/`. El formato usa AES-256-GCM; la clave se configura mediante `BACKUP_ENCRYPTION_KEY`.

## Preparar la clave

Genera una clave una sola vez:

```powershell
python manage.py backup_sadir --generate-key
```

Guárdala en un gestor de secretos y configúrala en el `.env` local como `BACKUP_ENCRYPTION_KEY=...`. No la guardes en Git ni junto a las copias.

## Crear copias periódicas

```powershell
python manage.py backup_sadir
```

El comando crea `backups/sadir-<fecha>.sadir`. Programa la ejecución con el Programador de tareas de Windows o cron y copia el archivo cifrado a un medio externo protegido. Mantén varias generaciones según la política de retención de la clínica.

## Restaurar

Prepara una base de datos vacía, ejecuta las migraciones y luego restaura:

```powershell
python manage.py migrate
python manage.py restore_sadir ruta/al/respaldo.sadir --confirm-restore
```

El comando carga los datos y recupera los archivos privados. Haz una copia de la base de datos actual antes de restaurar y prueba el procedimiento en un entorno separado. El volumen PostgreSQL de Compose no sustituye una copia externa.

Las copias contienen información personal y clínica. Si se pierde la clave, el archivo no se puede recuperar.
