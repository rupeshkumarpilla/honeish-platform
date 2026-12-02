'use client';
import { useGLTF } from '@react-three/drei';
import { useFrame, type ThreeElements } from '@react-three/fiber';
import { useMemo, useRef } from 'react';
import * as THREE from 'three';
import type { TierSettings } from '@/lib/quality';
import { FLAVOUR_TONES, glassMaterial, honeyGlowMaterial, honeyPhysical } from './materials';

export type ModelKey = 'jar' | 'stick-tube' | 'portion-box' | 'bee' | 'dipper';
export const modelUrl = (key: ModelKey, lod: 'hero' | 'lite') => `/models/${key}${lod === 'lite' ? '-lite' : ''}.glb`;

/** Relative display scale for jar sizes. Illustrative only (concept), not packaging dimensions. */
export const SIZE_SCALE: Record<string, number> = { '250 g': 0.8, '500 g': 1, '1 L': 1.26 };

type Props = { model: ModelKey; flavour?: string; tier: TierSettings; scale?: number; lidOff?: boolean } & Omit<ThreeElements['group'], 'scale'>;

export function ProductModel({ model, flavour = 'original-honey', tier, scale = 1, lidOff = false, ...group }: Props) {
  const { scene } = useGLTF(modelUrl(model, tier.lod), false, true);
  const glow = useRef<THREE.ShaderMaterial[]>([]);
  const clone = useMemo(() => {
    const tone = FLAVOUR_TONES[flavour] ?? FLAVOUR_TONES['original-honey'];
    const root = scene.clone(true);
    glow.current = [];
    root.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (!mesh.isMesh) return;
      mesh.castShadow = tier.shadows;
      mesh.receiveShadow = tier.shadows;
      const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
      const next = mats.map((m) => {
        const name = (m as THREE.Material).name;
        if (name === 'Honey') {
          if (tier.transmission) return honeyPhysical(tone.honey);
          const g = honeyGlowMaterial(tone.honey);
          glow.current.push(g);
          return g;
        }
        if (name === 'Glass') return glassMaterial(tier.transmission);
        if (name === 'Label') {
          const l = (m as THREE.MeshStandardMaterial).clone();
          l.color = new THREE.Color(tone.label);
          return l;
        }
        return m;
      });
      mesh.material = next.length === 1 ? next[0] : next;
      if (o.name === 'Jar_Glass' || o.name === 'Jar_Honey') mesh.renderOrder = o.name === 'Jar_Glass' ? 2 : 1;
    });
    if (lidOff) { // lid resting against the jar, so honey can be poured in
      const lid = root.getObjectByName('Jar_Lid');
      if (lid) { lid.position.set(0.075, 0.009, 0.045); lid.rotation.set(0, 0.4, 0); }
    }
    return root;
  }, [scene, flavour, tier.transmission, tier.shadows, lidOff]);
  useFrame((_, dt) => { for (const g of glow.current) g.uniforms.uTime.value += dt; });
  // Models are authored in metres (~0.12 m tall); scale ×10 so scenes work in decimetre-ish units.
  return <group {...group} scale={scale * 10}><primitive object={clone} /></group>;
}

export function preloadModels(lod: 'hero' | 'lite') {
  for (const k of ['jar', 'stick-tube', 'portion-box', 'bee'] as ModelKey[]) useGLTF.preload(modelUrl(k, lod), false, true);
}
