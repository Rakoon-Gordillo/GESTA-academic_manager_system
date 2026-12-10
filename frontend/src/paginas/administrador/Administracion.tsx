import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import { useAuth } from "../../context/AuthContext";
import {
  administradorAPI,
  type AdministradorUsuario,
  type AdministradorVinculacion,
} from "../../services/api";
import ConfiguracionAcademica from "./ConfiguracionAcademica";
import ImportacionCSV from "./ImportacionCSV";

const ROLES = [
  { value: "administrador", label: "Administrador" },
  { value: "coordinador", label: "Coordinador" },
  { value: "docente", label: "Docente" },
  { value: "estudiante", label: "Estudiante" },
  { value: "acudiente", label: "Acudiente" },
];

type UsuarioForm = {
  id: string | null;
  username: string;
  first_name: string;
  last_name: string;
  email: string;
  rol: string;
  password: string;
  telefono: string;
  is_active: boolean;
};

const FORM_VACIO: UsuarioForm = {
  id: null,
  username: "",
  first_name: "",
  last_name: "",
  email: "",
  rol: "estudiante",
  password: "",
  telefono: "",
  is_active: true,
};

const inputStyle = {
  width: "100%",
  boxSizing: "border-box" as const,
  border: "1px solid #D1D5DB",
  borderRadius: 8,
  padding: "9px 11px",
  fontSize: 14,
  background: "white",
};

const buttonStyle = {
  border: 0,
  borderRadius: 8,
  padding: "9px 14px",
  background: "#2563EB",
  color: "white",
  fontWeight: 600,
  cursor: "pointer",
};

function nombreCompleto(usuario: AdministradorUsuario) {
  return `${usuario.first_name} ${usuario.last_name}`.trim() || usuario.username;
}

