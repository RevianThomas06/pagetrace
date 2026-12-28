"use client";
import { useEffect, useState } from "react";
import { BookOpen, Upload, MessagesSquare, NotebookText, FolderOpen } from "lucide-react";
import FileUpload from "../components/FileUpload";
import DocumentLibrary from "../components/DocumentLibrary";
import ChatInterface from "../components/ChatInterface";
const tabs = ["Library", "Documents", "General", "Sample", "Upload PDF"] as const;
const icons = [FolderOpen, BookOpen, MessagesSquare, NotebookText, Upload];
const sections = ["library", "documents", "general", "sample", "upload"] as const;
export default function Home() {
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
      <a className="skip-link" href="#workspace-content" onClick={(event) => {event.preventDefault(); document.getElementById("workspace-content")?.focus();}}>Skip to workspace</a>
      <header>
        <div>
          <strong>
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="29" height="29" aria-hidden="true" focusable="false"><path fill="#ff6054" d="M3 11C17 5 37 10 48 22V72Q31 55 3 59Z"/>
   <path fill="#ffac5d" fillRule="evenodd" d="M52 22C63 10 83 5 97 11V59Q69 55 52 72Z M64 29L84 26a3.6 3.6 0 1 1 1 7l-20 3a3.6 3.6 0 1 1-1-7Z M64 43L84 40a3.6 3.6 0 1 1 1 7l-20 3a3.6 3.6 0 1 1-1-7Z"/>
   <path fill="#ff6054" d="M8 63Q33 60 50 79Q67 60 92 63V72Q69 68 50 85Q31 68 8 72Z"/>
   <path fill="#ffac5d" d="M13 76Q33 73 50 90Q67 73 87 76V85Q67 81 50 96Q33 81 13 85Z"/></svg> PageTrace
          </strong>
          <span>Document workspace</span>
        </div>
      </header>
      <main id="workspace">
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
              <ChatInterface mode={label} />
            )}
          </div>
        ))}
      </main>
    </>
  );
}
