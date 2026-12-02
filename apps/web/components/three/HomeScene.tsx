'use client';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { AdaptiveDpr, PerformanceMonitor } from '@react-three/drei';
import { Suspense, useRef, useState, type RefObject } from 'react';
import * as THREE from 'three';
import type { TierSettings } from '@/lib/quality';
import { Bees } from './Bees';
import { HoneyPour } from './HoneyPour';
import { ProductModel, type ModelKey } from './ProductModel';
import { Stage } from './Stage';

type V3 = [number, number, number];
type Key = { p: V3; r?: number; s: number };
const FLAVOURS = ['original-honey', 'ginger-honey', 'lemon-honey', 'cinnamon-honey', 'cardamom-honey'];
const hide = (p: V3 = [0, -3, 0]): Key => ({ p, s: 0 });

// One keyframe per chapter: hero, light, flavours, formats, trace, trade.
const TRACKS: { id: string; model: ModelKey; flavour?: string; keys: Key[] }[] = [
  { id: 'hero', model: 'jar', keys: [{ p: [-1.25, 0, 0], s: 1.25 }, { p: [1.1, 0, 0.8], r: 1.2, s: 1.4 }, hide([0, 0, 0]), { p: [-0.9, 0, 0], r: 0.4, s: 0.85 }, hide([-3, 0, 0]), hide()] },
  ...FLAVOURS.map((f, i) => ({ id: f, model: 'jar' as ModelKey, flavour: f, keys: [hide([0, 0, -2]), hide([0, 0, -2]),
    { p: [(i - 2) * 0.95 - 1.5, 0, -Math.abs(i - 2) * 0.55] as V3, r: (i - 2) * -0.25, s: 0.8 }, hide([(i - 2) * 2, 0, -3] as V3), hide(), { p: [(i - 2) * 1.1 + 1.4, 0, -2.4 - (i % 2) * 0.8] as V3, s: 0.8 }] as Key[] })),
  { id: 'tube', model: 'stick-tube', flavour: 'ginger-honey', keys: [hide([3, 0, -2]), hide([3, 0, -2]), hide([3, 0, -2]), { p: [0.55, 0, 0], r: 0.6, s: 0.9 }, hide([-2, 0, 1]), { p: [-1.2, 0, -1.4], s: 0.9 }] },
  { id: 'box', model: 'portion-box', flavour: 'lemon-honey', keys: [hide([3, 0, -2]), hide([3, 0, -2]), hide([3, 0, -2]), { p: [2.1, 0, 0.1], r: -0.5, s: 0.85 }, { p: [-1.3, 0, -0.2], r: -0.45, s: 1.0 }, { p: [3.6, 0, -1.4], s: 0.9 }] },
];
const CAMERA: { pos: V3; look: V3 }[] = [
  { pos: [0, 1.5, 6.4], look: [0.15, 0.75, 0] }, { pos: [0.3, 1.1, 3.6], look: [1.1, 0.75, 0.8] },
  { pos: [0, 1.7, 7.2], look: [0, 0.6, -0.6] }, { pos: [0, 1.6, 6.4], look: [0.4, 0.65, 0] },
  { pos: [0.7, 2.5, 5.4], look: [-0.5, 0.45, 0] }, { pos: [0, 3.4, 8.5], look: [0, 0.4, -1.4] },
];

const ease = (t: number) => t * t * (3 - 2 * t);
const lerp3 = (a: V3, b: V3, t: number): V3 => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];

function Rig({ progress, still }: { progress: RefObject<number>; still: boolean }) {
  const { camera, size } = useThree();
  const look = useRef(new THREE.Vector3());
  useFrame((_, dt) => {
    const p = Math.min(Math.max(progress.current ?? 0, 0), CAMERA.length - 1);
    const i = Math.floor(p); const t = ease(p - i); const j = Math.min(i + 1, CAMERA.length - 1);
    const narrow = size.width / size.height < 0.85;
    const pos = lerp3(CAMERA[i].pos, CAMERA[j].pos, t);
    const target = lerp3(CAMERA[i].look, CAMERA[j].look, t);
    if (narrow) { pos[2] += 3.2; pos[1] += 0.2; pos[0] *= 0.25; target[0] *= 0.25; target[1] -= 0.9; }
    const k = still ? 1 : 1 - Math.exp(-dt * 4);
    camera.position.lerp(new THREE.Vector3(...pos), k);
    look.current.lerp(new THREE.Vector3(...target), k);
    camera.lookAt(look.current);
  });
  return null;
}

