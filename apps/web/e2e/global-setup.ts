import { execFileSync } from 'node:child_process';

/** Local runs share one client fingerprint, so repeated runs trip the (correct) sign-in rate limits. Clear only the
 *  local dev database's counters, and only when testing localhost. Never runs against staging or production. */
export default function globalSetup() {
  const base = process.env.E2E_BASE_URL ?? 'http://localhost:3000';
  if (!/^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(base)) return;
  try {
    execFileSync('docker', ['exec', 'honeish-db-1', 'psql', '-U', 'honeish', '-d', 'honeish', '-tAc',
      "delete from rate_counter where bucket in ('login','reauth','register','customer_login','checkout','forgot')"], { stdio: 'ignore' });
  } catch { /* database not in docker: nothing to reset */ }
}
