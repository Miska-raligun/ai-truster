/** @type {import('next').NextConfig} */
module.exports = {
  reactStrictMode: true,
  // Static export — produces ./out, served by the FastAPI backend at runtime.
  output: "export",
  // Generates /certify/index.html instead of /certify.html so a single
  // StaticFiles mount with html=True can resolve both `/certify` and `/certify/`.
  trailingSlash: true,
  images: { unoptimized: true },
};
