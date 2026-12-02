'use client';
import { ContactShadows, Environment, Lightformer } from '@react-three/drei';
import type { TierSettings } from '@/lib/quality';

/** Warm studio lighting built from procedural light panels (no external HDR files: works under a strict CSP). */
export function Stage({ tier, floorY = 0 }: { tier: TierSettings; floorY?: number }) {
  return (
    <>
      <ambientLight intensity={0.25} color="#ffe2b0" />
      <directionalLight position={[3, 6, 4]} intensity={2.2} color="#ffe6c0" castShadow={tier.shadows} shadow-mapSize={[1024, 1024]} />
      <pointLight position={[-3, 2, -2]} intensity={18} color="#e9a23b" distance={12} />
      <Environment resolution={tier.lod === 'lite' ? 64 : 256} frames={1}>
        <Lightformer form="rect" intensity={3} position={[0, 5, -6]} scale={[10, 4, 1]} color="#ffd9a0" />
        <Lightformer form="rect" intensity={2} position={[-6, 1, 0]} rotation-y={Math.PI / 2} scale={[8, 3, 1]} color="#e9a23b" />
        <Lightformer form="rect" intensity={1.2} position={[6, 2, 2]} rotation-y={-Math.PI / 2} scale={[6, 3, 1]} color="#fff2dc" />
        <Lightformer form="ring" intensity={2} position={[0, 6, 4]} scale={3} color="#f2c84b" />
      </Environment>
      {tier.shadows && <ContactShadows position={[0, floorY + 0.001, 0]} opacity={0.55} scale={14} blur={2.4} far={4} color="#1a1208" />}
    </>
  );
}
