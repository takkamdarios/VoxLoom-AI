/** @type {import('next').NextConfig} */
const apiOrigin = process.env.VOXLOOM_API_PROXY_ORIGIN ?? "http://localhost:8010";

const nextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  async redirects() {
    return [{ source: "/war-room", destination: "/loomcircle", permanent: true }];
  },
  async rewrites() {
    // Same-origin proxy so session cookies work reliably with the Next middleware.
    return [
      {
        source: "/api/:path*",
        destination: `${apiOrigin}/:path*`,
      },
    ];
  },
};

export default nextConfig;
