from django.test import TestCase
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.utils import timezone
from datetime import timedelta
from decimal import Decimal
from faker import Faker
from io import StringIO
from rest_framework import status
from rest_framework.test import APIClient

from .factories import UsuarioFactory
from .models import (
    Acudiente,
    ActividadEvaluativa,
    Asignatura,
    Calificacion,
    Curso,
    DetalleAsistencia,
    Estudiante,
    Grado,
    PeriodoAcademico,
    RegistroAsistencia,
    AnioLectivo,
)


User = get_user_model()


class UsuarioFactoryTestCase(TestCase):
    def test_crea_usuario_con_perfil_del_rol(self):
        usuario = UsuarioFactory.crear(
            rol='estudiante',
            username='estudiante.prueba',
            password='clave-segura',
            first_name='Estudiante',
            datos_perfil={'riesgo': 'bajo'},
        )

        self.assertEqual(usuario.rol, 'estudiante')
        self.assertTrue(Estudiante.objects.filter(usuario=usuario).exists())
        self.assertTrue(usuario.check_password('clave-segura'))

    def test_crea_usuarios_y_perfiles_para_todos_los_roles(self):
        for rol, _ in User.ROL_CHOICES:
            with self.subTest(rol=rol):
                datos_perfil = {'telefono': '3001234567'} if rol == 'acudiente' else {}
                usuario = UsuarioFactory.crear(
                    rol=rol,
                    username=f'{rol}.prueba',
                    datos_perfil=datos_perfil,
                )

                self.assertEqual(usuario.rol, rol)
                if rol == 'administrador':
                    self.assertIsNone(getattr(usuario, rol, None))
                else:
                    self.assertIsNotNone(getattr(usuario, rol, None))

    def test_rol_invalido_no_crea_usuario(self):
        with self.assertRaises(ValueError):
            UsuarioFactory.crear(rol='invalido', username='usuario.invalido')

        self.assertEqual(User.objects.count(), 0)

    def test_acudiente_sin_telefono_no_se_crea(self):
        with self.assertRaises(ValueError):
            UsuarioFactory.crear(rol='acudiente', username='acudiente.sin.telefono')

        self.assertEqual(User.objects.count(), 0)


class LlenarCommandTestCase(TestCase):
    def test_crea_colegio_y_se_puede_ejecutar_mas_de_una_vez(self):
        call_command('llenar', estudiantes_por_curso=1, stdout=StringIO())
        estudiante = User.objects.get(username='prueba_estudiante_6_01')
        nombre_generado = (estudiante.first_name, estudiante.last_name)
        self.assertTrue(all(nombre_generado))
        self.assertNotEqual(estudiante.first_name, 'Estudiante')

        call_command('llenar', estudiantes_por_curso=1, stdout=StringIO())
        estudiante.refresh_from_db()
        self.assertEqual(
            (estudiante.first_name, estudiante.last_name),
            nombre_generado,
        )
        self.assertTrue(estudiante.check_password('Prueba123!'))

        self.assertEqual(Grado.objects.filter(nivel__range=(6, 11)).count(), 6)
        self.assertEqual(Curso.objects.count(), 6)
        self.assertEqual(Asignatura.objects.count(), 48)
        self.assertEqual(Estudiante.objects.count(), 6)
        self.assertEqual(PeriodoAcademico.objects.filter(activo=True).count(), 1)
        self.assertEqual(ActividadEvaluativa.objects.count(), 48)
        self.assertEqual(Calificacion.objects.count(), 48)
        self.assertEqual(RegistroAsistencia.objects.count(), 6)
        self.assertEqual(DetalleAsistencia.objects.count(), 6)


class BulkUserTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        fake = Faker(['es_ES'])
        cls.usuarios_creados = []
        
        # Generamos 15 usuarios únicos de golpe
        for _ in range(15):
            username = fake.unique.user_name()  # .unique asegura que no se repitan
            user = User.objects.create_user(
                username=username,
                email=fake.unique.email(),
                password='password_de_prueba',
                first_name=fake.first_name(),
                last_name=fake.last_name()
            )
            cls.usuarios_creados.append(user)

    def test_conteo_usuarios(self):
        # Verifica que los 15 usuarios existan en la base de datos de pruebas
        self.assertEqual(User.objects.count(), 15)

    def test_primer_usuario_tiene_datos(self):
        primer_usuario = self.usuarios_creados[0]
        self.assertTrue(primer_usuario.email)


