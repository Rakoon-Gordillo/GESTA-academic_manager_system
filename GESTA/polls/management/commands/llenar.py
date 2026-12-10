from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from faker import Faker

from polls.factories import UsuarioFactory
from polls.models import (
    Acudiente,
    ActividadEvaluativa,
    Asignatura,
    Calificacion,
    Coordinador,
    Curso,
    DetalleAsistencia,
    Docente,
    Estudiante,
    Grado,
    PeriodoAcademico,
    RegistroAsistencia,
)


MATERIAS = (
    ('espanol', 'Español'),
    ('matematicas', 'Matemáticas'),
    ('ciencias_naturales', 'Ciencias Naturales'),
    ('ciencias_sociales', 'Ciencias Sociales'),
    ('ingles', 'Inglés'),
    ('educacion_fisica', 'Educación Física'),
    ('tecnologia', 'Tecnología e Informática'),
    ('artistica', 'Educación Artística'),
)


class Command(BaseCommand):
    help = 'Crea datos de prueba para un colegio de 6.º a 11.º.'

    PASSWORD_PRUEBA = 'Prueba123!'
    MODELOS_PERFIL = {
        'acudiente': Acudiente,
        'docente': Docente,
        'coordinador': Coordinador,
        'estudiante': Estudiante,
    }

    def add_arguments(self, parser):
        parser.add_argument(
            '--estudiantes-por-curso',
            type=int,
            default=20,
            help='Cantidad de estudiantes por curso (por defecto: 20).',
        )

    @transaction.atomic
    def handle(self, *args, **options):
        cantidad_estudiantes = options['estudiantes_por_curso']
        if cantidad_estudiantes < 1:
            raise CommandError('--estudiantes-por-curso debe ser mayor que cero.')

        self.fake = Faker('es_CO')
        self.fake.seed_instance(2026)

        nombre, apellido = self._nombre_aleatorio()
        self._obtener_usuario(
            rol='administrador',
            username='prueba_administrador',
            first_name=nombre,
            last_name=apellido,
        )

        hoy = date.today()
        periodo = PeriodoAcademico.objects.filter(activo=True).first()
        if periodo is None:
            periodo, _ = PeriodoAcademico.objects.update_or_create(
                nombre=f'Periodo de prueba {hoy.year}',
                defaults={
                    'fecha_inicio': date(hoy.year, 1, 1),
                    'fecha_fin': date(hoy.year, 12, 31),
                    'activo': True,
                },
            )

        nombre, apellido = self._nombre_aleatorio()
        coordinador = self._obtener_usuario(
            rol='coordinador',
            username='prueba_coordinador',
            first_name=nombre,
            last_name=apellido,
        )
        docentes = {}
        for slug, _ in MATERIAS:
            nombre, apellido = self._nombre_aleatorio()
            docentes[slug] = self._obtener_usuario(
                rol='docente',
                username=f'prueba_docente_{slug}',
                first_name=nombre,
                last_name=apellido,
            )

        cantidad_cursos = 0
        cantidad_asignaturas = 0
        cantidad_actividades = 0
        cantidad_calificaciones = 0

        for nivel in range(6, 12):
            nombre_grado = f'{nivel}° - Prueba'
            grado, _ = Grado.objects.update_or_create(
                nombre=nombre_grado,
                defaults={'nivel': nivel},
            )
            docente_titular = docentes[
                MATERIAS[(nivel - 6) % len(MATERIAS)][0]
            ].docente
            curso, _ = Curso.objects.update_or_create(
                grado=grado,
                nombre=f'{nivel}°A - Prueba',
                defaults={'docente_titular': docente_titular},
            )
            cantidad_cursos += 1

            estudiantes = self._crear_estudiantes(
                nivel=nivel,
                curso=curso,
                cantidad=cantidad_estudiantes,
            )
            registro, _ = RegistroAsistencia.objects.update_or_create(
                curso=curso,
                fecha=hoy,
                defaults={'cerrado': False},
            )
            self._crear_detalles_asistencia(registro, estudiantes, coordinador)

            for indice_materia, (slug, nombre_materia) in enumerate(MATERIAS):
                asignatura, _ = Asignatura.objects.update_or_create(
                    curso=curso,
                    nombre=nombre_materia,
                    defaults={'docente': docentes[slug].docente},
                )
                cantidad_asignaturas += 1

                actividad, _ = ActividadEvaluativa.objects.update_or_create(
                    asignatura=asignatura,
                    periodo_academico=periodo,
                    nombre='Evaluación de periodo',
                    defaults={
                        'porcentaje': Decimal('100.00'),
                        'estado': 'publicada',
                        'fecha_publicacion': timezone.now(),
                        'publicado_por': coordinador,
                    },
                )
                cantidad_actividades += 1

                for indice_estudiante, estudiante in enumerate(estudiantes, start=1):
                    valor = Decimal('2.50') + Decimal(
                        (indice_estudiante + indice_materia + nivel) % 26
                    ) / Decimal('10')
                    Calificacion.objects.update_or_create(
                        actividad_evaluativa=actividad,
                        estudiante=estudiante,
                        defaults={'valor': valor},
                    )
                    cantidad_calificaciones += 1

        self.stdout.write(self.style.SUCCESS(
            'Colegio de prueba listo: 6 grados, '
            f'{cantidad_cursos} cursos, {cantidad_asignaturas} asignaturas, '
            f'{cantidad_estudiantes * 6} estudiantes, {cantidad_actividades} '
            f'actividades y {cantidad_calificaciones} calificaciones.'
        ))
        self.stdout.write(
            'Se usó un periodo activo y se creó un registro de asistencia por curso. '
            'La contraseña para las cuentas de prueba es Prueba123!.'
        )

    def _obtener_usuario(self, *, rol, username, first_name, last_name, datos_perfil=None):
        modelo_usuario = get_user_model()
        datos_usuario = {
            'first_name': first_name,
            'last_name': last_name,
            'email': f'{username}@prueba.local',
        }
        usuario = modelo_usuario.objects.filter(username=username).first()

        if usuario is None:
            return UsuarioFactory.crear(
                rol=rol,
                username=username,
                password=self.PASSWORD_PRUEBA,
                datos_perfil=datos_perfil,
                **datos_usuario,
            )

        if usuario.rol != rol:
            raise CommandError(
                f'El usuario "{username}" ya existe con el rol "{usuario.rol}".'
            )

        for campo, valor in datos_usuario.items():
            setattr(usuario, campo, valor)
        usuario.set_password(self.PASSWORD_PRUEBA)
        usuario.save(update_fields=[*datos_usuario.keys(), 'password'])

        modelo_perfil = self.MODELOS_PERFIL.get(rol)
        if modelo_perfil is not None:
            modelo_perfil.objects.update_or_create(
                usuario=usuario,
                defaults=datos_perfil or {},
            )
        return usuario

    def _crear_estudiantes(self, *, nivel, curso, cantidad):
        estudiantes = []
        niveles_riesgo = ('bajo', 'bajo', 'bajo', 'medio', 'alto')

        for numero in range(1, cantidad + 1):
            identificador = f'{nivel}_{numero:02d}'
            nombre_acudiente, apellido_acudiente = self._nombre_aleatorio()
            acudiente = self._obtener_usuario(
                rol='acudiente',
                username=f'prueba_acudiente_{identificador}',
                first_name=nombre_acudiente,
                last_name=apellido_acudiente,
                datos_perfil={'telefono': f'300{nivel}{numero:06d}'},
            )
            riesgo = niveles_riesgo[(numero - 1) % len(niveles_riesgo)]
            tiene_condicion = numero % 12 == 0
            nombre_estudiante, apellido_estudiante = self._nombre_aleatorio()
            usuario = self._obtener_usuario(
                rol='estudiante',
                username=f'prueba_estudiante_{identificador}',
                first_name=nombre_estudiante,
                last_name=apellido_estudiante,
                datos_perfil={
                    'curso': curso,
                    'acudiente': acudiente.acudiente,
                    'riesgo': riesgo,
                    'es_repitente': numero % 10 == 0,
                    'tiene_condicion_especial': tiene_condicion,
                    'descripcion_condicion': (
                        'Condición de prueba' if tiene_condicion else None
                    ),
                },
            )
            estudiantes.append(usuario.estudiante)

        return estudiantes

    def _nombre_aleatorio(self):
        return self.fake.first_name(), self.fake.last_name()

    @staticmethod
    def _crear_detalles_asistencia(registro, estudiantes, coordinador):
        estados = ('presente', 'presente', 'tardanza', 'ausente', 'justificado')
        for indice, estudiante in enumerate(estudiantes):
            estado = estados[indice % len(estados)]
            DetalleAsistencia.objects.update_or_create(
                registro_asistencia=registro,
                estudiante=estudiante,
                defaults={
                    'estado': estado,
                    'motivo_justificacion': (
                        'Novedad de prueba'
                        if estado in ('ausente', 'justificado')
                        else ''
                    ),
                    'modificado_por': coordinador,
                },
            )
