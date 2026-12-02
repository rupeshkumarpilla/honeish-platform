'use client';
import { useFrame } from '@react-three/fiber';
import { useMemo } from 'react';
import * as THREE from 'three';

/** A falling ribbon of honey: tube along a curve, thinning as it falls, with flowing light bands and a soft coil
    where it lands. Pure shader animation — no simulation cost per frame. */
export function HoneyPour({ from = [0.15, 4.2, 0], to = [0, 1.05, 0], width = 0.07, color = '#e9a23b', still = false }: {
  from?: [number, number, number]; to?: [number, number, number]; width?: number; color?: string; still?: boolean;
}) {
  const { geometry, material } = useMemo(() => {
    const a = new THREE.Vector3(...from); const b = new THREE.Vector3(...to);
    const curve = new THREE.CatmullRomCurve3([a, a.clone().lerp(b, 0.35).add(new THREE.Vector3(-0.04, 0, 0.02)), a.clone().lerp(b, 0.7).add(new THREE.Vector3(0.02, 0, -0.01)), b]);
    const geometry = new THREE.TubeGeometry(curve, 96, width, 16, false);
    const material = new THREE.ShaderMaterial({
      transparent: true,
      uniforms: { uTime: { value: 0 }, uColor: { value: new THREE.Color(color) } },
      vertexShader: /* glsl */ `
        uniform float uTime; varying vec2 vUv; varying vec3 vN; varying vec3 vV;
        void main() {
          vUv = uv;
          float thin = mix(1.0, 0.35, smoothstep(0.0, 0.9, uv.x)) * (1.0 + 0.6 * smoothstep(0.93, 1.0, uv.x));
          vec3 p = position + normal * (thin - 1.0) * ${width.toFixed(3)};
          p.x += sin(uv.x * 9.0 - uTime * 1.6) * 0.012 * uv.x;
          vec4 mv = modelViewMatrix * vec4(p, 1.0);
          vN = normalize(normalMatrix * normal); vV = normalize(-mv.xyz);
          gl_Position = projectionMatrix * mv;
        }`,
      fragmentShader: /* glsl */ `
        uniform float uTime; uniform vec3 uColor; varying vec2 vUv; varying vec3 vN; varying vec3 vV;
        void main() {
          float fres = pow(1.0 - abs(dot(vN, vV)), 2.0);
          float band = 0.5 + 0.5 * sin(vUv.x * 40.0 - uTime * 6.0);
          vec3 col = mix(uColor * 0.55, uColor * 1.25, 1.0 - fres) + vec3(1.0, 0.9, 0.6) * pow(band, 8.0) * 0.35;
          float alpha = smoothstep(0.0, 0.04, vUv.x) * 0.95;
          gl_FragColor = vec4(col, alpha);
          #include <colorspace_fragment>
        }`,
    });
    return { geometry, material };
  }, [from, to, width, color]);
  useFrame((_, dt) => { if (!still) material.uniforms.uTime.value += dt; });
  return <mesh geometry={geometry} material={material} />;
}
