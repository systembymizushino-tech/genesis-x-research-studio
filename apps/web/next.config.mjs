import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  // Pin the workspace root so a stray lockfile in the user's home folder is not picked up.
  outputFileTracingRoot: here,
  // The read-only snapshot (snapshot/api.json) is read from disk at request time; ship it with every page.
  outputFileTracingIncludes: { "/**/*": ["./snapshot/api.json"], "/": ["./snapshot/api.json"] },
};

export default nextConfig;
