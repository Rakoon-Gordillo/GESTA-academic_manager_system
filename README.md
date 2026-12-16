# GESTA — Sistema de gestión académica

GESTA es una aplicación web para apoyar la gestión académica de una institución educativa. Reúne funciones para administrar usuarios, cursos y asignaturas, y para gestionar procesos como asistencia, calificaciones, observaciones, mensajería y seguimiento académico. El sistema cuenta con un frontend en React y TypeScript y una API desarrollada con Django REST Framework.

## Equipo del proyecto

- Integrante 1: Juan Felipe Pastrana Ramirez
- Integrante 2: Nathalia Diaz
- Integrante 3: Juan Sebastian Gordillo


## Repositorios

Repositorio del proyecto:

- **Repositorio:** Gesta 
- **URL:** https://github.com/Rakoon-Gordillo/Proyecto-Final---Ingesoft-II-GESTA-.git

Este proyecto se basó en el siguiente repositorio:
- **URL:** https://github.com/Lemiusu/GESTA-DJANGO

## Ejecutar todo con Docker

1. Copia `.env.example` como `.env`. Si reutilizas el volumen anterior, conserva
   `POSTGRES_USER=admin` y `POSTGRES_PASSWORD=qwerty`: las variables solo crean
   credenciales cuando PostgreSQL inicializa un volumen vacío.
   Si todavía está activo el contenedor anterior `postgredb`, detenlo antes de
   iniciar la nueva pila para liberar el puerto y el volumen compartido:

   ```powershell
   docker stop postgredb
   ```

   Esto no elimina el contenedor ni sus datos; no uses `docker rm` ni
   `docker compose down --volumes` si quieres conservarlos.
2. Desde la raíz del proyecto, construye e inicia los servicios:

   ```powershell
   Copy-Item .env.example .env
   docker compose up --build
   ```

3. Abre <http://localhost:8080>. La API está disponible en
   <http://localhost:8000/api>.

El backend espera a que PostgreSQL esté listo, aplica las migraciones de Django
y recopila los archivos estáticos antes de iniciar. PostgreSQL conserva los
datos en el volumen `volpostgres`. Para cargar los datos de prueba (incluidos
usuarios con la contraseña común `Prueba123!`), ejecuta:

```powershell
docker compose --profile seed run --rm seed
```

La carga de prueba es opcional; usa el comando idempotente
`python manage.py llenar` y genera 20 estudiantes por curso. No la ejecutes en
una base con datos reales. Antes de exponer el servicio fuera de un entorno
local, configura credenciales seguras en Django y PostgreSQL.

Las cuentas relacionadas para probar el mismo curso (`6°A - Prueba`) son:

| Rol | Usuario |
| --- | --- |
| Administrador | `prueba_administrador` |
| Coordinador | `prueba_coordinador` |
| Docente titular y de Español | `prueba_docente_espanol` |
| Estudiante | `prueba_estudiante_6_01` |
| Acudiente de ese estudiante | `prueba_acudiente_6_01` |

Todas usan la contraseña `Prueba123!`. El estudiante está matriculado en ese
curso, vinculado al acudiente indicado y tiene como docente titular al docente
de Español. Son credenciales únicamente para desarrollo y pruebas.

## Ejecutar en desarrollo

### Backend

1. Inicia PostgreSQL desde la carpeta del proyecto:

   ```powershell
   docker compose up -d database
   ```

2. Desde `GESTA`, instala dependencias y levanta Django:

   ```powershell
   cd GESTA
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r ..\requirements.txt
   py manage.py migrate
   py manage.py createsuperuser
   py manage.py runserver 127.0.0.1:8000
   ```

   Al crear la primera cuenta, ingresa `administrador` cuando Django solicite
   el rol. Esa cuenta inicial habilita el acceso a la gestión de usuarios.

### Frontend

En otra terminal, desde `frontend`:

```powershell
cd frontend
npm install
npm run dev
```

Abre <http://localhost:5173>. El frontend consulta la API en
`http://localhost:8000/api` y Django permite solicitudes locales desde Vite.

## Estado funcional

