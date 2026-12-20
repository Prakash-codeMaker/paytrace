# PayTrace presentation frontend v1.3.1

The exact static presentation frontend and Vercel proxy configuration are packaged separately:

https://files.catbox.moe/cwqh98.gz

Live site: https://paytrace-command-center.vercel.app

This frontend proxies `/api/*` and `/webhooks/payments` to the existing backend at https://pilgrim-paytrace.vercel.app. It does not replace the Next.js backend or reconciliation engine.
