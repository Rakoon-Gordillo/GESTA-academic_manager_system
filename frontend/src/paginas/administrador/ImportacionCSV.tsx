import { useState, type ChangeEvent } from "react";
import { administradorAPI, type AdministradorImportacionCSV } from "../../services/api";

const buttonStyle = {
  border: 0,
  borderRadius: 8,
  padding: "9px 14px",
  background: "#2563EB",
  color: "white",
  fontWeight: 600,
  cursor: "pointer",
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

const sectionStyle = {
  background: "white",
  border: "1px solid #E5E7EB",
  borderRadius: 12,
  padding: 20,
};

type Props = {
  onImportado?: () => Promise<void>;
};

export default function ImportacionCSV({ onImportado }: Props) {
  const [archivo, setArchivo] = useState<File | null>(null);
  const [contenido, setContenido] = useState("");
  const [revision, setRevision] = useState<AdministradorImportacionCSV | null>(null);
  const [cargando, setCargando] = useState(false);
  const [error, setError] = useState("");
  const [confirmacion, setConfirmacion] = useState("");

  function seleccionarArchivo(event: ChangeEvent<HTMLInputElement>) {
    const seleccionado = event.target.files?.[0] ?? null;
    setArchivo(seleccionado);
    setContenido("");
    setRevision(null);
    setError("");
    setConfirmacion("");
    if (seleccionado && seleccionado.size > 5 * 1024 * 1024) {
      setArchivo(null);
      setError("El archivo supera el límite de 5 MB.");
    }
  }

  async function revisar() {
    if (!archivo) return;
    setCargando(true);
    setError("");
    setConfirmacion("");
    try {
      const csv = await archivo.text();
      const resultado = await administradorAPI.revisarImportacionCSV(csv);
      setContenido(csv);
      setRevision(resultado);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo validar el CSV.");
      setRevision(null);
    } finally {
      setCargando(false);
    }
  }

  async function confirmar() {
    if (!revision?.puede_importar || !contenido) return;
    setCargando(true);
    setError("");
    setConfirmacion("");
    try {
      const resultado = await administradorAPI.confirmarImportacionCSV(contenido);
      setConfirmacion(`Importación completada: ${resultado.creados} cuentas creadas.`);
      setArchivo(null);
      setContenido("");
      setRevision(null);
      await onImportado?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo completar la importación.");
    } finally {
      setCargando(false);
    }
  }

  return (
    <section style={sectionStyle}>
      <h2 style={{ margin: "0 0 8px", fontSize: 18 }}>Importar estudiantes, acudientes y docentes</h2>
      <p style={{ margin: "0 0 12px", color: "#6B7280", fontSize: 13 }}>
        Sube un CSV de hasta 5 MB y 1000 registros. Primero se validan duplicados, roles,
        contraseñas, cursos y vínculos; no se crea ninguna cuenta hasta confirmar.
      </p>
      <details style={{ marginBottom: 14, color: "#4B5563", fontSize: 13 }}>
        <summary style={{ cursor: "pointer", fontWeight: 600 }}>Formato requerido</summary>
        <p>Encabezados: <code>rol,username,password,nombres,apellidos,email,telefono,curso_id,acudiente_username</code>.</p>
        <p>Usa los roles <code>docente</code>, <code>estudiante</code> o <code>acudiente</code>.
          Los estudiantes requieren un <code>curso_id</code> existente. El acudiente es opcional
          y se referencia por su username (puede estar en el mismo archivo). El teléfono es
          obligatorio para acudientes. La contraseña inicial debe cumplir la política del sistema.</p>
        <p>No compartas el CSV por canales inseguros: incluye contraseñas iniciales.</p>
      </details>
      <label style={{ display: "block", maxWidth: 520, marginBottom: 12, fontSize: 13, fontWeight: 600 }}>
        Archivo CSV
        <input type="file" accept=".csv,text/csv" onChange={seleccionarArchivo} style={{ ...inputStyle, marginTop: 4 }} />
      </label>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
        <button type="button" disabled={!archivo || cargando} onClick={() => void revisar()} style={{ ...buttonStyle, opacity: !archivo || cargando ? 0.6 : 1 }}>
          {cargando ? "Procesando..." : "Validar archivo"}
        </button>
        {revision?.puede_importar && (
          <button type="button" disabled={cargando} onClick={() => void confirmar()} style={{ ...buttonStyle, background: "#15803D", opacity: cargando ? 0.6 : 1 }}>
            Confirmar importación ({revision.validos})
          </button>
        )}
      </div>
      {error && <div role="alert" style={{ whiteSpace: "pre-line", padding: 12, marginTop: 12, borderRadius: 8, color: "#991B1B", background: "#FEE2E2" }}>{error}</div>}
      {confirmacion && <div role="status" style={{ padding: 12, marginTop: 12, borderRadius: 8, color: "#166534", background: "#DCFCE7" }}>{confirmacion}</div>}
      {revision && (
        <div style={{ marginTop: 14 }} aria-live="polite">
          <p>
            Revisión: {revision.validos} de {revision.total} registros válidos.
            {revision.puede_importar ? " Puedes confirmar la importación." : " Corrige los errores y vuelve a validar."}
          </p>
          {revision.errores.length > 0 && (
            <ul style={{ maxHeight: 220, overflowY: "auto", padding: "10px 10px 10px 30px", background: "#FEF2F2", color: "#991B1B", borderRadius: 8 }}>
              {revision.errores.map((item, index) => (
                <li key={`${item.fila}-${item.campo}-${index}`}>
                  Fila {item.fila}, {item.campo}: {item.mensaje}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </section>
  );
}
