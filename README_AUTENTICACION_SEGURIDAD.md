# Autenticación y seguridad en Gesta

## ¿Cómo sabe el sistema qué usuario inició sesión?

Gesta no identifica a una persona por el nombre que aparece en pantalla ni por
el rol que el navegador envía. Verifica las credenciales de una cuenta y, si
son válidas, emite tokens firmados que permiten reconocer esa cuenta en las
siguientes peticiones.

El flujo es:

1. El usuario escribe su nombre de usuario y contraseña en el frontend.
2. El frontend envía esas credenciales por `POST /api/auth/token/`.
3. Django REST Framework Simple JWT autentica la cuenta contra la base de
   datos. Django compara la contraseña con el hash guardado; la contraseña en
   texto claro no se guarda en la base.
4. Si la autenticación tiene éxito, la API devuelve un token de acceso, un
   token de renovación y los datos públicos del usuario. El token incluye el
   rol de Gesta como una afirmación firmada.
5. El frontend envía el token de acceso en las peticiones protegidas:
   `Authorization: Bearer <token>`.
6. Django verifica la firma y vigencia del token, recupera la cuenta asociada
   y establece `request.user`. Los endpoints protegidos usan esa identidad,
   no un nombre de usuario enviado dentro de cada petición.
7. El frontend puede consultar `GET /api/auth/me/` para recuperar el usuario
   autenticado. Si el token de acceso vence, intenta renovarlo mediante
   `POST /api/auth/token/refresh/` y reintenta la petición una vez.

## Autenticación no es lo mismo que autorización

- **Autenticación:** confirma que la petición presenta un token emitido para
  una cuenta válida.
- **Autorización:** decide qué puede hacer esa cuenta. Las vistas protegidas
  requieren autenticación; las operaciones administrativas comprueban además
  que `request.user.rol` sea `administrador`.
- La pantalla de inicio compara el rol seleccionado con el rol devuelto por la
  API, pero esa comprobación del frontend no es la barrera de seguridad. Las
  reglas importantes deben aplicarse en el backend.
- CORS controla desde qué sitios un navegador puede hacer ciertas peticiones;
  no demuestra la identidad del usuario ni reemplaza los permisos.

El token es una credencial de tipo *bearer*: quien consiga obtenerlo puede
usarlo mientras siga vigente. No demuestra la identidad civil de una persona;
demuestra que la petición posee credenciales emitidas para una cuenta.

## Vigencia y almacenamiento actuales

- El token de acceso vence después de **8 horas**.
- El token de renovación vence después de **7 días**.
- El frontend guarda ambos en `localStorage` del navegador. Al cerrar sesión,
  elimina esos valores localmente; actualmente el backend no revoca ni pone en
  lista negra el token de renovación.
- El token firmado no está cifrado: su contenido puede leerse, aunque no debe
  poder modificarse sin invalidar la firma.

Como los tokens están en `localStorage`, una vulnerabilidad XSS podría permitir
que código malicioso los lea. En producción, sirve Gesta exclusivamente por
HTTPS, protege el secreto de firma y considera mover los tokens a cookies
`HttpOnly`, `Secure` y `SameSite` o a una arquitectura de backend-for-frontend.
También conviene implementar revocación/rotación de refresh tokens y revisar
que cada endpoint aplique permisos adecuados al rol y al recurso solicitado.

## Configuración y datos de prueba

El secreto de firma se configura con `DJANGO_SECRET_KEY`. La configuración
Compose y `.env.example` están pensadas para desarrollo: antes de publicar el
sistema, usa un secreto aleatorio y privado, configura `DJANGO_DEBUG=false`,
revisa `DJANGO_ALLOWED_HOSTS` y restringe los orígenes permitidos. No guardes
secretos reales en Git.

Las cuentas de demostración usan una contraseña compartida y conocida. Sirven
para pruebas locales, no para producción; cámbiala o elimina esas cuentas antes
de desplegar datos reales.

## Código relacionado

- [Emisión del JWT y permisos](./GESTA/polls/views.py)
- [Rutas de autenticación](./GESTA/polls/urls.py)
- [Vigencia y configuración de Django](./GESTA/GESTA/settings.py)
- [Almacenamiento, cabeceras y renovación en el frontend](./frontend/src/services/api.ts)
- [Estado de sesión del frontend](./frontend/src/context/AuthContext.tsx)
