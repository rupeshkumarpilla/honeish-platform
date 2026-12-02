'use client';
import { useEffect, useRef } from 'react';
import { prefersReducedMotion } from '@/lib/quality';

/** Lightweight full-bleed WebGL backdrop: slow light moving through honey (single fragment shader, no three.js). */
export function StoryScene({ label }: { label: string }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const c = canvas.current; const gl = c?.getContext('webgl', { antialias: false, alpha: false });
    if (!c || !gl) return;
    const vs = 'attribute vec2 p;void main(){gl_Position=vec4(p,0.,1.);}';
    const fs = `precision mediump float;uniform vec2 r;uniform float t;
      float h(vec2 p){return fract(sin(dot(p,vec2(41.3,289.1)))*43758.5);}
      float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}
      float fbm(vec2 p){float v=0.,a=.5;for(int i=0;i<5;i++){v+=a*n(p);p*=2.03;a*=.5;}return v;}
      void main(){vec2 uv=gl_FragCoord.xy/r;vec2 q=uv*vec2(r.x/r.y,1.)*2.2;
        float f=fbm(q+vec2(t*.03,-t*.05)+fbm(q*1.7-t*.02));
        vec3 deep=vec3(.102,.071,.031),amber=vec3(.914,.635,.231),pollen=vec3(.949,.784,.294);
        vec3 col=mix(deep,amber*.55,smoothstep(.35,.9,f));col+=pollen*pow(smoothstep(.62,.95,f),3.)*.45;
        col*=mix(.55,1.,smoothstep(0.,.9,uv.y));gl_FragColor=vec4(col,1.);}`;
    const sh = (type: number, src: string) => { const s = gl.createShader(type)!; gl.shaderSource(s, src); gl.compileShader(s); return s; };
    const prog = gl.createProgram()!; gl.attachShader(prog, sh(gl.VERTEX_SHADER, vs)); gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, fs)); gl.linkProgram(prog); gl.useProgram(prog);
    const buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    const loc = gl.getAttribLocation(prog, 'p'); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
    const ur = gl.getUniformLocation(prog, 'r'); const ut = gl.getUniformLocation(prog, 't');
    let raf = 0; let visible = true; const still = prefersReducedMotion(); const start = performance.now();
    const draw = () => {
      const s = Math.min(devicePixelRatio, 1.25) * 0.6; const w = Math.floor(c.clientWidth * s); const hgt = Math.floor(c.clientHeight * s);
      if (c.width !== w || c.height !== hgt) { c.width = w; c.height = hgt; gl.viewport(0, 0, w, hgt); }
      gl.uniform2f(ur, w, hgt); gl.uniform1f(ut, still ? 40 : (performance.now() - start) / 1000); gl.drawArrays(gl.TRIANGLES, 0, 3);
      if (!still && visible) raf = requestAnimationFrame(draw);
    };
    const io = new IntersectionObserver(([e]) => { visible = e.isIntersecting; if (visible && !still) { cancelAnimationFrame(raf); raf = requestAnimationFrame(draw); } });
    io.observe(c); draw();
    return () => { cancelAnimationFrame(raf); io.disconnect(); };
  }, []);
  return <canvas ref={canvas} aria-hidden="true" data-label={label} style={{ position: 'absolute', inset: 0, width: '100%', height: '100%' }} />;
}
