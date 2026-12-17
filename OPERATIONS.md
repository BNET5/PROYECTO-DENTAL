# Operación de SADiR

Los procesos recurrentes se ejecutan como comandos de Django. Deben programarse en el mismo entorno virtual (o contenedor) de SADiR.

## Recordatorios manuales de citas

El panel muestra las citas de los próximos siete días. Para preparar un aviso, registra primero la autorización del paciente en su ficha y verifica su celular. El botón abre WhatsApp con el número y un texto listo para revisar; el personal debe pulsar **Enviar**. SADiR no envía mensajes automáticamente ni requiere una cuenta de Meta. Los pacientes de demostración quedan excluidos.

## Copias de seguridad

Programa diariamente:

```powershell
.\.venv\Scripts\python.exe manage.py backup_sadir
```

Configura `BACKUP_ENCRYPTION_KEY` antes de ejecutar los comandos. Revisa los registros de la tarea y conserva copias en un almacenamiento externo protegido. La clínica debe definir la retención y probar la restauración en un entorno separado.
