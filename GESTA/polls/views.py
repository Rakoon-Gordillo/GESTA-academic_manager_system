from django.shortcuts import render
from django.http import JsonResponse

# Create your views here.

import csv
import io
from datetime import date
from decimal import Decimal, InvalidOperation
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models.functions import Lower
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.db.models import Q, Sum
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.generics import RetrieveAPIView
from rest_framework.permissions import IsAuthenticated, AllowAny, BasePermission
from rest_framework.response import Response
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import (
    Usuario, Curso, Estudiante, RegistroAsistencia, DetalleAsistencia, Grado,
    Asignatura, Calificacion, ActividadEvaluativa, PeriodoAcademico,
    Observacion, Mensaje, DestinatarioMensaje, AlertaAcademica,
    Acudiente, AnioLectivo,
)
from .factories import UsuarioFactory
from .serializers import (
    UsuarioSerializer, EstudiantesListaSerializer, EstudiantePerfilSerializer,
    EstudianteCondicionSerializer, DetalleAsistenciaEditarSerializer,
    CalificacionesCoordinadorSerializer, ObservadorCoordinadorSerializer,
    ObservacionCrearSerializer, BandejaSerializer, MensajeCrearSerializer,
    MensajeResponderSerializer, DashboardCoordinadorSerializer,
    DashboardDocenteSerializer, AdministradorUsuarioSerializer,
    AdministradorAnioLectivoSerializer, AdministradorPeriodoAcademicoSerializer,
    AdministradorGradoSerializer, AdministradorCursoSerializer,
    AdministradorAsignaturaSerializer,
)


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token['rol'] = user.rol
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        data['user'] = UsuarioSerializer(self.user).data
        return data


class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer
    permission_classes = [AllowAny]


class CurrentUserView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UsuarioSerializer(request.user).data)


class IsAdministrador(BasePermission):
    message = 'Se requiere el rol de administrador.'

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.rol == 'administrador'
        )


class AdministradorUsuariosView(APIView):
    permission_classes = [IsAuthenticated, IsAdministrador]

    def get(self, request):
        usuarios = Usuario.objects.select_related(
            'acudiente', 'docente', 'coordinador', 'estudiante', 'estudiante__curso'
        ).order_by('last_name', 'first_name', 'username')
        return Response(AdministradorUsuarioSerializer(usuarios, many=True).data)

    def post(self, request):
        serializer = AdministradorUsuarioSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        usuario = serializer.save()
        return Response(
            AdministradorUsuarioSerializer(usuario).data,
            status=status.HTTP_201_CREATED,
        )


