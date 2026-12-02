import * as THREE from 'three';

/** Cheap "backlit honey" shader for balanced/light tiers: fresnel rim, warm core glow, slow caustic shimmer. */
export function honeyGlowMaterial(color = '#e9a23b'): THREE.ShaderMaterial {
  return new THREE.ShaderMaterial({
    uniforms: { uTime: { value: 0 }, uColor: { value: new THREE.Color(color) }, uDeep: { value: new THREE.Color('#6b3a12') } },
    transparent: true,
    vertexShader: /* glsl */ `
      varying vec3 vN; varying vec3 vV; varying vec3 vP;
      void main() {
        vec4 wp = modelMatrix * vec4(position, 1.0);
        vP = position; vN = normalize(normalMatrix * normal);
        vec4 mv = viewMatrix * wp; vV = normalize(-mv.xyz);
        gl_Position = projectionMatrix * mv;
      }`,
    fragmentShader: /* glsl */ `
      uniform float uTime; uniform vec3 uColor; uniform vec3 uDeep;
      varying vec3 vN; varying vec3 vV; varying vec3 vP;
      float hash(vec2 p){ return fract(sin(dot(p, vec2(127.1,311.7))) * 43758.5453); }
      float noise(vec2 p){ vec2 i=floor(p), f=fract(p); f=f*f*(3.0-2.0*f);
        return mix(mix(hash(i),hash(i+vec2(1,0)),f.x), mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x), f.y); }
      void main() {
        float fres = pow(1.0 - max(dot(normalize(vN), normalize(vV)), 0.0), 2.2);
        float c = noise(vP.xy * 22.0 + vec2(uTime * 0.12, uTime * 0.2)) * noise(vP.yz * 18.0 - uTime * 0.1);
        vec3 col = mix(uDeep, uColor, 0.55 + 0.45 * (1.0 - fres));
        col += vec3(1.0, 0.85, 0.45) * smoothstep(0.35, 0.9, c) * 0.35;
        col += uColor * fres * 0.6;
        gl_FragColor = vec4(col, 0.88 + fres * 0.1);
        #include <colorspace_fragment>
      }`,
  });
}

export function honeyPhysical(color = '#e9a23b'): THREE.MeshPhysicalMaterial {
  return new THREE.MeshPhysicalMaterial({
    color: new THREE.Color(color).lerp(new THREE.Color('#ffd27a'), 0.25), roughness: 0.1, transmission: 0.55, thickness: 0.4,
    ior: 1.49, attenuationColor: new THREE.Color('#d9862a'), attenuationDistance: 1.2, clearcoat: 0.6, clearcoatRoughness: 0.05,
    emissive: new THREE.Color(color), emissiveIntensity: 0.35,
  });
}

export function glassMaterial(highQuality: boolean): THREE.Material {
  // Clear glass over a dark ground reads best as a thin, reflective shell rather than full transmission (which turns
  // the empty headspace black). High quality adds clearcoat sheen and iridescence-free specular detail.
  return new THREE.MeshPhysicalMaterial({ color: '#fff8ea', roughness: 0.04, transparent: true, opacity: highQuality ? 0.18 : 0.22,
    clearcoat: 1, clearcoatRoughness: 0.03, specularIntensity: 1, envMapIntensity: highQuality ? 1.6 : 1.2, depthWrite: false, side: THREE.DoubleSide });
}

/** Proposed flavour tones (placeholders until approved). Label tint + a subtle honey hue shift. */
export const FLAVOUR_TONES: Record<string, { label: string; honey: string }> = {
  'original-honey': { label: '#c99536', honey: '#e9a23b' },
  'ginger-honey': { label: '#b96b43', honey: '#d98a2e' },
  'lemon-honey': { label: '#d3b84f', honey: '#f0b845' },
  'cinnamon-honey': { label: '#965c47', honey: '#c97a2a' },
  'cardamom-honey': { label: '#7e8a5a', honey: '#dda03a' },
};
