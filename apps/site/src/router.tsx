import { useEffect, useState } from "react";

export function navigate(to: string) {
  window.history.pushState(null, "", to);
  window.dispatchEvent(new PopStateEvent("popstate"));
}

export function useRoute(): string {
  const [path, setPath] = useState(window.location.pathname);
  useEffect(() => {
    const on = () => {
      setPath(window.location.pathname);
      window.scrollTo(0, 0);
      // Honor in-page anchors like /#get-started after the new view renders
      if (window.location.hash.length > 1) {
        const el = document.getElementById(window.location.hash.slice(1));
        if (el) setTimeout(() => el.scrollIntoView({ behavior: "smooth" }), 50);
      }
    };
    window.addEventListener("popstate", on);
    return () => window.removeEventListener("popstate", on);
  }, []);
  return path;
}

/** Click-anywhere interception for same-origin links — plain anchors get
 *  client-side navigation; target=_blank and pure-hash links are untouched. */
export function useLinkInterceptor() {
  useEffect(() => {
    const onClick = (e: MouseEvent) => {
      const a = (e.target as HTMLElement).closest("a");
      if (!a) return;
      const href = a.getAttribute("href") ?? "";
      if (!href.startsWith("/") || a.target === "_blank") return;
      e.preventDefault();
      navigate(href);
    };
    document.addEventListener("click", onClick);
    return () => document.removeEventListener("click", onClick);
  }, []);
}

// Old hash routes shared before real paths existed — keep them working.
const LEGACY_HASHES: Record<string, string> = {
  "#postcode": "/postcode",
  "#features": "/features",
  "#zip": "/zip",
  "#about": "/about",
  "#build": "/about",
  "#business": "/business",
  "#commerce": "/commerce",
  "#geo": "/geo",
  "#mcp": "/mcp",
};

export function legacyHashRedirect(): boolean {
  const target = LEGACY_HASHES[window.location.hash];
  if (target) {
    window.history.replaceState(null, "", target);
    return true;
  }
  return false;
}
