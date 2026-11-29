// Static export for GitHub Pages. Set SITE_BASE_PATH=/repo-name when hosting under a sub-path.
const base = process.env.SITE_BASE_PATH || "";
export default {
  output: "export",
  basePath: base,
  images: { unoptimized: true },
  env: { NEXT_PUBLIC_BASE: base },
  trailingSlash: true,
};
