"use client";
import { useEffect, useState } from "react";
import { API_ENDPOINTS, apiFetch } from "./api/config";
import { BookOpen, Upload, MessagesSquare, NotebookText, FolderOpen } from "lucide-react";
import FileUpload from "../components/FileUpload";
import DocumentLibrary from "../components/DocumentLibrary";
import ChatInterface from "../components/ChatInterface";
const tabs = ["Library", "Documents", "General", "Sample", "Upload PDF"] as const;
const icons = [FolderOpen, BookOpen, MessagesSquare, NotebookText, Upload];
const sections = ["library", "documents", "general", "sample", "upload"] as const;
export default function Home() {
  const [access, setAccess] = useState<"checking" | "public" | "locked" | "signed-in">("checking");
  const [token, setToken] = useState("");
  const [loginError, setLoginError] = useState("");
  const [signingIn, setSigningIn] = useState(false);
  useEffect(() => {
    const locked = () => setAccess("locked");
    window.addEventListener("pagetrace:locked", locked);
    const controller = new AbortController();
    apiFetch(API_ENDPOINTS.SESSION, {signal: controller.signal})
      .then(async response => {
        if (!response.ok) throw Error();
        const info = await response.json();
        if (!controller.signal.aborted) setAccess(info.required ? (info.authenticated ? "signed-in" : "locked") : "public");
      })
      .catch(() => { if (!controller.signal.aborted) setAccess("public"); }); // offline sample remains usable
    return () => {controller.abort(); window.removeEventListener("pagetrace:locked", locked);};
  }, []);

  async function signIn() {
    setSigningIn(true); setLoginError("");
    try {
      const result = await apiFetch(API_ENDPOINTS.SESSION, {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({token})});
      if (!result.ok) { setLoginError(result.status === 429 ? "Too many attempts. Wait one minute and retry." : "Access token not accepted."); return; }
      setToken(""); setAccess("signed-in");
    } catch {setLoginError("Could not connect to PageTrace.");}
    finally {setSigningIn(false);}
  }
  async function signOut() {
    try {
      const result = await apiFetch(API_ENDPOINTS.SESSION, {method:"DELETE"});
      if (result.ok) setAccess("locked");
    } catch {setLoginError("Could not sign out. Close the session or retry.");}
  }
  const [mode, select] = useState<(typeof tabs)[number]>("Library");
  // The project tour links to these views without sending a question or uploading a file.
  useEffect(() => {
    const syncView = () => {
      const index = sections.findIndex((id) => "#" + id === window.location.hash);
      select(tabs[index] ?? "Library");
    };
    syncView();
    window.addEventListener("hashchange", syncView);
    return () => window.removeEventListener("hashchange", syncView);
  }, []);
  return (
    <>
      {access !== "locked" && access !== "checking" && <a className="skip-link" href="#workspace-content" onClick={(event) => {event.preventDefault(); document.getElementById("workspace-content")?.focus();}}>Skip to workspace</a>}
      <header>
        <div>
          <strong>
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="29" height="29" aria-hidden="true" focusable="false"><path fill="#ff6054" d="M3 11C17 5 37 10 48 22V72Q31 55 3 59Z"/>
   <path fill="#ffac5d" fillRule="evenodd" d="M52 22C63 10 83 5 97 11V59Q69 55 52 72Z M64 29L84 26a3.6 3.6 0 1 1 1 7l-20 3a3.6 3.6 0 1 1-1-7Z M64 43L84 40a3.6 3.6 0 1 1 1 7l-20 3a3.6 3.6 0 1 1-1-7Z"/>
   <path fill="#ff6054" d="M8 63Q33 60 50 79Q67 60 92 63V72Q69 68 50 85Q31 68 8 72Z"/>
   <path fill="#ffac5d" d="M13 76Q33 73 50 90Q67 73 87 76V85Q67 81 50 96Q33 81 13 85Z"/></svg> PageTrace
          </strong>
          <div className="header-session"><span>Document workspace</span>{access === "signed-in" && <button type="button" className="outline-action" onClick={signOut}>Sign out</button>}</div>
        </div>
      </header>
      {access === "checking" ? <main className="access-screen"><p role="status">Checking access…</p></main> : access === "locked" ? (
        <main className="access-screen">
          <section aria-labelledby="access-title">
            <h1 id="access-title">Sign in to PageTrace</h1>
            <p>Enter the access token configured by your workspace administrator.</p>
            <form className="access-form" onSubmit={event => {event.preventDefault(); void signIn();}}>
              <label htmlFor="access-token">Access token</label>
              <input id="access-token" type="password" autoComplete="current-password" value={token}
                     onChange={event => setToken(event.target.value)} required maxLength={512} />
              <button type="submit" disabled={signingIn || !token}>{signingIn ? "Signing in…" : "Sign in"}</button>
            </form>
            {loginError && <p role="alert">{loginError}</p>}
          </section>
        </main>
      ) : <main id="workspace">
        <nav aria-label="PageTrace workspaces">
          {tabs.map((label, i) => {
            const Icon = icons[i];
            return (
              <button
                key={label}
                aria-pressed={mode === label}
                onClick={() => {
                  if (mode !== label) window.location.hash = sections[i];
                }}
              >
                <Icon size={17} aria-hidden="true" />
                {label === "Documents" ? "Research" : label}
              </button>
            );
          })}
        </nav>
        {tabs.map((label) => (
          <div key={label} hidden={label !== mode} id={label === mode ? "workspace-content" : undefined} tabIndex={label === mode ? -1 : undefined}>
            {label === "Library" ? (
              <DocumentLibrary active={mode === label} />
            ) : label === "Upload PDF" ? (
              <FileUpload />
            ) : (
              <ChatInterface mode={label} persistHistory={access === "public"} />
            )}
          </div>
        ))}
      </main>}
    </>
  );
}