function Track({ track, progress, tier, still }: { track: (typeof TRACKS)[number]; progress: RefObject<number>; tier: TierSettings; still: boolean }) {
  const ref = useRef<THREE.Group>(null);
  const { size } = useThree();
  const squeeze = size.width / size.height < 0.85 ? 0.3 : 1;
  const spin = useRef(0);
  useFrame((_, dt) => {
    const g = ref.current; if (!g) return;
    const p = Math.min(Math.max(progress.current ?? 0, 0), track.keys.length - 1);
    const i = Math.floor(p); const t = ease(p - i); const a = track.keys[i]; const b = track.keys[Math.min(i + 1, track.keys.length - 1)];
    const k = still ? 1 : 1 - Math.exp(-dt * 5);
    const tp = lerp3(a.p, b.p, t); tp[0] *= squeeze;
    g.position.lerp(new THREE.Vector3(...tp), k);
    const s = a.s + (b.s - a.s) * t;
    g.scale.setScalar(g.scale.x + (s - g.scale.x) * k);
    g.visible = g.scale.x > 0.02;
    if (!still) spin.current += dt * 0.15;
    g.rotation.y = (a.r ?? 0) + ((b.r ?? 0) - (a.r ?? 0)) * t + (track.id === 'hero' ? spin.current : 0);
  });
  return <group ref={ref} scale={0}><ProductModel model={track.model} flavour={track.flavour} tier={tier} lidOff={track.id === 'hero'} /></group>;
}

function PourAndBees({ progress, tier, still }: { progress: RefObject<number>; tier: TierSettings; still: boolean }) {
  const ref = useRef<THREE.Group>(null);
  const { size } = useThree();
  const x = size.width / size.height < 0.85 ? -1.25 * 0.3 : -1.25;
  useFrame(() => {
    const p = progress.current ?? 0;
    if (ref.current) { const v = Math.max(0, 1 - p * 1.6); ref.current.visible = v > 0.02; ref.current.scale.setScalar(Math.max(v, 0.001)); }
  });
  return (
    <group ref={ref} position={[x, 0, 0]}>
      <HoneyPour from={[0.1, 5, 0]} to={[0, 1.08, 0]} width={0.055} still={still} />
      <Bees count={tier.bees} center={[0, 1.4, 0]} radius={1.5} lod={tier.lod} still={still} />
    </group>
  );
}

export default function HomeScene({ progress, tier, still, active, label }: { progress: RefObject<number>; tier: TierSettings; still: boolean; active: boolean; label: string }) {
  const [dpr, setDpr] = useState<number>(tier.dpr[1]);
  return (
    <Canvas aria-label={label} role="img" frameloop={active ? 'always' : 'never'} dpr={[tier.dpr[0], dpr]} shadows={tier.shadows}
      gl={{ antialias: tier.antialias, powerPreference: 'high-performance', alpha: false }} camera={{ fov: 32, position: [0, 1.5, 6.2] }}
      onCreated={({ gl, scene }) => { gl.toneMapping = THREE.ACESFilmicToneMapping; gl.toneMappingExposure = 1.05; scene.background = new THREE.Color('#1a1208'); scene.fog = new THREE.Fog('#1a1208', 9, 18); }}>
      <PerformanceMonitor onDecline={() => setDpr((d) => Math.max(tier.dpr[0], d - 0.25))} onIncline={() => setDpr((d) => Math.min(tier.dpr[1], d + 0.25))} />
      <AdaptiveDpr pixelated={false} />
      <Suspense fallback={null}>
        <Stage tier={tier} />
        {TRACKS.map((t) => <Track key={t.id} track={t} progress={progress} tier={tier} still={still} />)}
        <PourAndBees progress={progress} tier={tier} still={still} />
      </Suspense>
      <Rig progress={progress} still={still} />
    </Canvas>
  );
}