export default function Administracion() {
  const { user, logout } = useAuth();
  const [usuarios, setUsuarios] = useState<AdministradorUsuario[]>([]);
  const [vinculaciones, setVinculaciones] = useState<AdministradorVinculacion[]>([]);
  const [form, setForm] = useState<UsuarioForm>(FORM_VACIO);
  const [estudianteId, setEstudianteId] = useState("");
  const [acudienteId, setAcudienteId] = useState("");
  const [busqueda, setBusqueda] = useState("");
  const [cargando, setCargando] = useState(true);
  const [guardando, setGuardando] = useState(false);
  const [error, setError] = useState("");
  const [confirmacion, setConfirmacion] = useState("");

  const cargarDatos = useCallback(async () => {
    setCargando(true);
    setError("");
    try {
      const [usuariosData, vinculacionesData] = await Promise.all([
        administradorAPI.getUsuarios(),
        administradorAPI.getVinculaciones(),
      ]);
      setUsuarios(usuariosData);
      setVinculaciones(vinculacionesData);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo cargar la administración.");
    } finally {
      setCargando(false);
    }
  }, []);

  useEffect(() => {
    void cargarDatos();
  }, [cargarDatos]);

  const estudiantes = useMemo(
    () => usuarios.filter(usuario => usuario.rol === "estudiante" && usuario.is_active && usuario.perfil_id),
    [usuarios]
  );
  const acudientes = useMemo(
    () => usuarios.filter(usuario => usuario.rol === "acudiente" && usuario.is_active && usuario.perfil_id),
    [usuarios]
  );
  const usuariosFiltrados = useMemo(() => {
    const termino = busqueda.trim().toLocaleLowerCase();
    if (!termino) return usuarios;
    return usuarios.filter(usuario =>
      `${nombreCompleto(usuario)} ${usuario.username} ${usuario.email} ${usuario.rol}`
        .toLocaleLowerCase()
        .includes(termino)
    );
  }, [busqueda, usuarios]);

  function editar(usuario: AdministradorUsuario) {
    setForm({
      id: usuario.id,
      username: usuario.username,
      first_name: usuario.first_name,
      last_name: usuario.last_name,
      email: usuario.email,
      rol: usuario.rol,
      password: "",
      telefono: usuario.telefono ?? "",
      is_active: usuario.is_active,
    });
    setError("");
    setConfirmacion("");
  }

  async function guardarUsuario(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setGuardando(true);
    setError("");
    setConfirmacion("");
    try {
      const payload = {
        username: form.username.trim(),
        first_name: form.first_name.trim(),
        last_name: form.last_name.trim(),
        email: form.email.trim(),
        rol: form.rol,
        ...(form.password ? { password: form.password } : {}),
        ...(form.rol === "acudiente" ? { telefono: form.telefono.trim() } : {}),
        ...(form.id ? { is_active: form.is_active } : {}),
      };
      if (form.id) {
        await administradorAPI.actualizarUsuario(form.id, payload);
        setConfirmacion("Usuario actualizado.");
      } else {
        await administradorAPI.crearUsuario({
          ...payload,
          password: form.password,
        });
        setConfirmacion("Usuario creado.");
      }
      setForm(FORM_VACIO);
      await cargarDatos();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo guardar el usuario.");
    } finally {
      setGuardando(false);
    }
  }

  async function guardarVinculacion(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setGuardando(true);
    setError("");
    setConfirmacion("");
    try {
      await administradorAPI.vincular(estudianteId, acudienteId);
      setConfirmacion("Acudiente vinculado al estudiante.");
      await cargarDatos();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo guardar la vinculación.");
    } finally {
      setGuardando(false);
    }
  }

  async function quitarVinculacion(id: string) {
    if (!window.confirm("¿Desvincular al acudiente de este estudiante?")) return;
    setError("");
    setConfirmacion("");
    try {
      await administradorAPI.desvincular(id);
      setConfirmacion("Vinculación eliminada.");
      await cargarDatos();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo eliminar la vinculación.");
    }
  }

  return (
    <main style={{ minHeight: "100vh", background: "#F4F6FA", color: "#111827", fontFamily: "Inter, Segoe UI, sans-serif" }}>
      <header style={{ background: "white", borderBottom: "1px solid #E5E7EB", padding: "16px clamp(16px, 4vw, 48px)", display: "flex", justifyContent: "space-between", alignItems: "center", gap: 16 }}>
        <div>
          <div style={{ color: "#1D4ED8", fontSize: 12, fontWeight: 700, letterSpacing: 1 }}>GESTA</div>
          <h1 style={{ margin: "3px 0 0", fontSize: 22 }}>Administración</h1>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <span style={{ fontSize: 13, color: "#4B5563" }}>{user?.first_name} {user?.last_name}</span>
          <button type="button" onClick={logout} style={{ ...buttonStyle, background: "white", border: "1px solid #D1D5DB", color: "#374151" }}>Cerrar sesión</button>
        </div>
      </header>

      <div style={{ maxWidth: 1180, margin: "0 auto", padding: "24px clamp(16px, 4vw, 40px) 48px", display: "grid", gap: 20 }}>
        {error && <div role="alert" style={{ whiteSpace: "pre-line", padding: 12, borderRadius: 8, color: "#991B1B", background: "#FEE2E2" }}>{error}</div>}
        {confirmacion && <div role="status" style={{ padding: 12, borderRadius: 8, color: "#166534", background: "#DCFCE7" }}>{confirmacion}</div>}

        <section style={{ background: "white", border: "1px solid #E5E7EB", borderRadius: 12, padding: 20 }}>
          <h2 style={{ margin: "0 0 16px", fontSize: 18 }}>{form.id ? "Editar usuario" : "Crear usuario"}</h2>
          <form onSubmit={guardarUsuario} style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))", gap: 12 }}>
            <label style={{ fontSize: 13, fontWeight: 600 }}>Usuario
              <input required autoComplete="username" value={form.username} onChange={event => setForm({ ...form, username: event.target.value })} style={inputStyle} />
            </label>
            <label style={{ fontSize: 13, fontWeight: 600 }}>Nombres
              <input value={form.first_name} onChange={event => setForm({ ...form, first_name: event.target.value })} style={inputStyle} />
            </label>
            <label style={{ fontSize: 13, fontWeight: 600 }}>Apellidos
              <input value={form.last_name} onChange={event => setForm({ ...form, last_name: event.target.value })} style={inputStyle} />
            </label>
            <label style={{ fontSize: 13, fontWeight: 600 }}>Correo
              <input type="email" value={form.email} onChange={event => setForm({ ...form, email: event.target.value })} style={inputStyle} />
            </label>
            <label style={{ fontSize: 13, fontWeight: 600 }}>Rol
              <select value={form.rol} onChange={event => setForm({ ...form, rol: event.target.value })} style={inputStyle}>
                {ROLES.map(rol => <option key={rol.value} value={rol.value}>{rol.label}</option>)}
              </select>
            </label>
            {form.rol === "acudiente" && (
              <label style={{ fontSize: 13, fontWeight: 600 }}>Teléfono del acudiente
                <input required value={form.telefono} onChange={event => setForm({ ...form, telefono: event.target.value })} style={inputStyle} />
              </label>
            )}
            <label style={{ fontSize: 13, fontWeight: 600 }}>Contraseña {form.id ? "(dejar vacía para no cambiarla)" : ""}
              <input type="password" autoComplete={form.id ? "new-password" : "new-password"} required={!form.id} value={form.password} onChange={event => setForm({ ...form, password: event.target.value })} style={inputStyle} />
            </label>
            {form.id && (
              <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13, fontWeight: 600 }}>
                <input type="checkbox" checked={form.is_active} onChange={event => setForm({ ...form, is_active: event.target.checked })} />
                Cuenta activa
              </label>
            )}
            <div style={{ gridColumn: "1 / -1", display: "flex", gap: 8 }}>
              <button type="submit" disabled={guardando} style={{ ...buttonStyle, opacity: guardando ? 0.6 : 1 }}>
                {guardando ? "Guardando..." : form.id ? "Guardar cambios" : "Crear cuenta"}
              </button>
              {form.id && <button type="button" onClick={() => setForm(FORM_VACIO)} style={{ ...buttonStyle, background: "white", border: "1px solid #D1D5DB", color: "#374151" }}>Cancelar edición</button>}
            </div>
          </form>
        </section>

        <section style={{ background: "white", border: "1px solid #E5E7EB", borderRadius: 12, padding: 20 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 12, marginBottom: 14 }}>
            <h2 style={{ margin: 0, fontSize: 18 }}>Usuarios ({usuarios.length})</h2>
            <input aria-label="Buscar usuario" placeholder="Buscar por nombre, usuario o correo" value={busqueda} onChange={event => setBusqueda(event.target.value)} style={{ ...inputStyle, maxWidth: 340 }} />
          </div>
          {cargando ? <p>Cargando usuarios...</p> : (
            <div style={{ overflowX: "auto" }}>
              <table style={{ width: "100%", borderCollapse: "collapse", minWidth: 720 }}>
                <thead><tr>{["Nombre", "Usuario", "Rol", "Estado", "Acciones"].map(titulo => <th key={titulo} style={{ textAlign: "left", padding: 10, borderBottom: "1px solid #E5E7EB", color: "#6B7280", fontSize: 12 }}>{titulo}</th>)}</tr></thead>
                <tbody>
                  {usuariosFiltrados.map(usuario => (
                    <tr key={usuario.id}>
                      <td style={{ padding: 10, borderBottom: "1px solid #F3F4F6" }}>{nombreCompleto(usuario)}<div style={{ color: "#6B7280", fontSize: 12 }}>{usuario.email}</div></td>
                      <td style={{ padding: 10, borderBottom: "1px solid #F3F4F6" }}>{usuario.username}</td>
                      <td style={{ padding: 10, borderBottom: "1px solid #F3F4F6" }}>{ROLES.find(rol => rol.value === usuario.rol)?.label ?? usuario.rol}</td>
                      <td style={{ padding: 10, borderBottom: "1px solid #F3F4F6", color: usuario.is_active ? "#166534" : "#991B1B" }}>{usuario.is_active ? "Activa" : "Desactivada"}</td>
                      <td style={{ padding: 10, borderBottom: "1px solid #F3F4F6" }}>
                        <button type="button" onClick={() => editar(usuario)} style={{ ...buttonStyle, padding: "6px 10px" }}>Editar</button>
                      </td>
                    </tr>
                  ))}
                  {usuariosFiltrados.length === 0 && <tr><td colSpan={5} style={{ padding: 16, color: "#6B7280" }}>No hay usuarios que coincidan con la búsqueda.</td></tr>}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section style={{ background: "white", border: "1px solid #E5E7EB", borderRadius: 12, padding: 20 }}>
          <h2 style={{ margin: "0 0 8px", fontSize: 18 }}>Vincular acudientes y estudiantes</h2>
          <p style={{ margin: "0 0 16px", color: "#6B7280", fontSize: 13 }}>Cada estudiante puede tener un acudiente principal; un acudiente puede estar vinculado a varios estudiantes.</p>
          <form onSubmit={guardarVinculacion} style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: 12, marginBottom: 18 }}>
            <label style={{ fontSize: 13, fontWeight: 600 }}>Estudiante
              <select required value={estudianteId} onChange={event => setEstudianteId(event.target.value)} style={inputStyle}>
                <option value="">Selecciona un estudiante</option>
                {estudiantes.filter(est => !vinculaciones.find(v => v.estudiante_id === est.perfil_id)?.acudiente_id).map(est => (
                  <option key={est.perfil_id} value={est.perfil_id!}>{nombreCompleto(est)}{est.curso_nombre ? ` · ${est.curso_nombre}` : ""}</option>
                ))}
              </select>
            </label>
            <label style={{ fontSize: 13, fontWeight: 600 }}>Acudiente
              <select required value={acudienteId} onChange={event => setAcudienteId(event.target.value)} style={inputStyle}>
                <option value="">Selecciona un acudiente</option>
                {acudientes.map(acudiente => <option key={acudiente.perfil_id} value={acudiente.perfil_id!}>{nombreCompleto(acudiente)}</option>)}
              </select>
            </label>
            <button type="submit" disabled={guardando || !estudianteId || !acudienteId} style={{ ...buttonStyle, alignSelf: "end", opacity: guardando ? 0.6 : 1 }}>Vincular</button>
          </form>
          <div style={{ overflowX: "auto" }}>
            <table style={{ width: "100%", borderCollapse: "collapse", minWidth: 560 }}>
              <thead><tr>{["Estudiante", "Curso", "Acudiente", "Acción"].map(titulo => <th key={titulo} style={{ textAlign: "left", padding: 10, borderBottom: "1px solid #E5E7EB", color: "#6B7280", fontSize: 12 }}>{titulo}</th>)}</tr></thead>
              <tbody>
                {vinculaciones.filter(vinculo => vinculo.acudiente_id).map(vinculo => (
                  <tr key={vinculo.estudiante_id}>
                    <td style={{ padding: 10, borderBottom: "1px solid #F3F4F6" }}>{vinculo.estudiante}</td>
                    <td style={{ padding: 10, borderBottom: "1px solid #F3F4F6" }}>{[vinculo.grado, vinculo.curso].filter(Boolean).join(" · ") || "Sin curso"}</td>
                    <td style={{ padding: 10, borderBottom: "1px solid #F3F4F6" }}>{vinculo.acudiente}</td>
                    <td style={{ padding: 10, borderBottom: "1px solid #F3F4F6" }}>
                      <button type="button" onClick={() => void quitarVinculacion(vinculo.estudiante_id)} style={{ ...buttonStyle, padding: "6px 10px", background: "#B91C1C" }}>Desvincular</button>
                    </td>
                  </tr>
                ))}
                {!vinculaciones.some(vinculo => vinculo.acudiente_id) && <tr><td colSpan={4} style={{ padding: 16, color: "#6B7280" }}>Aún no hay acudientes vinculados.</td></tr>}
              </tbody>
            </table>
          </div>
        </section>

        <ConfiguracionAcademica />
        <ImportacionCSV onImportado={cargarDatos} />
      </div>
    </main>
  );
}
