import "@fontsource-variable/overpass";
import { createRoot } from "react-dom/client";
import { App } from "./App.tsx";
import "./layout.css";
import "./planner.css";
import "./notices.css";
import "./places.css";

createRoot(document.getElementById("root")!).render(<App />);
