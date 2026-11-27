import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Estático: `out/` se sirve con cualquier servidor de ficheros, sin Node.
  output: "export",
  trailingSlash: true,
  devIndicators: false,
  // Para publicarlo en una subcarpeta: `NEXT_PUBLIC_BASE_PATH=/pitch pnpm build`.
  basePath: process.env.NEXT_PUBLIC_BASE_PATH || undefined,
};

export default nextConfig;