class GuardarNotaPonderacionTestCase(TestCase):
    def setUp(self):
        self.docente_usuario = UsuarioFactory.crear(
            rol='docente',
            username='docente.ponderacion',
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.docente_usuario)

        grado = Grado.objects.create(nombre='Grado 6', nivel=6)
        curso = Curso.objects.create(
            grado=grado,
            docente_titular=self.docente_usuario.docente,
            nombre='6A',
        )
        estudiante_usuario = UsuarioFactory.crear(
            rol='estudiante',
            username='estudiante.ponderacion',
            datos_perfil={'curso': curso},
        )
        self.estudiante = estudiante_usuario.estudiante
        self.asignatura = Asignatura.objects.create(
            curso=curso,
            docente=self.docente_usuario.docente,
            nombre='Matemáticas',
        )
        self.periodo = PeriodoAcademico.objects.create(
            nombre='Periodo 1',
            fecha_inicio=timezone.localdate(),
            fecha_fin=timezone.localdate() + timedelta(days=90),
        )
        self.actividad = ActividadEvaluativa.objects.create(
            asignatura=self.asignatura,
            periodo_academico=self.periodo,
            nombre='Taller',
            porcentaje=Decimal('40.00'),
            publicado_por=self.docente_usuario,
        )

    def registrar_nota(self):
        return self.client.post(
            '/api/calificaciones/notas/',
            {
                'estudianteId': str(self.estudiante.id),
                'actividadId': str(self.actividad.id),
                'valor': '4.5',
            },
            format='json',
        )

    def test_rechaza_notas_si_ponderaciones_no_suman_cien(self):
        ActividadEvaluativa.objects.create(
            asignatura=self.asignatura,
            periodo_academico=self.periodo,
            nombre='Quiz',
            porcentaje=Decimal('35.00'),
            publicado_por=self.docente_usuario,
        )

        response = self.registrar_nota()

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('75.00%', response.data['detail'])
        self.assertFalse(Calificacion.objects.exists())

    def test_acepta_nota_cuando_ponderaciones_suman_cien(self):
        ActividadEvaluativa.objects.create(
            asignatura=self.asignatura,
            periodo_academico=self.periodo,
            nombre='Quiz',
            porcentaje=Decimal('60.00'),
            publicado_por=self.docente_usuario,
        )

        response = self.registrar_nota()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(Calificacion.objects.get().valor, Decimal('4.5'))

    def test_calcula_ponderaciones_solo_para_asignatura_y_periodo_de_actividad(self):
        ActividadEvaluativa.objects.create(
            asignatura=self.asignatura,
            periodo_academico=self.periodo,
            nombre='Quiz',
            porcentaje=Decimal('60.00'),
            publicado_por=self.docente_usuario,
        )
        otra_asignatura = Asignatura.objects.create(
            curso=self.asignatura.curso,
            docente=self.docente_usuario.docente,
            nombre='Ciencias',
        )
        otro_periodo = PeriodoAcademico.objects.create(
            nombre='Periodo 2',
            fecha_inicio=self.periodo.fecha_fin + timedelta(days=1),
            fecha_fin=self.periodo.fecha_fin + timedelta(days=91),
        )
        ActividadEvaluativa.objects.create(
            asignatura=otra_asignatura,
            periodo_academico=self.periodo,
            nombre='Proyecto de ciencias',
            porcentaje=Decimal('25.00'),
            publicado_por=self.docente_usuario,
        )
        ActividadEvaluativa.objects.create(
            asignatura=self.asignatura,
            periodo_academico=otro_periodo,
            nombre='Examen periodo 2',
            porcentaje=Decimal('50.00'),
            publicado_por=self.docente_usuario,
        )

        response = self.registrar_nota()

        self.assertEqual(response.status_code, status.HTTP_200_OK)