class AdministradorUsuarioDetalleView(APIView):
    permission_classes = [IsAuthenticated, IsAdministrador]

    def get(self, request, pk):
        usuario = get_object_or_404(Usuario, pk=pk)
        return Response(AdministradorUsuarioSerializer(usuario).data)

    def patch(self, request, pk):
        usuario = get_object_or_404(Usuario, pk=pk)
        if usuario.pk == request.user.pk and (
            request.data.get('is_active') is False
            or request.data.get('rol', usuario.rol) != 'administrador'
        ):
            return Response(
                {'detail': 'No puedes desactivar ni cambiar el rol de tu propia cuenta.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = AdministradorUsuarioSerializer(
            usuario, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        return Response(AdministradorUsuarioSerializer(serializer.save()).data)


class AdministradorVinculacionesView(APIView):
    permission_classes = [IsAuthenticated, IsAdministrador]

    def get(self, request):
        estudiantes = Estudiante.objects.select_related(
            'usuario', 'curso__grado', 'acudiente__usuario'
        ).order_by('usuario__last_name', 'usuario__first_name')
        return Response([
            {
                'estudiante_id': str(estudiante.id),
                'estudiante': f'{estudiante.usuario.first_name} {estudiante.usuario.last_name}'.strip(),
                'curso': estudiante.curso.nombre if estudiante.curso else None,
                'grado': (
                    estudiante.curso.grado.nombre
                    if estudiante.curso and estudiante.curso.grado else None
                ),
                'acudiente_id': str(estudiante.acudiente_id) if estudiante.acudiente_id else None,
                'acudiente': (
                    f'{estudiante.acudiente.usuario.first_name} '
                    f'{estudiante.acudiente.usuario.last_name}'.strip()
                    if estudiante.acudiente else None
                ),
            }
            for estudiante in estudiantes
        ])

    def post(self, request):
        estudiante_id = request.data.get('estudiante_id')
        acudiente_id = request.data.get('acudiente_id')
        if not estudiante_id or not acudiente_id:
            return Response(
                {'detail': 'estudiante_id y acudiente_id son obligatorios.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        estudiante = get_object_or_404(Estudiante, pk=estudiante_id)
        acudiente = get_object_or_404(Acudiente, pk=acudiente_id)
        if estudiante.acudiente_id and estudiante.acudiente_id != acudiente.id:
            return Response(
                {'detail': 'El estudiante ya tiene un acudiente vinculado. Desvincúlalo primero.'},
                status=status.HTTP_409_CONFLICT,
            )
        ya_vinculado = estudiante.acudiente_id == acudiente.id
        if not ya_vinculado:
            estudiante.acudiente = acudiente
            estudiante.save(update_fields=['acudiente'])

        return Response(
            {
                'estudiante_id': str(estudiante.id),
                'acudiente_id': str(acudiente.id),
                'detail': 'Vinculación guardada.',
            },
            status=status.HTTP_200_OK if ya_vinculado else status.HTTP_201_CREATED,
        )


class AdministradorDesvincularView(APIView):
    permission_classes = [IsAuthenticated, IsAdministrador]

    def delete(self, request, estudiante_id):
        estudiante = get_object_or_404(Estudiante, pk=estudiante_id)
        if estudiante.acudiente_id is None:
            return Response(
                {'detail': 'El estudiante no tiene un acudiente vinculado.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        estudiante.acudiente = None
        estudiante.save(update_fields=['acudiente'])
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdministradorCatalogoView(APIView):
    permission_classes = [IsAuthenticated, IsAdministrador]
    catalogos = {
        'anios': (AnioLectivo, AdministradorAnioLectivoSerializer),
        'periodos': (PeriodoAcademico, AdministradorPeriodoAcademicoSerializer),
        'grados': (Grado, AdministradorGradoSerializer),
        'cursos': (Curso, AdministradorCursoSerializer),
        'asignaturas': (Asignatura, AdministradorAsignaturaSerializer),
    }

    def get_catalogo(self, tipo):
        catalogo = self.catalogos.get(tipo)
        if not catalogo:
            return None, None
        return catalogo

    def get_queryset(self, tipo, modelo):
        queryset = modelo.objects.all().order_by('nombre')
        if tipo == 'periodos':
            return queryset.select_related('anio_lectivo')
        if tipo == 'cursos':
            return queryset.select_related('grado', 'docente_titular__usuario')
        if tipo == 'asignaturas':
            return queryset.select_related('curso', 'docente__usuario')
        return queryset

    def get(self, request, tipo):
        modelo, serializer_class = self.get_catalogo(tipo)
        if modelo is None:
            return Response({'detail': 'Catálogo no válido.'}, status=status.HTTP_404_NOT_FOUND)
        queryset = self.get_queryset(tipo, modelo)
        return Response(serializer_class(queryset, many=True).data)

    def post(self, request, tipo):
        modelo, serializer_class = self.get_catalogo(tipo)
        if modelo is None:
            return Response({'detail': 'Catálogo no válido.'}, status=status.HTTP_404_NOT_FOUND)
        serializer = serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(serializer_class(serializer.save()).data, status=status.HTTP_201_CREATED)


class AdministradorCatalogoDetalleView(APIView):
    permission_classes = [IsAuthenticated, IsAdministrador]
    catalogos = AdministradorCatalogoView.catalogos

    def patch(self, request, tipo, pk):
        catalogo = self.catalogos.get(tipo)
        if not catalogo:
            return Response({'detail': 'Catálogo no válido.'}, status=status.HTTP_404_NOT_FOUND)
        modelo, serializer_class = catalogo
        instancia = get_object_or_404(modelo, pk=pk)
        serializer = serializer_class(instancia, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        return Response(serializer_class(serializer.save()).data)


class AdministradorMatriculaView(APIView):
    permission_classes = [IsAuthenticated, IsAdministrador]

    def post(self, request):
        estudiante_id = request.data.get('estudiante_id')
        curso_id = request.data.get('curso_id')
        if not estudiante_id or not curso_id:
            return Response(
                {'detail': 'estudiante_id y curso_id son obligatorios.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        estudiante = get_object_or_404(Estudiante, pk=estudiante_id)
        curso = get_object_or_404(Curso, pk=curso_id)
        estudiante.curso = curso
        estudiante.save(update_fields=['curso'])
        return Response({
            'estudiante_id': str(estudiante.id),
            'curso_id': str(curso.id),
            'detail': 'Matrícula actualizada.',
        })


def validar_csv_usuarios(contenido):
    errores = []
    entradas = []

    def agregar_error(fila, campo, mensaje):
        errores.append({'fila': fila, 'campo': campo, 'mensaje': mensaje})

    if not isinstance(contenido, str) or not contenido.strip():
        return entradas, [{'fila': 1, 'campo': 'archivo', 'mensaje': 'El CSV está vacío.'}]
    if len(contenido.encode('utf-8')) > 5 * 1024 * 1024:
        return entradas, [{
            'fila': 1, 'campo': 'archivo',
            'mensaje': 'El archivo supera el límite de 5 MB.',
        }]

    contenido = contenido.lstrip('\ufeff')
    try:
        lector = csv.DictReader(io.StringIO(contenido, newline=''))
        encabezados = [str(campo or '').strip().lower() for campo in lector.fieldnames or []]
        requeridos = {'rol', 'username', 'password', 'nombres', 'apellidos'}
        permitidos = requeridos | {
            'email', 'telefono', 'curso_id', 'acudiente_username',
        }
        if not encabezados or len(encabezados) != len(set(encabezados)):
            return entradas, [{
                'fila': 1, 'campo': 'encabezados',
                'mensaje': 'El CSV debe tener encabezados únicos.',
            }]
        faltantes = requeridos - set(encabezados)
        desconocidos = set(encabezados) - permitidos
        if faltantes or desconocidos:
            if faltantes:
                agregar_error(1, 'encabezados', f'Faltan columnas: {", ".join(sorted(faltantes))}.')
            if desconocidos:
                agregar_error(1, 'encabezados', f'Columnas no reconocidas: {", ".join(sorted(desconocidos))}.')
            return entradas, errores
        lector.fieldnames = encabezados
        filas = []
        for registro in lector:
            if len(filas) >= 1000:
                agregar_error(lector.line_num, 'archivo', 'El límite es de 1000 registros por importación.')
                break
            filas.append((lector.line_num, registro))
    except csv.Error:
        return entradas, [{
            'fila': 1, 'campo': 'archivo',
            'mensaje': 'No se pudo interpretar el CSV.',
        }]

    if not filas:
        return entradas, [{'fila': 1, 'campo': 'archivo', 'mensaje': 'El CSV no contiene registros.'}]

    cursos = {str(curso.id): curso for curso in Curso.objects.select_related('grado').all()}
    usernames = {
        (registro.get('username') or '').strip().lower()
        for _, registro in filas
        if (registro.get('username') or '').strip()
    }
    correos = {
        (registro.get('email') or '').strip().lower()
        for _, registro in filas
        if (registro.get('email') or '').strip()
    }
    usernames_existentes = set(
        Usuario.objects.annotate(username_normalizado=Lower('username'))
        .filter(username_normalizado__in=usernames)
        .values_list('username_normalizado', flat=True)
    )
    correos_existentes = set(
        Usuario.objects.annotate(email_normalizado=Lower('email'))
        .filter(email_normalizado__in=correos)
        .values_list('email_normalizado', flat=True)
    )
    nombres_vistos = {}
    correos_vistos = {}
    for fila, bruto in filas:
        if None in bruto:
            agregar_error(fila, 'fila', 'La fila tiene más columnas que los encabezados.')
        valores = {
            campo: (bruto.get(campo) or '').strip()
            for campo in encabezados
            if campo != 'password'
        }
        password = bruto.get('password') or ''
        rol = valores.get('rol', '').lower()
        username = valores.get('username', '')
        email = valores.get('email', '')
        curso_id = valores.get('curso_id', '')
        acudiente_username = valores.get('acudiente_username', '')
        entrada = {
            'fila': fila,
            'rol': rol,
            'username': username,
            'password': password,
            'first_name': valores.get('nombres', ''),
            'last_name': valores.get('apellidos', ''),
            'email': email,
            'telefono': valores.get('telefono', ''),
            'curso_id': curso_id,
            'acudiente_username': acudiente_username,
            'curso': None,
        }
        entradas.append(entrada)

        if rol not in {'docente', 'estudiante', 'acudiente'}:
            agregar_error(fila, 'rol', 'Usa docente, estudiante o acudiente.')
        if not username:
            agregar_error(fila, 'username', 'El usuario es obligatorio.')
        else:
            try:
                Usuario._meta.get_field('username').clean(username, None)
            except DjangoValidationError as exc:
                for mensaje in exc.messages:
                    agregar_error(fila, 'username', mensaje)
            clave_usuario = username.lower()
            if clave_usuario in nombres_vistos:
                agregar_error(fila, 'username', 'El usuario está repetido en el archivo.')
            else:
                nombres_vistos[clave_usuario] = entrada
            if clave_usuario in usernames_existentes:
                agregar_error(fila, 'username', 'El usuario ya existe.')
        if not valores.get('nombres'):
            agregar_error(fila, 'nombres', 'Los nombres son obligatorios.')
        else:
            try:
                Usuario._meta.get_field('first_name').clean(valores['nombres'], None)
            except DjangoValidationError as exc:
                for mensaje in exc.messages:
                    agregar_error(fila, 'nombres', mensaje)
        if not valores.get('apellidos'):
            agregar_error(fila, 'apellidos', 'Los apellidos son obligatorios.')
        else:
            try:
                Usuario._meta.get_field('last_name').clean(valores['apellidos'], None)
            except DjangoValidationError as exc:
                for mensaje in exc.messages:
                    agregar_error(fila, 'apellidos', mensaje)
        if not password:
            agregar_error(fila, 'password', 'La contraseña es obligatoria.')
        else:
            candidato = Usuario(
                username=username,
                first_name=valores.get('nombres', ''),
                last_name=valores.get('apellidos', ''),
            )
            try:
                validate_password(password, user=candidato)
            except DjangoValidationError as exc:
                for mensaje in exc.messages:
                    agregar_error(fila, 'password', mensaje)
        if email:
            try:
                Usuario._meta.get_field('email').clean(email, None)
            except DjangoValidationError as exc:
                for mensaje in exc.messages:
                    agregar_error(fila, 'email', mensaje)
            clave_correo = email.lower()
            if clave_correo in correos_vistos:
                agregar_error(fila, 'email', 'El correo está repetido en el archivo.')
            else:
                correos_vistos[clave_correo] = entrada
            if clave_correo in correos_existentes:
                agregar_error(fila, 'email', 'El correo ya está registrado.')
        if rol == 'acudiente' and not valores.get('telefono'):
            agregar_error(fila, 'telefono', 'El teléfono es obligatorio para acudientes.')
        elif rol == 'acudiente':
            try:
                Acudiente._meta.get_field('telefono').clean(valores['telefono'], None)
            except DjangoValidationError as exc:
                for mensaje in exc.messages:
                    agregar_error(fila, 'telefono', mensaje)
        if rol == 'estudiante':
            if not curso_id:
                agregar_error(fila, 'curso_id', 'El curso es obligatorio para estudiantes.')
            elif curso_id not in cursos:
                agregar_error(fila, 'curso_id', 'El curso indicado no existe.')
            else:
                entrada['curso'] = cursos[curso_id]
        elif curso_id:
            agregar_error(fila, 'curso_id', 'Solo los estudiantes pueden tener curso.')
        if rol != 'estudiante' and acudiente_username:
            agregar_error(fila, 'acudiente_username', 'Solo los estudiantes pueden indicar acudiente.')

    acudientes_solicitados = {
        entrada['acudiente_username'].lower()
        for entrada in entradas
        if entrada['rol'] == 'estudiante'
        and entrada['acudiente_username']
        and entrada['acudiente_username'].lower() not in nombres_vistos
    }
    usuarios_acudientes = Usuario.objects.annotate(
        username_normalizado=Lower('username')
    ).filter(
        username_normalizado__in=acudientes_solicitados,
        rol='acudiente',
    ).select_related('acudiente')
    acudientes_existentes = {
        usuario.username.lower(): usuario
        for usuario in usuarios_acudientes
        if hasattr(usuario, 'acudiente')
    }

    for entrada in entradas:
        cuidador = entrada['acudiente_username']
        if entrada['rol'] != 'estudiante' or not cuidador:
            continue
        fila_guardian = nombres_vistos.get(cuidador.lower())
        if fila_guardian:
            if fila_guardian['rol'] != 'acudiente':
                agregar_error(
                    entrada['fila'], 'acudiente_username',
                    'El usuario indicado no tiene rol de acudiente.',
                )
        else:
            if cuidador.lower() not in acudientes_existentes:
                agregar_error(
                    entrada['fila'], 'acudiente_username',
                    'No existe un acudiente con ese usuario.',
                )

    return entradas, errores


class AdministradorImportacionCSVView(APIView):
    permission_classes = [IsAuthenticated, IsAdministrador]

    def post(self, request):
        contenido = request.data.get('csv')
        confirmar = request.data.get('confirmar') is True
        if not confirmar:
            entradas, errores = validar_csv_usuarios(contenido)
            filas_invalidas = {error['fila'] for error in errores if error['fila'] > 1}
            return Response({
                'total': len(entradas),
                'validos': len(entradas) - len(filas_invalidas),
                'errores': errores,
                'puede_importar': not errores and bool(entradas),
            })

        try:
            with transaction.atomic():
                entradas, errores = validar_csv_usuarios(contenido)
                if errores or not entradas:
                    return Response(
                        {'detail': 'El CSV cambió o ya no es válido. Valídalo de nuevo.'},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                usuarios_creados = {}
                for entrada in entradas:
                    datos_perfil = {}
                    if entrada['rol'] == 'acudiente':
                        datos_perfil['telefono'] = entrada['telefono']
                    elif entrada['rol'] == 'estudiante':
                        datos_perfil['curso'] = entrada['curso']
                    usuario = UsuarioFactory.crear(
                        rol=entrada['rol'],
                        username=entrada['username'],
                        password=entrada['password'],
                        datos_perfil=datos_perfil,
                        first_name=entrada['first_name'],
                        last_name=entrada['last_name'],
                        email=entrada['email'],
                    )
                    usuarios_creados[entrada['username'].lower()] = usuario

                for entrada in entradas:
                    acudiente_username = entrada['acudiente_username']
                    if entrada['rol'] != 'estudiante' or not acudiente_username:
                        continue
                    estudiante = usuarios_creados[entrada['username'].lower()].estudiante
                    usuario_acudiente = usuarios_creados.get(acudiente_username.lower())
                    if usuario_acudiente is None:
                        usuario_acudiente = acudientes_existentes[acudiente_username.lower()]
                    estudiante.acudiente = usuario_acudiente.acudiente
                    estudiante.save(update_fields=['acudiente'])
        except IntegrityError:
            return Response(
                {'detail': 'No se importó ningún registro: hubo un conflicto de datos. Valida el CSV nuevamente.'},
                status=status.HTTP_409_CONFLICT,
            )

        return Response({'creados': len(entradas)}, status=status.HTTP_201_CREATED)


class DashboardCoordinadorView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = DashboardCoordinadorSerializer({})
        return Response(serializer.data)


class CoordinadorEstadoGradosView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = DashboardCoordinadorSerializer({})
        return Response({'cursos_por_grado': serializer.data.get('cursos_por_grado', [])})


# ─── DOCENTE ──────────────────────────────────────────────────────────────────

class DocenteCursosView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, docente_id=None):
        docente = getattr(request.user, 'docente', None)
        if docente_id:
            docente = get_object_or_404(Usuario, pk=docente_id).docente
        if not docente:
            return Response(
                {'detail': 'Docente no encontrado.'},
                status=status.HTTP_404_NOT_FOUND
            )

        # Cursos donde el docente dicta alguna asignatura (no solo titular)
        cursos = Curso.objects.filter(
            asignaturas__docente=docente
        ).distinct().select_related('grado').prefetch_related('estudiantes__usuario')

        resultado = []
        for curso in cursos:
            resultado.append({
                'id': curso.id,
                'nombre': curso.nombre,
                'grado': curso.grado.nombre if curso.grado else None,
                'estudiantes': [
                    {
                        'id': e.id,
                        'nombre': f'{e.usuario.first_name} {e.usuario.last_name}',
                        'condicion': 'repitente' if e.es_repitente else e.descripcion_condicion or None,
                    }
                    for e in curso.estudiantes.all()
                ]
            })
        return Response({'cursos': resultado})


class DocenteDashboardView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, docente_id=None):
        docente = getattr(request.user, 'docente', None)
        if docente_id:
            docente = get_object_or_404(Usuario, pk=docente_id).docente
        if not docente:
            return Response(
                {'detail': 'Docente no encontrado.'},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = DashboardDocenteSerializer(
            instance={},
            context={'docente': docente, 'request': request}
        )
        return Response(serializer.data)


# ─── CURSOS / ESTUDIANTES ──────────────────────────────────────────────────────

class CursoEstudiantesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        curso = get_object_or_404(Curso, pk=pk)
        estudiantes = curso.estudiantes.select_related('usuario').all()
        return Response([
            {
                'id': estudiante.id,
                'nombre': f'{estudiante.usuario.first_name} {estudiante.usuario.last_name}',
                'curso': curso.nombre,
                'grado': curso.grado.nombre if curso.grado else None,
                'condicion': estudiante.descripcion_condicion if estudiante.tiene_condicion_especial else None,
                'riesgo': estudiante.riesgo,
            }
            for estudiante in estudiantes
        ])


class EstudiantesListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = EstudiantesListaSerializer({})
        return Response(serializer.data)


class EstudiantePerfilView(RetrieveAPIView):
    queryset = Estudiante.objects.all()
    serializer_class = EstudiantePerfilSerializer
    permission_classes = [IsAuthenticated]


class EstudianteCondicionView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        estudiante = get_object_or_404(Estudiante, pk=pk)
        return Response(EstudianteCondicionSerializer(estudiante).data)

    def put(self, request, pk):
        estudiante = get_object_or_404(Estudiante, pk=pk)
        serializer = EstudianteCondicionSerializer(estudiante, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class EstudianteCalificacionesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        estudiante = get_object_or_404(Estudiante, pk=pk)
        serializer = EstudiantePerfilSerializer(estudiante)
        return Response(serializer.data.get('calificaciones', []))


# ─── ASISTENCIA ───────────────────────────────────────────────────────────────

class AsistenciaRegistroView(APIView):
    permission_classes = [IsAuthenticated]
    ESTADOS_ASISTENCIA = {
        'p': 'presente',
        'presente': 'presente',
        'a': 'ausente',
        'ausente': 'ausente',
        't': 'tardanza',
        'tardanza': 'tardanza',
        'j': 'justificado',
        'justificado': 'justificado',
    }

    def get(self, request):
        curso_id = request.query_params.get('curso')
        fecha_param = request.query_params.get('fecha')

        if fecha_param == 'hoy' or not fecha_param:
            fecha_obj = date.today()
        else:
            try:
                fecha_obj = date.fromisoformat(fecha_param)
            except ValueError:
                return Response({'detail': 'Fecha inválida.'}, status=status.HTTP_400_BAD_REQUEST)

        cursos = Curso.objects.all().prefetch_related(
            'estudiantes__usuario',
            'registros_asistencia__detalles__estudiante__usuario'
        )
        if curso_id:
            cursos = cursos.filter(pk=curso_id)

        resultado = {}
        for curso in cursos:
            registro = curso.registros_asistencia.filter(fecha=fecha_obj).prefetch_related(
                'detalles__estudiante__usuario'
            ).first()
            estudiantes = []
            for e in curso.estudiantes.all():
                detalle = None
                if registro:
                    detalle = registro.detalles.filter(estudiante=e).first()
                estudiantes.append({
                    'id': e.id,
                    'nombre': f'{e.usuario.first_name} {e.usuario.last_name}',
                    'condicion': 'repitente' if e.es_repitente else e.descripcion_condicion or None,
                    'estado': detalle.estado if detalle else 'presente',
                    'motivo': detalle.motivo_justificacion if detalle else None,
                })
            resultado[curso.nombre] = {
                'abierto': True,
                'registrado': registro is not None,  # ← True solo si ya hay registro en BD
                'estudiantes': estudiantes,
            }
        return Response(resultado)

    def post(self, request):
        curso_id = request.data.get('curso_id')
        detalles = request.data.get('detalles', [])
        fecha_str = request.data.get('fecha')

        if not curso_id or not isinstance(detalles, list):
            return Response(
                {'detail': 'curso_id y detalles son obligatorios.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        curso = get_object_or_404(Curso, pk=curso_id)
        fecha_obj = date.today()
        if fecha_str:
            try:
                fecha_obj = date.fromisoformat(fecha_str)
            except ValueError:
                return Response({'detail': 'Fecha inválida.'}, status=status.HTTP_400_BAD_REQUEST)

        detalles_validados = []
        for item in detalles:
            if not isinstance(item, dict):
                return Response(
                    {'detail': 'Cada detalle debe ser un objeto válido.'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            estudiante_id = item.get('estudiante_id') or item.get('estudianteId')
            estado_raw = item.get('estado')
            if not estudiante_id or not isinstance(estado_raw, str):
                return Response(
                    {'detail': 'Cada detalle requiere estudiante_id y estado.'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            estado = self.ESTADOS_ASISTENCIA.get(estado_raw.strip().lower())
            if estado is None:
                return Response(
                    {'detail': 'Estado inválido. Usa presente, ausente, tardanza o justificado.'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            motivo = item.get('motivo', item.get('motivo_justificacion'))
            if motivo is not None and not isinstance(motivo, str):
                return Response(
                    {'detail': 'El motivo de justificación debe ser texto.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            if estado == 'justificado' and not (motivo or '').strip():
                return Response(
                    {'detail': 'Se requiere un motivo cuando el estado es justificado.'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            estudiante = get_object_or_404(Estudiante, pk=estudiante_id)
            detalles_validados.append({
                'estudiante': estudiante,
                'estado': estado,
                'motivo': motivo,
            })

        registro, created = RegistroAsistencia.objects.get_or_create(curso=curso, fecha=fecha_obj)
        for item in detalles_validados:
            detalle, det_created = DetalleAsistencia.objects.get_or_create(
                registro_asistencia=registro,
                estudiante=item['estudiante'],
                defaults={
                    'estado': item['estado'],
                    'motivo_justificacion': item['motivo'],
                    'modificado_por': request.user,
                }
            )
            if not det_created:
                detalle.estado = item['estado']
                detalle.motivo_justificacion = item['motivo']
                detalle.modificado_por = request.user
                detalle.save()

        return Response({'detail': 'Registro de asistencia guardado.'}, status=status.HTTP_201_CREATED)


class AsistenciaGradosView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        hoy = date.today()
        grados = Curso.objects.select_related('grado').prefetch_related(
            'registros_asistencia__detalles__estudiante__usuario',
            'estudiantes__usuario'
        ).all()

        grados_map = {}
        for curso in grados:
            grado_nombre = curso.grado.nombre if curso.grado else 'Sin grado'
            if grado_nombre not in grados_map:
                grados_map[grado_nombre] = {'grado': grado_nombre, 'cursos': []}

            registro = curso.registros_asistencia.filter(fecha=hoy).first()
            presentes = 0
            ausentes = 0
            total = 0
            estudiantes_list = []
            
            if registro:
                detalles = registro.detalles.all()
                total = detalles.count()
                presentes = detalles.filter(estado__in=['presente', 'justificado']).count()
                ausentes = detalles.filter(estado='ausente').count()
                
                # Construir lista de estudiantes con su estado
                for detalle in detalles:
                    est = detalle.estudiante
                    estudiantes_list.append({
                        'id': est.id,
                        'nombre': f'{est.usuario.first_name} {est.usuario.last_name}' if est.usuario else 'Sin nombre',
                        'estado': 'P' if detalle.estado in ['presente', 'justificado'] else 'A'
                    })
            else:
                # Si no hay registro hoy, listar todos los estudiantes del curso como ausentes
                for est in curso.estudiantes.all():
                    total += 1
                    estudiantes_list.append({
                        'id': est.id,
                        'nombre': f'{est.usuario.first_name} {est.usuario.last_name}' if est.usuario else 'Sin nombre',
                        'estado': 'A'
                    })

            grados_map[grado_nombre]['cursos'].append({
                'id': curso.id,
                'curso': curso.nombre,
                'presentes': presentes,
                'ausentes': ausentes,
                'total': total,
                'porcentaje_asistencia': round((presentes / total) * 100, 1) if total > 0 else 0,
                'estudiantes': estudiantes_list,
            })

        return Response(list(grados_map.values()))


class AsistenciaHistorialView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        curso_id = request.query_params.get('curso')
        registros = RegistroAsistencia.objects.all().select_related('curso').order_by('-fecha')
        if curso_id:
            registros = registros.filter(curso__id=curso_id)

        resultado = [
            {
                'id': r.id,
                'fecha': r.fecha.isoformat(),
                'curso': r.curso.nombre,
                'presentes': r.detalles.filter(estado='presente').count(),
                'ausentes': r.detalles.filter(estado='ausente').count(),
            }
            for r in registros
        ]
        return Response(resultado)


class AsistenciaDetalleUpdateView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        detalle = get_object_or_404(DetalleAsistencia, pk=pk)
        serializer = DetalleAsistenciaEditarSerializer(detalle, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save(modificado_por=request.user)
        return Response(serializer.data)


# ─── CALIFICACIONES ───────────────────────────────────────────────────────────

class CalificacionesCursosView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            docente = getattr(request.user, 'docente', None)
            coordinador = getattr(request.user, 'coordinador', None)
            
            if not docente and not coordinador:
                return Response({'detail': 'Usuario no es docente ni coordinador.'}, status=status.HTTP_403_FORBIDDEN)

            # Si es docente, filtrar solo sus cursos; si es coordinador, traer todos
            if docente:
                cursos = Curso.objects.filter(docente_titular=docente).prefetch_related('estudiantes__usuario', 'asignaturas__actividades__calificaciones__estudiante')
            else:
                cursos = Curso.objects.all().prefetch_related('estudiantes__usuario', 'asignaturas__actividades__calificaciones__estudiante')
            
            resultado = []
            for curso in cursos:
                estudiantes = list(curso.estudiantes.all())
                notas = {str(est.id): {} for est in estudiantes}
                actividades = []
                for asignatura in curso.asignaturas.all():
                    for actividad in asignatura.actividades.all():
                        actividades.append({
                            'id': str(actividad.id),
                            'nombre': actividad.nombre,
                            'peso': float(actividad.porcentaje),
                            'publicada': actividad.estado == 'publicada',
                            'asignatura_id': str(actividad.asignatura_id),
                            'periodo_id': str(actividad.periodo_academico_id),
                        })
                        for estudiante in estudiantes:
                            calificacion = actividad.calificaciones.filter(estudiante=estudiante).first()
                            valor = '' if not calificacion or calificacion.valor is None else str(calificacion.valor)
                            notas[str(estudiante.id)][str(actividad.id)] = valor

                docente_nombre = 'Sin docente'
                if curso.docente_titular and hasattr(curso.docente_titular, 'usuario'):
                    docente_nombre = f'{curso.docente_titular.usuario.first_name} {curso.docente_titular.usuario.last_name}'

                resultado.append({
                    'curso_id': str(curso.id),
                    'curso': curso.nombre,
                    'docente': docente_nombre,
                    'materia': 'Todas',
                    'actividades': actividades,
                    'estudiantes': [
                        {'id': str(e.id), 'nombre': f'{e.usuario.first_name} {e.usuario.last_name}', 'condicion': e.descripcion_condicion if e.tiene_condicion_especial else None}
                        for e in estudiantes
                    ],
                    'notas': notas,
                })
            return Response({'cursos': resultado})
        except Exception as e:
            import traceback
            print(f"Error en CalificacionesCursosView: {str(e)}")
            traceback.print_exc()
            return Response({'detail': f'Error cargando calificaciones: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class GuardarNotaView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        estudiante_id = request.data.get('estudianteId') or request.data.get('estudiante_id')
        actividad_id = request.data.get('actividadId') or request.data.get('actividad_id')
        valor_raw = request.data.get('valor')

        if not estudiante_id or not actividad_id:
            return Response(
                {'detail': 'estudiante_id y actividad_id son obligatorios.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        estudiante = get_object_or_404(Estudiante, pk=estudiante_id)
        actividad = get_object_or_404(ActividadEvaluativa, pk=actividad_id)

        total_ponderacion = ActividadEvaluativa.objects.filter(
            asignatura=actividad.asignatura,
            periodo_academico=actividad.periodo_academico,
        ).aggregate(total=Sum('porcentaje'))['total'] or Decimal('0')
        if total_ponderacion != Decimal('100'):
            return Response(
                {
                    'detail': (
                        'No se pueden registrar calificaciones: las ponderaciones '
                        f'de {actividad.asignatura.nombre} para '
                        f'{actividad.periodo_academico.nombre} suman '
                        f'{total_ponderacion:.2f}%; deben sumar 100%.'
                    )
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        # ✅ Valor vacío o None se guarda como null, no como error
        if valor_raw is None or str(valor_raw).strip() == "":
            valor = None
        else:
            try:
                valor = Decimal(str(valor_raw).replace(',', '.'))
                if not (0 <= valor <= 5):
                    return Response(
                        {'detail': 'El valor debe estar entre 0.0 y 5.0.'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
            except (InvalidOperation, TypeError):
                return Response(
                    {'detail': 'Valor de nota inválido.'},
                    status=status.HTTP_400_BAD_REQUEST
                )

        calificacion, created = Calificacion.objects.get_or_create(
            actividad_evaluativa=actividad,
            estudiante=estudiante,
            defaults={'valor': valor}
        )
        if not created and calificacion.valor != valor:
            calificacion.valor = valor
            calificacion.save()

        return Response({
            'detail': 'Nota guardada.',
            'valor': str(calificacion.valor) if calificacion.valor is not None else None
        })


class CrearActividadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        curso_id = request.data.get('cursoId') or request.data.get('curso_id')
        nombre = request.data.get('nombre')
        peso = request.data.get('peso')
        if not curso_id or not nombre or peso is None:
            return Response({'detail': 'curso_id, nombre y peso son obligatorios.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            curso = Curso.objects.get(pk=curso_id)
        except Curso.DoesNotExist:
            return Response({'detail': f'Curso con ID {curso_id} no encontrado.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'detail': f'Error buscando curso: {str(e)}'}, status=status.HTTP_400_BAD_REQUEST)

        asignatura = curso.asignaturas.first()
        if not asignatura:
            asignatura = Asignatura.objects.create(curso=curso, docente=curso.docente_titular, nombre=f'Asignatura {curso.nombre}')

        periodo_activo = PeriodoAcademico.objects.filter(activo=True).first()
        if not periodo_activo:
            periodo_activo = PeriodoAcademico.objects.create(nombre='Periodo activo', fecha_inicio=date.today(), fecha_fin=date.today(), activo=True)

        actividad = ActividadEvaluativa.objects.create(
            asignatura=asignatura,
            periodo_academico=periodo_activo,
            nombre=nombre,
            porcentaje=Decimal(str(peso)),
            estado='borrador',
            publicado_por=request.user,
        )
        return Response({
            'id': str(actividad.id),
            'nombre': actividad.nombre,
            'peso': float(actividad.porcentaje),
            'estado': actividad.estado,
            'asignatura_id': str(actividad.asignatura_id),
            'periodo_id': str(actividad.periodo_academico_id),
        })


class PublicarActividadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        actividad = get_object_or_404(
            ActividadEvaluativa.objects.select_related(
                'asignatura__curso'
            ).prefetch_related(
                'asignatura__curso__estudiantes__acudiente__usuario'
            ),
            pk=pk
        )
        actividad.estado = 'publicada'
        actividad.fecha_publicacion = timezone.now()
        actividad.publicado_por = request.user
        actividad.save()

        # Notificar a los acudientes de los estudiantes del curso
        curso = actividad.asignatura.curso
        mensajes_creados = []
        for estudiante in curso.estudiantes.all():
            acudiente = estudiante.acudiente
            if not acudiente:
                continue
            mensaje = Mensaje.objects.create(
                remitente=request.user,
                asunto=f"Notas publicadas: {actividad.nombre} - {curso.nombre}",
                contenido=(
                    f"Se han publicado las calificaciones de la actividad "
                    f'"{actividad.nombre}" para el curso {curso.nombre}. '
                    f"Ya puede revisar las notas de su acudido en la plataforma."
                ),
            )
            DestinatarioMensaje.objects.create(
                mensaje=mensaje,
                destinatario=acudiente.usuario,
            )
            mensajes_creados.append(acudiente.usuario.id)

        return Response({
            'detail': 'Actividad publicada.',
            'notificados': len(mensajes_creados),
        })


class DespublicarActividadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        actividad = get_object_or_404(ActividadEvaluativa, pk=pk)
        actividad.estado = 'borrador'
        actividad.save()
        return Response({'detail': 'Actividad despublicada.'})


class CalificacionesCoordinadorView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = CalificacionesCoordinadorSerializer({}, context={'request': request})
        return Response(serializer.data)


# ─── OBSERVACIONES ────────────────────────────────────────────────────────────

class ObservacionesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        estudiante_id = request.query_params.get('estudiante')
        curso_id = request.query_params.get('curso')
        observaciones = Observacion.objects.select_related('estudiante__usuario', 'autor').order_by('-fecha_registro')
        if estudiante_id:
            observaciones = observaciones.filter(estudiante__id=estudiante_id)
        if curso_id:
            observaciones = observaciones.filter(curso__id=curso_id)

        return Response([
            {
                'id': o.id,
                'estudiante_id': str(o.estudiante.id), 
                'estudiante': f'{o.estudiante.usuario.first_name} {o.estudiante.usuario.last_name}',
                'tipo': o.get_tipo_display(),
                'descripcion': o.descripcion,
                'es_positiva': o.es_positiva,
                'fecha': o.fecha_registro.isoformat(),
                'autor': f'{o.autor.first_name} {o.autor.last_name}' if o.autor else None,
            }
            for o in observaciones
        ])

    def post(self, request):
        serializer = ObservacionCrearSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        observacion = serializer.save()
        return Response({'id': observacion.id, 'detail': 'Observación creada.'}, status=status.HTTP_201_CREATED)


class ObservacionesRecientesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        resultados = Observacion.objects.select_related('estudiante__usuario', 'autor').order_by('-fecha_registro')[:30]
        return Response([
            {
                'id': o.id,
                'nombre': f'{o.estudiante.usuario.first_name} {o.estudiante.usuario.last_name}',
                'grado': o.estudiante.curso.grado.nombre if o.estudiante.curso and o.estudiante.curso.grado else None,
                'tipo': o.get_tipo_display(),
                'descripcion': o.descripcion,
                'es_positiva': o.es_positiva,
                'fecha': o.fecha_registro.isoformat(),
                'autor': f'{o.autor.first_name} {o.autor.last_name}' if o.autor else None,
            }
            for o in resultados
        ])


# ─── MENSAJES ─────────────────────────────────────────────────────────────────

class MensajesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        para = request.query_params.get('para')
        queryset = Mensaje.objects.select_related('remitente').prefetch_related('destinatarios__destinatario').order_by('-enviado_en')
        
        # Filtrar solo mensajes del usuario actual como destinatario
        queryset = queryset.filter(destinatarios__destinatario=request.user)
        
        # Opcionalmente filtrar por rol del usuario
        if para:
            queryset = queryset.filter(destinatarios__destinatario__rol=para)

        mensajes = []
        # Usar set para evitar duplicados
        mensaje_ids = set()
        
        for mensaje in queryset.distinct():
            if mensaje.id in mensaje_ids:
                continue  # Skip duplicates
            mensaje_ids.add(mensaje.id)
            
            destinatario_rel = mensaje.destinatarios.filter(destinatario=request.user).first()
            # Detectar tipo de mensaje basado en el asunto
            msg_type = 'mensaje'
            if 'Alerta' in mensaje.asunto or '⚠' in mensaje.asunto:
                msg_type = 'alerta'
            elif 'Noticia' in mensaje.asunto or 'notificación' in mensaje.asunto.lower():
                msg_type = 'notificacion'
            
            mensajes.append({
                'id': mensaje.id,
                'asunto': mensaje.asunto,
                'contenido': mensaje.contenido,
                'de': f'{mensaje.remitente.first_name} {mensaje.remitente.last_name}',
                'rolDe': mensaje.remitente.rol or 'usuario',
                'para': 'todos',  # Placeholder - ideally should be determined from destinatarios
                'fecha': mensaje.enviado_en.isoformat(),
                'leido': destinatario_rel.leido if destinatario_rel else False,
                'tipo': msg_type,
            })
        return Response(mensajes)

    def post(self, request):
        serializer = MensajeCrearSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        mensaje = serializer.save()
        return Response({'id': mensaje.id, 'detail': 'Mensaje enviado.'}, status=status.HTTP_201_CREATED)


class MensajeLeidoView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        destinatario = get_object_or_404(DestinatarioMensaje, mensaje__pk=pk, destinatario=request.user)
        destinatario.leido = True
        destinatario.leido_en = timezone.now()
        destinatario.save()
        return Response({'detail': 'Mensaje marcado como leído.'})


class MensajesNoLeidosView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        rol = request.query_params.get('rol')
        if not rol:
            return Response({'total': 0})
        total = DestinatarioMensaje.objects.filter(destinatario=request.user, leido=False).count()
        return Response({'total': total})


# ─── ALERTAS ──────────────────────────────────────────────────────────────────

class AlertasView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        estado = request.query_params.get('estado')
        alertas = AlertaAcademica.objects.select_related('estudiante__usuario', 'generada_por').order_by('-generada_en')
        if estado == 'activa':
            alertas = alertas.filter(activa=True)
        return Response([
            {
                'id': alerta.id,
                'titulo': alerta.titulo,
                'contenido': alerta.contenido,
                'estudiante': f'{alerta.estudiante.usuario.first_name} {alerta.estudiante.usuario.last_name}',
                'activo': alerta.activa,
                'fecha': alerta.generada_en.isoformat(),
            }
            for alerta in alertas
        ])

    def post(self, request):
        estudiante_id = request.data.get('estudianteId') or request.data.get('estudiante_id')
        titulo = request.data.get('titulo')
        contenido = request.data.get('contenido')
        if not estudiante_id or not titulo or not contenido:
            return Response({'detail': 'estudiante_id, titulo y contenido son obligatorios.'}, status=status.HTTP_400_BAD_REQUEST)

        estudiante = get_object_or_404(Estudiante, pk=estudiante_id)
        alerta = AlertaAcademica.objects.create(
            estudiante=estudiante,
            generada_por=request.user,
            titulo=titulo,
            contenido=contenido,
            activa=True,
        )
        return Response({'id': alerta.id, 'detail': 'Alerta creada.'}, status=status.HTTP_201_CREATED)


class AlertasResolverView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        alerta = get_object_or_404(AlertaAcademica, pk=pk)
        alerta.activa = False
        alerta.save()
        return Response({'detail': 'Alerta resuelta.'})


# ─── ESTUDIANTES ──────────────────────────────────────────────────────────────

class EstudiantesParaAlertasView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        estudiantes = Estudiante.objects.select_related('usuario', 'curso__grado').all()
        return Response([
            {
                'id': e.id,
                'nombre': f'{e.usuario.first_name} {e.usuario.last_name}',
                'curso': e.curso.nombre if e.curso else None,
                'grado': e.curso.grado.nombre if e.curso and e.curso.grado else None,
            }
            for e in estudiantes
        ])


class EstudiantesCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        nombre = request.data.get('nombre')
        curso_id = request.data.get('curso_id') or request.data.get('grado')
        condicion = request.data.get('condicion')
        if not nombre or not curso_id:
            return Response({'detail': 'nombre y grado son obligatorios.'}, status=status.HTTP_400_BAD_REQUEST)

        curso = get_object_or_404(Curso, pk=curso_id)
        nombres = nombre.split(' ', 1)
        first_name = nombres[0]
        last_name = nombres[1] if len(nombres) > 1 else ''
        es_repitente = condicion == 'repitente'
        tiene_condicion_especial = condicion in ('repitente', 'inclusion')
        usuario = UsuarioFactory.crear(
            rol='estudiante',
            username=nombre.replace(' ', '.').lower(),
            first_name=first_name,
            last_name=last_name,
            datos_perfil={
                'curso': curso,
                'riesgo': 'bajo',
                'es_repitente': es_repitente,
                'tiene_condicion_especial': tiene_condicion_especial,
                'descripcion_condicion': condicion,
            },
        )
        estudiante = usuario.estudiante
        return Response({'id': estudiante.id, 'detail': 'Estudiante creado.'}, status=status.HTTP_201_CREATED)


class AcudienteEstudiantesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        acudiente = get_object_or_404(Acudiente, pk=pk)
        return Response([
            {
                'id': e.id,
                'nombre': f'{e.usuario.first_name} {e.usuario.last_name}',
                'curso': e.curso.nombre if e.curso else None,
                'grado': e.curso.grado.nombre if e.curso and e.curso.grado else None,
            }
            for e in acudiente.estudiantes.select_related('usuario', 'curso__grado').all()
        ])


class EstudianteDatosAcudienteView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        estudiante = get_object_or_404(Estudiante, pk=pk)
        acudiente = estudiante.acudiente
        return Response({
            'estudiante': f'{estudiante.usuario.first_name} {estudiante.usuario.last_name}',
            'acudiente': f'{acudiente.usuario.first_name} {acudiente.usuario.last_name}' if acudiente else None,
            'telefono': acudiente.telefono if acudiente else None,
        })


class EstudianteAsistenciaView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        estudiante = get_object_or_404(Estudiante, pk=pk)
        return Response([
            {
                'id': d.id,
                'fecha': d.registro_asistencia.fecha.isoformat(),
                'estado': d.estado,
                'motivo': d.motivo_justificacion,
            }
            for d in DetalleAsistencia.objects.filter(estudiante=estudiante).select_related('registro_asistencia').order_by('-registro_asistencia__fecha')
        ])


# ─── MENSAJES EXTRAS ──────────────────────────────────────────────────────────

class MensajeResponderView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = MensajeResponderSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        mensaje = serializer.save()
        return Response({'id': mensaje.id, 'detail': 'Respuesta enviada.'}, status=status.HTTP_201_CREATED)


class BandejaView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = BandejaSerializer({}, context={'request': request})
        return Response(serializer.data)


class ObservadorCoordinadorView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = ObservadorCoordinadorSerializer({}, context={'request': request})
        return Response(serializer.data)


class UsuariosView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        rol = request.query_params.get('rol')
        if not rol:
            return Response({'detail': 'Parámetro rol requerido.'}, status=status.HTTP_400_BAD_REQUEST)
        
        usuarios = Usuario.objects.filter(rol=rol).values('id', 'first_name', 'last_name')
        return Response([
            {
                'id': str(u['id']),
                'nombre': f'{u["first_name"]} {u["last_name"]}'
            }
            for u in usuarios
        ])


def index(request):
    return JsonResponse({'detail': "API raíz del módulo polls."})