La especificación de historias de usuario está en
[`Docs/Analysis/Análisis_de_proyecto.pdf`](Docs/Analysis/Análisis_de_proyecto.pdf).
La revisión del código actual identifica 88 historias de usuario (HU), agrupadas
por seis roles:

Los números HU de la tabla son los de cada sección del PDF; por ejemplo, HU-1
de Docente y HU-1 de Estudiante son historias distintas.

| Rol | Completas | Parciales | Pendientes |
| --- | --- | --- | --- |
| Docente | 13: 1–8, 12, 15, 17, 19, 21 | 5: 9–11, 20, 22 | 5: 13, 14, 16, 18, 23 |
| Estudiante | 7: 1, 2, 5, 6, 8, 10, 11 | 1: 7 | 4: 3, 4, 9, 12 |
| Coordinador | 9: 1–6, 8, 14, 15 | 2: 7, 13 | 6: 9–12, 16, 17 |
| Acudiente | 6: 1, 2, 5, 8, 10, 13 | 5: 6, 7, 11, 14, 16 | 5: 3, 4, 9, 12, 15 |
| Directivo | 0 | 0 | 9: 1–9 |
| Administrador | 8: 1–8 | 0 | 3: 9–11 |
| **Total** | **43** | **13** | **32** |

Con un criterio estricto, están cubiertas 43 de 88 HU (48.9%). Si se cuentan
también las parcialmente implementadas como avance, hay código para 56 de 88
(63.6%). Una HU se considera cubierta cuando su flujo y comportamiento
solicitado están disponibles de punta a punta; tener solo una pantalla, modelo
o endpoint se considera parcial. Esta es una revisión estática del código, no
una certificación de aceptación en ejecución.

El frontend React/TypeScript está en `frontend`. El backend Django implementa
una API REST con autenticación JWT y endpoints para dashboards, estudiantes,
asistencia, calificaciones, observaciones, mensajes y alertas. La API cubre
varios flujos, pero no todas las historias están integradas o terminadas.

El rol Administrador ya puede iniciar sesión, crear y editar usuarios, asignar
roles, desactivar cuentas sin borrarlas y vincular/desvincular acudientes con
estudiantes. También puede configurar años lectivos, periodos, grados, grupos
y asignaturas; asignar docentes titulares y por asignatura; y matricular
estudiantes. Las operaciones administrativas tienen endpoints protegidos por
rol. La migración `0003_aniolectivo_periodoacademico_anio_lectivo.py` añade el
año lectivo y asocia los periodos nuevos; los periodos anteriores conservan la
compatibilidad y pueden vincularse a un año desde el panel.

La importación de usuarios admite CSV (no XLSX), con revisión previa y
confirmación transaccional. Detecta usuarios/correos duplicados, valida roles,
contraseñas, cursos y vínculos con acudientes. Acepta hasta 5 MB y 1000
registros por importación. Las columnas requeridas son
`rol,username,password,nombres,apellidos`; también se pueden incluir
`email,telefono,curso_id,acudiente_username`. Cada estudiante requiere el UUID
de un grupo existente en `curso_id`; el acudiente es opcional y se referencia
por username. El CSV contiene contraseñas iniciales: debe manejarse y
compartirse por un canal seguro.

Los cambios actuales incluyen el registro de asistencia como presente,
ausente, tardanza o justificado (con motivo obligatorio), y la validación en
backend de que las ponderaciones de una asignatura y periodo sumen 100% antes
de guardar notas. Hay pruebas enfocadas para esas validaciones en
`GESTA/polls/tests.py`. Estas mejoras cierran criterios concretos; no cada
criterio adicional se cuenta como una HU nueva.

### Pendientes principales

- Las nueve historias de Directivo aún no tienen rol ni flujos propios.
- Faltan, entre otras, configurar políticas institucionales, el cambio y
  recuperación de contraseña, la aprobación e historial de cambios de notas,
  la detección automática del riesgo, el tablón institucional, los recursos
  educativos y la exportación de reportes.
- Algunos flujos de mensajería y dashboards tienen acciones o datos parciales;
  por ejemplo, responder mensajes no está conectado y parte de las
  notificaciones se envía por rol, no según la relación estudiante-acudiente.



Para comprobar la compilación del frontend:

```powershell
cd frontend
npm run build
npm run lint
```