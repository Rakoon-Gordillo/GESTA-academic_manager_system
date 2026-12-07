from django.contrib.auth import get_user_model
from django.db import transaction

from .models import Acudiente, Coordinador, Docente, Estudiante


class UsuarioFactory:
    _modelos_perfil = {
        'acudiente': Acudiente,
        'docente': Docente,
        'coordinador': Coordinador,
        'estudiante': Estudiante,
    }

    @classmethod
    @transaction.atomic
    def crear(cls, *, rol, username, password=None, datos_perfil=None, **datos_usuario):
        if rol not in cls._modelos_perfil:
            raise ValueError(f'Rol de usuario no válido: {rol}')

        datos_perfil = datos_perfil or {}
        if rol == 'acudiente' and not datos_perfil.get('telefono'):
            raise ValueError('El perfil de acudiente requiere un teléfono.')

        modelo_usuario = get_user_model()
        usuario = modelo_usuario.objects.create_user(
            username=username,
            password=password,
            rol=rol,
            **datos_usuario,
        )

        modelo_perfil = cls._modelos_perfil[rol]
        perfil = modelo_perfil(usuario=usuario, **datos_perfil)
        perfil.save()
        return usuario
