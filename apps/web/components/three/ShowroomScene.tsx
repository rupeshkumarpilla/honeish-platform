'use client';
import { AdaptiveDpr, CameraControls, Detailed, MeshReflectorMaterial, PerformanceMonitor } from '@react-three/drei';
import { Canvas } from '@react-three/fiber';
import { Suspense, useEffect, useRef } from 'react';
import * as THREE from 'three';
import type CameraControlsImpl from 'camera-controls';
import type { TierSettings } from '@/lib/quality';
import { Bees } from './Bees';
import { ProductModel, SIZE_SCALE, type ModelKey } from './ProductModel';
import { Stage } from './Stage';

export type Piece = { slug: string; name: string; model: ModelKey; flavour: string; size: string | null };

/** Pieces stand on pedestals around a circular gallery; selecting one flies the camera to it. */
export function layout(n: number, i: number): { pos: [number, number, number]; angle: number } {
  const angle = (i / n) * Math.PI * 2;
  const r = 7.5;
  return { pos: [Math.sin(angle) * r, 0, Math.cos(angle) * r], angle };
}

function Pedestal({ piece, i, n, tier, selected, onSelect }: { piece: Piece; i: number; n: number; tier: TierSettings; selected: boolean; onSelect: () => void }) {
  const { pos, angle } = layout(n, i);
  return (
    <group position={pos} rotation-y={angle + Math.PI}>
      <mesh position={[0, 0.35, 0]} receiveShadow castShadow onClick={(e) => { e.stopPropagation(); onSelect(); }}>
        <cylinderGeometry args={[0.62, 0.7, 0.7, tier.lod === 'lite' ? 16 : 48]} />
        <meshStandardMaterial color={selected ? '#3a2710' : '#241809'} roughness={0.5} metalness={0.2} emissive={selected ? '#6b3a12' : '#000'} emissiveIntensity={0.4} />
      </mesh>
      <group position={[0, 0.7, 0]} onClick={(e) => { e.stopPropagation(); onSelect(); }}>
        <Detailed distances={[0, 9]}>
          <ProductModel model={piece.model} flavour={piece.flavour} tier={{ ...tier, transmission: tier.transmission && selected }} scale={(SIZE_SCALE[piece.size ?? ''] ?? 1) * 0.9} />
          <ProductModel model={piece.model} flavour={piece.flavour} tier={{ ...tier, lod: 'lite', transmission: false }} scale={(SIZE_SCALE[piece.size ?? ''] ?? 1) * 0.9} />
        </Detailed>
      </group>
    </group>
  );
}

function Rig({ controls, n, selected, still }: { controls: React.RefObject<CameraControlsImpl | null>; n: number; selected: number; still: boolean }) {
  useEffect(() => {
    const c = controls.current; if (!c) return;
    const { pos, angle } = layout(n, selected);
    const dir = new THREE.Vector3(Math.sin(angle), 0, Math.cos(angle));
    const eye = new THREE.Vector3(...pos).sub(dir.clone().multiplyScalar(3.4)).add(new THREE.Vector3(0, 1.7, 0));
    c.setLookAt(eye.x, eye.y, eye.z, pos[0], 1.2, pos[2], !still);
  }, [controls, n, selected, still]);
  return null;
}

export default function ShowroomScene({ pieces, selected, onSelect, tier, still, label, onDegrade }: { pieces: Piece[]; selected: number; onSelect: (i: number) => void; tier: TierSettings; still: boolean; label: string; onDegrade?: () => void }) {
  const cc = useRef<CameraControlsImpl>(null);
  return (
    <Canvas aria-label={label} role="img" dpr={tier.dpr} shadows={tier.shadows} camera={{ fov: 45, position: [0, 2.2, 0.1] }}
      gl={{ antialias: tier.antialias }} onCreated={({ gl, scene }) => { gl.toneMapping = THREE.ACESFilmicToneMapping; scene.background = new THREE.Color('#140d05'); scene.fog = new THREE.Fog('#140d05', 8, 22); }}>
      <PerformanceMonitor flipflops={2} onFallback={() => onDegrade?.()} />
      <AdaptiveDpr pixelated={false} />
      <CameraControls ref={cc} minDistance={1.5} maxDistance={10} maxPolarAngle={Math.PI / 2 - 0.08} />
      <Rig controls={cc} n={pieces.length} selected={selected} still={still} />
      <Suspense fallback={null}>
        <Stage tier={tier} />
        <mesh rotation-x={-Math.PI / 2} receiveShadow>
          <circleGeometry args={[14, 64]} />
          {tier.reflections
            ? <MeshReflectorMaterial resolution={256} mirror={0.4} blur={[300, 80]} mixBlur={1} mixStrength={2.2} roughness={0.85} color="#1d1308" metalness={0.3} />
            : <meshStandardMaterial color="#1d1308" roughness={0.8} />}
        </mesh>
        <mesh position={[0, 5.5, 0]} rotation-x={Math.PI / 2}>
          <torusGeometry args={[6, 0.06, 8, 6]} />
          <meshStandardMaterial color="#e9a23b" emissive="#e9a23b" emissiveIntensity={1.6} />
        </mesh>
        {pieces.map((p, i) => <Pedestal key={p.slug} piece={p} i={i} n={pieces.length} tier={tier} selected={i === selected} onSelect={() => onSelect(i)} />)}
        <Bees count={Math.max(1, tier.bees - 2)} center={[0, 3, 0]} radius={4} lod={tier.lod} still={still} />
      </Suspense>
    </Canvas>
  );
}
