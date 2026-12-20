// What the build does for a first visit, which starts at the home page and goes on to the trip planner.
//
// public/home.html is one 3.9 MB file with its pictures and fonts inside, so a browser could show nothing until most
// of it had arrived, and could keep none of it. In the built site each one is a file of its own: the page is a quarter
// of the size, the pictures load beside it, and a second visit doesn't load them again. Once the page is up it fetches
// the planner's files and wakes the API, so "Plan a trip" opens quickly. public/home.html stays exactly as designed.
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import type { Plugin } from "vite";

const EMBEDDED = /data:(font\/woff2|image\/jpeg|image\/png);base64,([A-Za-z0-9+/=]+)/g;
const EXTENSION: Record<string, string> = { "font/woff2": "woff2", "image/jpeg": "jpg", "image/png": "png" };

export function homePage(): Plugin {
  let dist = "";
  let api = ""; // Empty where the site and the API share an address, as in the preview.
  let planner: string[] = [];

  function split(html: string): string {
    mkdirSync(path.join(dist, "assets"), { recursive: true });
    // The planner already serves the same fonts, so both pages share them.
    const fonts = new Map(
      readdirSync(path.join(dist, "fonts"))
        .filter((name) => name.endsWith(".woff2"))
        .map((name) => [readFileSync(path.join(dist, "fonts", name)).toString("base64"), `/fonts/${name}`]),
    );
    const scene: string[] = []; // The pictures the 3D road is drawn with, wanted as soon as the script runs.
    const page = html.replace(EMBEDDED, (_, type: string, data: string, at: number) => {
      const shared = fonts.get(data);
      if (shared) return shared;
      const hash = createHash("sha256").update(data).digest("hex").slice(0, 8);
      const url = `/assets/home-${hash}.${EXTENSION[type]}`;
      writeFileSync(path.join(dist, url), Buffer.from(data, "base64"));
      if (html.slice(at - 2, at) === '="') scene.push(url); // A script's string, not a style's url("…").
      return url;
    });
    // three.js asks for its pictures with crossorigin, and a preload is only used if it asks in the same way.
    const preload = scene.map((url) => `<link rel="preload" as="image" crossorigin href="${url}">`).join("");
    return page.replace("</title>", `</title>${preload}`);
  }

  /** After the page has loaded, and never in its way. Nothing is assessed: that starts when the planner opens. */
  function next(): string {
    const files = JSON.stringify(planner.map((name) => `/${name}`));
    const wake = api ? `fetch(${JSON.stringify(`${api}/v1/context?mode=LIVE`)}).catch(()=>{});` : "";
    return `<script>addEventListener("load",()=>{for(const href of ${files})document.head.append(Object.assign(document.createElement("link"),{rel:"prefetch",href}));${wake}});</script>`;
  }

  return {
    name: "home-page",
    apply: "build",
    configResolved(config) {
      dist = path.resolve(config.root, config.build.outDir);
      api = config.env.VITE_API_BASE ?? "";
    },
    // The planner asks the API as soon as its code runs, so the connection is opened while that code arrives.
    transformIndexHtml: () =>
      api ? [{ tag: "link", attrs: { rel: "preconnect", href: api, crossorigin: true }, injectTo: "head-prepend" }] : [],
    writeBundle(_, bundle) {
      planner = Object.keys(bundle).filter((name) => /^assets\/(index|RoadMap|maplibre-gl)\b.*\.(js|css)$/.test(name));
    },
    closeBundle() {
      const page = path.join(dist, "home.html");
      if (!existsSync(page)) return;
      writeFileSync(page, split(readFileSync(page, "utf8")).replace("</body>", `${next()}</body>`));
    },
  };
}
