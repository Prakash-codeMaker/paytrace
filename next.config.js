/** @type {import('next').NextConfig} */
const nextConfig = {
  serverExternalPackages: ['pg'],
  async rewrites() {
    // Match the webhook path used in Pilgrim's challenge instructions while
    // retaining the conventional /api path for dashboard calls.
    return [{ source: '/webhooks/payments', destination: '/api/webhooks/payments' }];
  }
};
module.exports = nextConfig;
