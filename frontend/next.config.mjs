/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // Multi-step chat can exceed the default 30-second proxy idle timeout.
  experimental: { proxyTimeout: 180_000 },
  async rewrites() {
    return [
      {
        source: '/api/v1/:path*',
        destination: 'http://127.0.0.1:8000/api/v1/:path*',
      },
    ];
  },
};

export default nextConfig;
