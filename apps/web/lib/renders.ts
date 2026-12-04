/** Cache-busting for pre-rendered images in /public/renders. The version is a short hash of every render's size and
 *  modification time, computed by next.config at server start / build (NEXT_PUBLIC_RENDER_VERSION). Re-rendered images
 *  keep their file names, so without it browsers (and the 7-day production cache) keep showing the old pictures. */
const V = process.env.NEXT_PUBLIC_RENDER_VERSION ?? '';
/** Sub-path the site is served from (GitHub Pages project site), '' locally. */
export const BASE = process.env.NEXT_PUBLIC_BASE_PATH ?? '';
export const asset = (path: string) => `${BASE}${path}`;
export const rv = (path: string) => (V ? `${BASE}${path}?v=${V}` : `${BASE}${path}`);
