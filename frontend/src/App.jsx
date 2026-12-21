import { useEffect, useState } from "react";
import { api } from "./api.js";
import Project from "./Project.jsx";

const nameFromAddress = () => decodeURIComponent(window.location.hash.slice(1));

export default function App() {
  const [names, setNames] = useState([]);
  const [project, setProject] = useState(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  // Every request goes through here, so buttons lock and errors show in one place.
  async function send(message, path, body) {
    setBusy(message);
    setError("");
    try {
      const data = await api(path, body);
      setProject(data);
      window.location.hash = encodeURIComponent(data.name);
      return true;
    } catch (failure) {
      setError(failure.message);
      return false;
    } finally {
      setBusy("");
    }
  }

  useEffect(() => {
    if (nameFromAddress()) {
      send("Opening...", `/${encodeURIComponent(nameFromAddress())}`);
    }
  }, []);

  useEffect(() => {
    api("").then(setNames).catch((failure) => setError(failure.message));
  }, [project?.name]);

  function close() {
    window.location.hash = "";
    setProject(null);
    setError("");
  }

  async function create(event) {
    event.preventDefault();
    const form = new FormData(event.target);
    await send("Creating...", "", Object.fromEntries(form));
  }

  return (
    <main>
      <header>
        <h1>AI SDLC Orchestrator</h1>
        {project && <button onClick={close}>All projects</button>}
      </header>
      {error && <p role="alert" className="error">{error}</p>}
      {busy && <p role="status" className="busy">{busy}</p>}

      {project ? (
        <Project key={project.name} project={project} busy={busy !== ""} send={send} />
      ) : (
        <>
          <form onSubmit={create} className="card">
            <h2>New project</h2>
            <label>
              Name
              <input name="name" required maxLength="60" />
            </label>
            <label>
              Describe your idea
              <textarea name="idea" required rows="4" maxLength="5000" />
            </label>
            <button disabled={busy !== ""}>Create</button>
          </form>
          {names.length > 0 && (
            <section className="card">
              <h2>Saved projects</h2>
              {names.map((name) => (
                <button key={name} onClick={() => send("Opening...", `/${encodeURIComponent(name)}`)}>
                  {name}
                </button>
              ))}
            </section>
          )}
        </>
      )}
    </main>
  );
}
