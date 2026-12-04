/** Cache-busting for pre-rendered images in /public/renders. The version is a short hash of every render's size and
 *  modification time, computed by next.config at server start / build (NEXT_PUBLIC_RENDER_VERSION). Re-rendered images
 *  keep their file names, so without it browsers (and the 7-day production cache) keep showing the old pictures. */
const V = process.env.NEXT_PUBLIC_RENDER_VERSION ?? '';
export const rv = (path: string) => (V ? `${path}?v=${V}` : path);
