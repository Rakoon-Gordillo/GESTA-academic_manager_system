from django.test import TestCase
from django.contrib.auth import get_user_model
from django.core.management import call_command
from faker import Faker
from io import StringIO

from .factories import UsuarioFactory
from .models import (
    ActividadEvaluativa,
    Asignatura,
    Calificacion,
    Curso,
    DetalleAsistencia,
    Estudiante,
    Grado,
    PeriodoAcademico,
    RegistroAsistencia,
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
