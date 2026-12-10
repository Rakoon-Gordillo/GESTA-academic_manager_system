import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  administradorAPI,
  type AdministradorAnioLectivo,
  type AdministradorAsignatura,
  type AdministradorCurso,
  type AdministradorGrado,
  type AdministradorPeriodoAcademico,
  type AdministradorUsuario,
} from "../../services/api";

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

const sectionStyle = {
  background: "white",
  border: "1px solid #E5E7EB",
  borderRadius: 12,
  padding: 20,
};

const fieldStyle = { fontSize: 13, fontWeight: 600 };

function nombreUsuario(usuario: AdministradorUsuario) {
  return `${usuario.first_name} ${usuario.last_name}`.trim() || usuario.username;
}

export default function ConfiguracionAcademica() {
  const [anios, setAnios] = useState<AdministradorAnioLectivo[]>([]);
  const [periodos, setPeriodos] = useState<AdministradorPeriodoAcademico[]>([]);
  const [grados, setGrados] = useState<AdministradorGrado[]>([]);
  const [cursos, setCursos] = useState<AdministradorCurso[]>([]);
  const [asignaturas, setAsignaturas] = useState<AdministradorAsignatura[]>([]);
  const [usuarios, setUsuarios] = useState<AdministradorUsuario[]>([]);
  const [anioId, setAnioId] = useState("");
  const [periodoId, setPeriodoId] = useState("");
  const [gradoId, setGradoId] = useState("");
  const [cursoId, setCursoId] = useState("");
  const [asignaturaId, setAsignaturaId] = useState("");
  const [estudianteId, setEstudianteId] = useState("");
  const [cursoMatriculaId, setCursoMatriculaId] = useState("");
  const [anio, setAnio] = useState({ nombre: "", fecha_inicio: "", fecha_fin: "", activo: false });
  const [periodo, setPeriodo] = useState({
    nombre: "", anio_lectivo_id: "", fecha_inicio: "", fecha_fin: "", activo: false,
  });
  const [grado, setGrado] = useState({ nombre: "", nivel: 0 });
  const [curso, setCurso] = useState({ nombre: "", grado_id: "", docente_titular_id: "" });
  const [asignatura, setAsignatura] = useState({ nombre: "", curso_id: "", docente_id: "" });
  const [cargando, setCargando] = useState(true);
  const [guardando, setGuardando] = useState(false);
  const [error, setError] = useState("");
  const [confirmacion, setConfirmacion] = useState("");

  const cargarDatos = useCallback(async () => {
    setCargando(true);
    setError("");
    try {
      const [aniosData, periodosData, gradosData, cursosData, asignaturasData, usuariosData] =
        await Promise.all([
          administradorAPI.getAniosLectivos(),
          administradorAPI.getPeriodosAcademicos(),
          administradorAPI.getGrados(),
          administradorAPI.getCursosAcademicos(),
          administradorAPI.getAsignaturas(),
          administradorAPI.getUsuarios(),
        ]);
      setAnios(aniosData);
      setPeriodos(periodosData);
      setGrados(gradosData);
      setCursos(cursosData);
      setAsignaturas(asignaturasData);
      setUsuarios(usuariosData);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo cargar la estructura académica.");
    } finally {
      setCargando(false);
    }
  }, []);

  useEffect(() => {
    void cargarDatos();
  }, [cargarDatos]);

  const docentes = usuarios.filter(usuario => usuario.rol === "docente" && usuario.is_active && usuario.perfil_id);
  const estudiantes = usuarios.filter(usuario => usuario.rol === "estudiante" && usuario.is_active && usuario.perfil_id);

  async function ejecutar(accion: () => Promise<unknown>, mensaje: string) {
    setGuardando(true);
    setError("");
    setConfirmacion("");
    try {
      await accion();
      setConfirmacion(mensaje);
      await cargarDatos();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo guardar la configuración.");
    } finally {
      setGuardando(false);
    }
  }

  function guardarAnio(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void ejecutar(() => administradorAPI.guardarAnioLectivo(anioId || null, anio), "Año lectivo guardado.");
  }

  function guardarPeriodo(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void ejecutar(
      () => administradorAPI.guardarPeriodoAcademico(periodoId || null, {
        ...periodo,
        anio_lectivo_id: periodo.anio_lectivo_id || null,
      }),
      "Periodo académico guardado."
    );
  }

  function guardarGrado(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void ejecutar(() => administradorAPI.guardarGrado(gradoId || null, grado), "Grado guardado.");
  }

  function guardarCurso(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void ejecutar(
      () => administradorAPI.guardarCursoAcademico(cursoId || null, {
        ...curso,
        docente_titular_id: curso.docente_titular_id || null,
      }),
      "Grupo y docente titular guardados."
    );
  }

  function guardarAsignatura(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void ejecutar(
      () => administradorAPI.guardarAsignatura(asignaturaId || null, {
        ...asignatura,
        docente_id: asignatura.docente_id || null,
      }),
      "Asignatura y docente guardados."
    );
  }

  function guardarMatricula(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void ejecutar(
      () => administradorAPI.matricular(estudianteId, cursoMatriculaId),
      "Matrícula actualizada."
    );
  }

  return (
    <section style={{ display: "grid", gap: 16 }}>
      <div style={sectionStyle}>
        <h2 style={{ margin: "0 0 8px", fontSize: 18 }}>Estructura académica</h2>
        <p style={{ margin: "0 0 16px", color: "#6B7280", fontSize: 13 }}>
          Configura años, periodos, grados, grupos, asignaturas y responsables docentes.
        </p>
        {error && <div role="alert" style={{ whiteSpace: "pre-line", padding: 12, marginBottom: 12, borderRadius: 8, color: "#991B1B", background: "#FEE2E2" }}>{error}</div>}
        {confirmacion && <div role="status" style={{ padding: 12, marginBottom: 12, borderRadius: 8, color: "#166534", background: "#DCFCE7" }}>{confirmacion}</div>}
        {cargando ? <p>Cargando estructura académica...</p> : (
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(290px, 1fr))", gap: 14 }}>
            <form onSubmit={guardarAnio} style={sectionStyle}>
              <h3 style={{ margin: "0 0 12px", fontSize: 16 }}>Años lectivos ({anios.length})</h3>
              <label style={fieldStyle}>Editar existente
                <select value={anioId} onChange={event => {
                  const seleccionado = anios.find(item => item.id === event.target.value);
                  setAnioId(seleccionado?.id ?? "");
                  setAnio(seleccionado
                    ? { nombre: seleccionado.nombre, fecha_inicio: seleccionado.fecha_inicio, fecha_fin: seleccionado.fecha_fin, activo: seleccionado.activo }
                    : { nombre: "", fecha_inicio: "", fecha_fin: "", activo: false });
                }} style={inputStyle}>
                  <option value="">Crear año lectivo</option>
                  {anios.map(item => <option key={item.id} value={item.id}>{item.nombre}</option>)}
                </select>
              </label>
              <label style={fieldStyle}>Nombre
                <input required value={anio.nombre} onChange={event => setAnio({ ...anio, nombre: event.target.value })} style={inputStyle} />
              </label>
              <label style={fieldStyle}>Inicio
                <input type="date" required value={anio.fecha_inicio} onChange={event => setAnio({ ...anio, fecha_inicio: event.target.value })} style={inputStyle} />
              </label>
              <label style={fieldStyle}>Fin
                <input type="date" required value={anio.fecha_fin} onChange={event => setAnio({ ...anio, fecha_fin: event.target.value })} style={inputStyle} />
              </label>
              <label style={{ ...fieldStyle, display: "flex", gap: 8, alignItems: "center" }}>
                <input type="checkbox" checked={anio.activo} onChange={event => setAnio({ ...anio, activo: event.target.checked })} />
                Año activo
              </label>
              <button disabled={guardando} type="submit" style={buttonStyle}>{anioId ? "Guardar cambios" : "Crear año"}</button>
            </form>

            <form onSubmit={guardarPeriodo} style={sectionStyle}>
              <h3 style={{ margin: "0 0 12px", fontSize: 16 }}>Periodos ({periodos.length})</h3>
              <label style={fieldStyle}>Editar existente
                <select value={periodoId} onChange={event => {
                  const seleccionado = periodos.find(item => item.id === event.target.value);
                  setPeriodoId(seleccionado?.id ?? "");
                  setPeriodo(seleccionado
                    ? { nombre: seleccionado.nombre, anio_lectivo_id: seleccionado.anio_lectivo_id ?? "", fecha_inicio: seleccionado.fecha_inicio, fecha_fin: seleccionado.fecha_fin, activo: seleccionado.activo }
                    : { nombre: "", anio_lectivo_id: anios.find(item => item.activo)?.id ?? "", fecha_inicio: "", fecha_fin: "", activo: false });
                }} style={inputStyle}>
                  <option value="">Crear periodo</option>
                  {periodos.map(item => <option key={item.id} value={item.id}>{item.nombre}</option>)}
                </select>
              </label>
              <label style={fieldStyle}>Nombre
                <input required value={periodo.nombre} onChange={event => setPeriodo({ ...periodo, nombre: event.target.value })} style={inputStyle} />
              </label>
              <label style={fieldStyle}>Año lectivo
                <select required value={periodo.anio_lectivo_id} onChange={event => setPeriodo({ ...periodo, anio_lectivo_id: event.target.value })} style={inputStyle}>
                  <option value="">Selecciona un año</option>
                  {anios.map(item => <option key={item.id} value={item.id}>{item.nombre}</option>)}
                </select>
              </label>
              <label style={fieldStyle}>Inicio
                <input type="date" required value={periodo.fecha_inicio} onChange={event => setPeriodo({ ...periodo, fecha_inicio: event.target.value })} style={inputStyle} />
              </label>
              <label style={fieldStyle}>Fin
                <input type="date" required value={periodo.fecha_fin} onChange={event => setPeriodo({ ...periodo, fecha_fin: event.target.value })} style={inputStyle} />
              </label>
              <label style={{ ...fieldStyle, display: "flex", gap: 8, alignItems: "center" }}>
                <input type="checkbox" checked={periodo.activo} onChange={event => setPeriodo({ ...periodo, activo: event.target.checked })} />
                Periodo activo
              </label>
              <button disabled={guardando || anios.length === 0} type="submit" style={buttonStyle}>{periodoId ? "Guardar cambios" : "Crear periodo"}</button>
            </form>

            <form onSubmit={guardarGrado} style={sectionStyle}>
              <h3 style={{ margin: "0 0 12px", fontSize: 16 }}>Grados ({grados.length})</h3>
              <label style={fieldStyle}>Editar existente
                <select value={gradoId} onChange={event => {
                  const seleccionado = grados.find(item => item.id === event.target.value);
                  setGradoId(seleccionado?.id ?? "");
                  setGrado(seleccionado ? { nombre: seleccionado.nombre, nivel: seleccionado.nivel } : { nombre: "", nivel: 0 });
                }} style={inputStyle}>
                  <option value="">Crear grado</option>
                  {grados.map(item => <option key={item.id} value={item.id}>{item.nombre}</option>)}
                </select>
              </label>
              <label style={fieldStyle}>Nombre
                <input required value={grado.nombre} onChange={event => setGrado({ ...grado, nombre: event.target.value })} style={inputStyle} />
              </label>
              <label style={fieldStyle}>Nivel
                <input type="number" min="0" required value={grado.nivel} onChange={event => setGrado({ ...grado, nivel: Number(event.target.value) })} style={inputStyle} />
              </label>
              <button disabled={guardando} type="submit" style={buttonStyle}>{gradoId ? "Guardar cambios" : "Crear grado"}</button>
            </form>

            <form onSubmit={guardarCurso} style={sectionStyle}>
              <h3 style={{ margin: "0 0 12px", fontSize: 16 }}>Grupos y titular ({cursos.length})</h3>
              <label style={fieldStyle}>Editar existente
                <select value={cursoId} onChange={event => {
                  const seleccionado = cursos.find(item => item.id === event.target.value);
                  setCursoId(seleccionado?.id ?? "");
                  setCurso(seleccionado
                    ? { nombre: seleccionado.nombre, grado_id: seleccionado.grado_id, docente_titular_id: seleccionado.docente_titular_id ?? "" }
                    : { nombre: "", grado_id: "", docente_titular_id: "" });
                }} style={inputStyle}>
                  <option value="">Crear grupo</option>
                  {cursos.map(item => <option key={item.id} value={item.id}>{item.grado_nombre} · {item.nombre}</option>)}
                </select>
              </label>
              <label style={fieldStyle}>Nombre del grupo
                <input required value={curso.nombre} onChange={event => setCurso({ ...curso, nombre: event.target.value })} style={inputStyle} />
              </label>
              <label style={fieldStyle}>Grado
                <select required value={curso.grado_id} onChange={event => setCurso({ ...curso, grado_id: event.target.value })} style={inputStyle}>
                  <option value="">Selecciona un grado</option>
                  {grados.map(item => <option key={item.id} value={item.id}>{item.nombre}</option>)}
                </select>
              </label>
              <label style={fieldStyle}>Docente titular
                <select value={curso.docente_titular_id} onChange={event => setCurso({ ...curso, docente_titular_id: event.target.value })} style={inputStyle}>
                  <option value="">Sin asignar</option>
                  {docentes.map(item => <option key={item.perfil_id} value={item.perfil_id!}>{nombreUsuario(item)}</option>)}
                </select>
              </label>
              <button disabled={guardando || grados.length === 0} type="submit" style={buttonStyle}>{cursoId ? "Guardar cambios" : "Crear grupo"}</button>
            </form>

            <form onSubmit={guardarAsignatura} style={sectionStyle}>
              <h3 style={{ margin: "0 0 12px", fontSize: 16 }}>Asignaturas y docentes ({asignaturas.length})</h3>
              <label style={fieldStyle}>Editar existente
                <select value={asignaturaId} onChange={event => {
                  const seleccionado = asignaturas.find(item => item.id === event.target.value);
                  setAsignaturaId(seleccionado?.id ?? "");
                  setAsignatura(seleccionado
                    ? { nombre: seleccionado.nombre, curso_id: seleccionado.curso_id, docente_id: seleccionado.docente_id ?? "" }
                    : { nombre: "", curso_id: "", docente_id: "" });
                }} style={inputStyle}>
                  <option value="">Crear asignatura</option>
                  {asignaturas.map(item => <option key={item.id} value={item.id}>{item.curso_nombre} · {item.nombre}</option>)}
                </select>
              </label>
              <label style={fieldStyle}>Nombre
                <input required value={asignatura.nombre} onChange={event => setAsignatura({ ...asignatura, nombre: event.target.value })} style={inputStyle} />
              </label>
              <label style={fieldStyle}>Grupo
                <select required value={asignatura.curso_id} onChange={event => setAsignatura({ ...asignatura, curso_id: event.target.value })} style={inputStyle}>
                  <option value="">Selecciona un grupo</option>
                  {cursos.map(item => <option key={item.id} value={item.id}>{item.grado_nombre} · {item.nombre}</option>)}
                </select>
              </label>
              <label style={fieldStyle}>Docente
                <select value={asignatura.docente_id} onChange={event => setAsignatura({ ...asignatura, docente_id: event.target.value })} style={inputStyle}>
                  <option value="">Sin asignar</option>
                  {docentes.map(item => <option key={item.perfil_id} value={item.perfil_id!}>{nombreUsuario(item)}</option>)}
                </select>
              </label>
              <button disabled={guardando || cursos.length === 0} type="submit" style={buttonStyle}>{asignaturaId ? "Guardar cambios" : "Crear asignatura"}</button>
            </form>

            <form onSubmit={guardarMatricula} style={sectionStyle}>
              <h3 style={{ margin: "0 0 12px", fontSize: 16 }}>Matrícula</h3>
              <label style={fieldStyle}>Estudiante
                <select required value={estudianteId} onChange={event => {
                  const elegido = estudiantes.find(item => item.perfil_id === event.target.value);
                  setEstudianteId(event.target.value);
                  setCursoMatriculaId(elegido?.curso_id ?? "");
                }} style={inputStyle}>
                  <option value="">Selecciona un estudiante</option>
                  {estudiantes.map(item => <option key={item.perfil_id} value={item.perfil_id!}>{nombreUsuario(item)}</option>)}
                </select>
              </label>
              <label style={fieldStyle}>Grupo
                <select required value={cursoMatriculaId} onChange={event => setCursoMatriculaId(event.target.value)} style={inputStyle}>
                  <option value="">Selecciona un grupo</option>
                  {cursos.map(item => <option key={item.id} value={item.id}>{item.grado_nombre} · {item.nombre}</option>)}
                </select>
              </label>
              <button disabled={guardando || cursos.length === 0 || !estudiantes.length} type="submit" style={buttonStyle}>Guardar matrícula</button>
            </form>
          </div>
        )}
      </div>
    </section>
  );
}
