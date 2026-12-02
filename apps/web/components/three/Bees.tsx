'use client';
import { useGLTF } from '@react-three/drei';
import { useFrame } from '@react-three/fiber';
import { useMemo, useRef } from 'react';
import * as THREE from 'three';
import { modelUrl } from './ProductModel';

/** A few bees on gentle Lissajous orbits around a point, wings flapping. Static when motion is reduced. */
export function Bees({ count, center = [0, 1.2, 0], radius = 1.6, lod, still = false }: { count: number; center?: [number, number, number]; radius?: number; lod: 'hero' | 'lite'; still?: boolean }) {
  const { scene } = useGLTF(modelUrl('bee', lod), false, true);
  const bees = useMemo(() => Array.from({ length: count }, (_, i) => {
    const b = scene.clone(true);
    return { obj: b, wingL: b.getObjectByName('Bee_WingL'), wingR: b.getObjectByName('Bee_WingR'), phase: i * 1.7, speed: 0.35 + (i % 3) * 0.08, tilt: (i % 2 ? 1 : -1) * (0.25 + i * 0.05) };
  }), [scene, count]);
  const group = useRef<THREE.Group>(null);
  const prev = useMemo(() => new THREE.Vector3(), []);
  useFrame(({ clock }) => {
    const t = still ? 2 : clock.elapsedTime;
    for (const b of bees) {
      const a = t * b.speed + b.phase;
      const p = new THREE.Vector3(Math.cos(a) * radius, Math.sin(a * 2.1) * 0.35 + Math.sin(a * 0.7) * b.tilt, Math.sin(a) * radius * 0.7);
      prev.copy(b.obj.position);
      b.obj.position.copy(p);
      const ahead = new THREE.Vector3(Math.cos(a + 0.05) * radius, p.y, Math.sin(a + 0.05) * radius * 0.7);
      b.obj.lookAt(ahead.add(group.current?.position ?? new THREE.Vector3()));
      b.obj.rotateY(-Math.PI / 2);
      const flap = still ? 0.3 : Math.sin(t * 60 + b.phase) * 0.7;
      if (b.wingL) b.wingL.rotation.x = 0.2 + flap;
      if (b.wingR) b.wingR.rotation.x = -0.2 - flap;
    }
  });
  return (
    <group ref={group} position={center}>
      {bees.map((b, i) => <primitive key={i} object={b.obj} scale={9} />)}
    </group>
  );
}
