# Operación programada de SADiR

Los procesos recurrentes se ejecutan como comandos de Django. Deben programarse en el mismo entorno virtual (o contenedor) de SADiR.

## Recordatorios de citas

Configura primero WhatsApp Business con credenciales y una plantilla aprobada. Registra el consentimiento vigente del paciente. El comando envía recordatorios para citas dentro de las siguientes 24 horas, omite pacientes sin consentimiento y evita reenviar si ya existe un mensaje activo para esa cita.

```powershell
.\.venv\Scripts\python.exe manage.py send_appointment_reminders
```

En Windows, crea una tarea del Programador de tareas que ejecute este comando cada hora. En Linux, una entrada cron equivalente es:

```cron
0 * * * * /ruta/al/proyecto/.venv/bin/python /ruta/al/proyecto/manage.py send_appointment_reminders
```

## Copias de seguridad

Programa diariamente:

```powershell
.\.venv\Scripts\python.exe manage.py backup_sadir
```

Configura `BACKUP_ENCRYPTION_KEY` antes de ejecutar los comandos. Revisa los registros de la tarea y conserva copias en un almacenamiento externo protegido. La clínica debe definir la retención y probar la restauración en un entorno separado.
