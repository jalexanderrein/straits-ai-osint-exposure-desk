import { createRoot } from "react-dom/client";
import App from "./App";
import "./index.css";

if (!window.location.hash) {
  window.location.hash = "#/";
}

createRoot(document.getElementById("root")!).render(<App />);

/* Installable web app: offline cache when served over http(s) as a top-level page (not inside an iframe or the iOS shell). */
if (import.meta.env.PROD && "serviceWorker" in navigator && location.protocol.startsWith("http") && window.top === window.self) {
  window.addEventListener("load", () => navigator.serviceWorker.register("./sw.js").catch(() => {}));
}
