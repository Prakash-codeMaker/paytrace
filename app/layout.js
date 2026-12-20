import './globals.css';

export const metadata = {
  title: 'PayTrace — Payment Intelligence',
  description: 'A clear, auditable view of payment reconciliation across orders, gateways, settlements, refunds, COD remittances and bank credits.',
  applicationName: 'PayTrace',
  themeColor: '#111827',
};

export default function RootLayout({ children }) {
  return <html lang="en"><body>{children}</body></html>;
}