class AsistenciaEstadosTestCase(TestCase):
    def setUp(self):
        self.docente = UsuarioFactory.crear(
            rol='docente',
            username='docente.asistencia.estados',
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.docente)

        grado = Grado.objects.create(nombre='Grado 7', nivel=7)
        self.curso = Curso.objects.create(
            grado=grado,
            docente_titular=self.docente.docente,
            nombre='7A',
        )
        self.estudiantes = []
        for indice in range(4):
            usuario = UsuarioFactory.crear(
                rol='estudiante',
                username=f'estudiante.asistencia.{indice}',
                datos_perfil={'curso': self.curso},
            )
            self.estudiantes.append(usuario.estudiante)

    def registrar(self, detalles):
        return self.client.post(
            '/api/asistencia/',
            {
                'curso_id': str(self.curso.id),
                'detalles': detalles,
            },
            format='json',
        )

    def test_guarda_por_separado_los_cuatro_estados_de_asistencia(self):
        estados = ['presente', 'ausente', 'tardanza', 'justificado']
        detalles = [
            {
                'estudiante_id': str(estudiante.id),
                'estado': estado,
                'motivo': 'Cita médica' if estado == 'justificado' else None,
            }
            for estudiante, estado in zip(self.estudiantes, estados)
        ]

        response = self.registrar(detalles)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        guardados = {
            detalle.estudiante_id: detalle.estado
            for detalle in DetalleAsistencia.objects.all()
        }
        self.assertEqual(
            guardados,
            {
                estudiante.id: estado
                for estudiante, estado in zip(self.estudiantes, estados)
            },
        )
        response_get = self.client.get(
            '/api/asistencia/',
            {'curso': str(self.curso.id), 'fecha': 'hoy'},
        )
        self.assertEqual(response_get.status_code, status.HTTP_200_OK)
        self.assertEqual(
            {
                str(estudiante['id']): estudiante['estado']
                for estudiante in response_get.data['7A']['estudiantes']
            },
            {
                str(estudiante.id): estado
                for estudiante, estado in zip(self.estudiantes, estados)
            },
        )

    def test_rechaza_estado_invalido_sin_guardar_registro_parcial(self):
        response = self.registrar([
            {
                'estudiante_id': str(self.estudiantes[0].id),
                'estado': 'presente',
            },
            {
                'estudiante_id': str(self.estudiantes[1].id),
                'estado': 'retardo',
            },
        ])

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(RegistroAsistencia.objects.exists())
        self.assertFalse(DetalleAsistencia.objects.exists())

    def test_requiere_motivo_para_estado_justificado(self):
        response = self.registrar([
            {
                'estudiante_id': str(self.estudiantes[0].id),
                'estado': 'justificado',
            },
        ])

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(RegistroAsistencia.objects.exists())

    def test_conserva_compatibilidad_con_codigos_presentes_y_ausentes(self):
        response = self.registrar([
            {
                'estudiante_id': str(self.estudiantes[0].id),
                'estado': 'P',
            },
            {
                'estudiante_id': str(self.estudiantes[1].id),
                'estado': 'A',
            },
        ])

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            set(DetalleAsistencia.objects.values_list('estado', flat=True)),
            {'presente', 'ausente'},
        )


