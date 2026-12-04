import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

export const API_DIR = fileURLToPath(new URL('../../../services/api', import.meta.url));

/** True while the API targets the demo ERPNext site (HONEISH_ERP_IS_DEMO=true). Tests that need demo stock, demo order
 *  history or a live ERPNext round-trip only run then — never against the company's real books. */
export const ERP_IS_DEMO = (() => {
  try {
    const out = execFileSync('uv', ['run', 'python', '-c', 'from app.core.config import get_settings; print(get_settings().erp_is_demo)'], { cwd: API_DIR, encoding: 'utf8' });
    return out.trim().endsWith('True');
  } catch { return false; }
})();
export const NEEDS_DEMO = 'needs the demo ERPNext target (demo stock / demo orders); the website now uses the real books';