class AdministracionUsuariosTestCase(TestCase):
    def setUp(self):
        self.administrador = User.objects.create_user(
            username='administrador.prueba',
            password='S3gura-Password-983!',
            rol='administrador',
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.administrador)

    def test_crea_usuario_y_perfil_segun_rol(self):
        response = self.client.post(
            '/api/administracion/usuarios/',
            {
                'username': 'acudiente.creado',
                'first_name': 'Ana',
                'last_name': 'Prueba',
                'email': 'ana@example.com',
                'rol': 'acudiente',
                'password': 'S3gura-Password-983!',
                'telefono': '3001234567',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        usuario = User.objects.get(username='acudiente.creado')
        self.assertEqual(usuario.rol, 'acudiente')
        self.assertTrue(usuario.check_password('S3gura-Password-983!'))
        self.assertEqual(response.data['telefono'], '3001234567')
        self.assertTrue(Acudiente.objects.filter(usuario=usuario, telefono='3001234567').exists())

    def test_no_crea_acudiente_sin_telefono(self):
        response = self.client.post(
            '/api/administracion/usuarios/',
            {
                'username': 'acudiente.sin.telefono',
                'rol': 'acudiente',
                'password': 'S3gura-Password-983!',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(username='acudiente.sin.telefono').exists())

    def test_desactiva_usuario_sin_eliminarlo(self):
        usuario = UsuarioFactory.crear(
            rol='docente',
            username='docente.desactivar',
        )

        response = self.client.patch(
            f'/api/administracion/usuarios/{usuario.id}/',
            {'is_active': False},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        usuario.refresh_from_db()
        self.assertFalse(usuario.is_active)
        self.assertTrue(User.objects.filter(pk=usuario.pk).exists())

    def test_asigna_un_nuevo_rol_y_crea_su_perfil(self):
        usuario = UsuarioFactory.crear(
            rol='estudiante',
            username='estudiante.cambio.rol',
        )

        response = self.client.patch(
            f'/api/administracion/usuarios/{usuario.id}/',
            {'rol': 'coordinador'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        usuario.refresh_from_db()
        self.assertEqual(usuario.rol, 'coordinador')
        self.assertTrue(hasattr(usuario, 'coordinador'))
        self.assertFalse(Estudiante.objects.filter(usuario=usuario).exists())

    def test_protege_historial_academico_al_intentar_cambiar_rol(self):
        grado = Grado.objects.create(nombre='Grado 8', nivel=8)
        curso = Curso.objects.create(grado=grado, nombre='8A')
        usuario = UsuarioFactory.crear(
            rol='estudiante',
            username='estudiante.con.curso',
            datos_perfil={'curso': curso},
        )

        response = self.client.patch(
            f'/api/administracion/usuarios/{usuario.id}/',
            {'rol': 'coordinador'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        usuario.refresh_from_db()
        self.assertEqual(usuario.rol, 'estudiante')
        self.assertTrue(Estudiante.objects.filter(usuario=usuario, curso=curso).exists())

    def test_vincula_y_desvincula_acudiente_de_estudiante(self):
        acudiente = UsuarioFactory.crear(
            rol='acudiente',
            username='acudiente.vinculo',
            datos_perfil={'telefono': '3001234567'},
        )
        estudiante = UsuarioFactory.crear(
            rol='estudiante',
            username='estudiante.vinculo',
        )

        response_vincular = self.client.post(
            '/api/administracion/vinculaciones/',
            {
                'estudiante_id': str(estudiante.estudiante.id),
                'acudiente_id': str(acudiente.acudiente.id),
            },
            format='json',
        )
        self.assertEqual(response_vincular.status_code, status.HTTP_201_CREATED)
        estudiante.estudiante.refresh_from_db()
        self.assertEqual(estudiante.estudiante.acudiente_id, acudiente.acudiente.id)

        response_desvincular = self.client.delete(
            f'/api/administracion/vinculaciones/{estudiante.estudiante.id}/'
        )
        self.assertEqual(response_desvincular.status_code, status.HTTP_204_NO_CONTENT)
        estudiante.estudiante.refresh_from_db()
        self.assertIsNone(estudiante.estudiante.acudiente_id)

    def test_rechaza_acceso_a_gestion_de_usuarios_para_otro_rol(self):
        docente = UsuarioFactory.crear(
            rol='docente',
            username='docente.sin.permiso.admin',
        )
        self.client.force_authenticate(user=docente)

        response = self.client.get('/api/administracion/usuarios/')

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class AdministracionAcademicaTestCase(TestCase):
    def setUp(self):
        self.administrador = User.objects.create_user(
            username='admin.academia',
            password='S3gura-Password-983!',
            rol='administrador',
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.administrador)

    def test_crea_anio_y_periodo_activos_con_fechas_validas(self):
        anio_response = self.client.post(
            '/api/administracion/academia/anios/',
            {
                'nombre': '2027',
                'fecha_inicio': '2027-01-15',
                'fecha_fin': '2027-11-30',
                'activo': True,
            },
            format='json',
        )
        self.assertEqual(anio_response.status_code, status.HTTP_201_CREATED)
        anio = AnioLectivo.objects.get(pk=anio_response.data['id'])

        periodo_response = self.client.post(
            '/api/administracion/academia/periodos/',
            {
                'nombre': 'Primer periodo',
                'anio_lectivo_id': str(anio.id),
                'fecha_inicio': '2027-01-15',
                'fecha_fin': '2027-05-30',
                'activo': True,
            },
            format='json',
        )
        self.assertEqual(periodo_response.status_code, status.HTTP_201_CREATED)
        anio.refresh_from_db()
        periodo = PeriodoAcademico.objects.get(pk=periodo_response.data['id'])
        self.assertTrue(anio.activo)
        self.assertTrue(periodo.activo)
        self.assertEqual(periodo.anio_lectivo_id, anio.id)

    def test_rechaza_periodo_fuera_de_fechas_del_anio(self):
        anio = AnioLectivo.objects.create(
            nombre='2028',
            fecha_inicio='2028-01-01',
            fecha_fin='2028-12-01',
        )
        response = self.client.post(
            '/api/administracion/academia/periodos/',
            {
                'nombre': 'Periodo inválido',
                'anio_lectivo_id': str(anio.id),
                'fecha_inicio': '2027-12-01',
                'fecha_fin': '2028-03-01',
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(PeriodoAcademico.objects.exists())

    def test_asigna_docente_a_grupo_y_asignatura_y_matricula_estudiante(self):
        docente = UsuarioFactory.crear(rol='docente', username='docente.asignacion')
        estudiante = UsuarioFactory.crear(rol='estudiante', username='estudiante.matricula')
        grado_response = self.client.post(
            '/api/administracion/academia/grados/',
            {'nombre': 'Grado 6', 'nivel': 6},
            format='json',
        )
        self.assertEqual(grado_response.status_code, status.HTTP_201_CREATED)
        curso_response = self.client.post(
            '/api/administracion/academia/cursos/',
            {
                'nombre': '6A',
                'grado_id': grado_response.data['id'],
                'docente_titular_id': str(docente.docente.id),
            },
            format='json',
        )
        self.assertEqual(curso_response.status_code, status.HTTP_201_CREATED)
        asignatura_response = self.client.post(
            '/api/administracion/academia/asignaturas/',
            {
                'nombre': 'Matemáticas',
                'curso_id': curso_response.data['id'],
                'docente_id': str(docente.docente.id),
            },
            format='json',
        )
        self.assertEqual(asignatura_response.status_code, status.HTTP_201_CREATED)
        matricula_response = self.client.post(
            '/api/administracion/matriculas/',
            {
                'estudiante_id': str(estudiante.estudiante.id),
                'curso_id': curso_response.data['id'],
            },
            format='json',
        )
        self.assertEqual(matricula_response.status_code, status.HTTP_200_OK)
        estudiante.estudiante.refresh_from_db()
        self.assertEqual(str(estudiante.estudiante.curso_id), curso_response.data['id'])
        self.assertEqual(str(asignatura_response.data['docente_id']), str(docente.docente.id))

    def test_importa_csv_solo_despues_de_confirmar_y_vincula_acudiente(self):
        grado = Grado.objects.create(nombre='Grado 7', nivel=7)
        curso = Curso.objects.create(grado=grado, nombre='7A')
        contenido = (
            'rol,username,password,nombres,apellidos,email,telefono,curso_id,acudiente_username\n'
            'acudiente,ana.guardian,S3gura-Password-983!,Ana,García,ana.guardian@example.com,3001234567,,\n'
            f'estudiante,estudiante.csv,S3gura-Password-983!,Luis,García,luis.csv@example.com,,{curso.id},ana.guardian\n'
            'docente,docente.csv,S3gura-Password-983!,Diana,Lopez,diana.csv@example.com,,,\n'
        )
        preview = self.client.post(
            '/api/administracion/importaciones/csv/',
            {'csv': contenido},
            format='json',
        )
        self.assertEqual(preview.status_code, status.HTTP_200_OK)
        self.assertTrue(preview.data['puede_importar'])
        self.assertEqual(User.objects.count(), 1)

        confirmacion = self.client.post(
            '/api/administracion/importaciones/csv/',
            {'csv': contenido, 'confirmar': True},
            format='json',
        )
        self.assertEqual(confirmacion.status_code, status.HTTP_201_CREATED)
        self.assertEqual(confirmacion.data['creados'], 3)
        estudiante = User.objects.get(username='estudiante.csv').estudiante
        self.assertEqual(estudiante.curso_id, curso.id)
        self.assertEqual(estudiante.acudiente.usuario.username, 'ana.guardian')
        self.assertTrue(User.objects.get(username='docente.csv').check_password('S3gura-Password-983!'))

    def test_importacion_rechaza_duplicados_sin_crear_usuarios(self):
        contenido = (
            'rol,username,password,nombres,apellidos,email,telefono,curso_id,acudiente_username\n'
            'docente,repetido,S3gura-Password-983!,Ana,García,ana1@example.com,,,\n'
            'docente,repetido,S3gura-Password-983!,Luis,García,luis1@example.com,,,\n'
        )
        response = self.client.post(
            '/api/administracion/importaciones/csv/',
            {'csv': contenido, 'confirmar': True},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(User.objects.count(), 1)
