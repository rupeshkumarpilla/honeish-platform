'use client';
import { OrbitControls } from '@react-three/drei';
import { Canvas, useThree } from '@react-three/fiber';
import { Suspense, useEffect, useLayoutEffect, useRef, type ReactNode } from 'react';
import * as THREE from 'three';
import type { OrbitControls as OrbitImpl } from 'three-stdlib';
import type { TierSettings } from '@/lib/quality';
import { ProductModel, type ModelKey } from './ProductModel';
import { Stage } from './Stage';

/** Frames the camera on the loaded model (bounding sphere), then hands control to OrbitControls. */
function Fit({ children, controls }: { children: ReactNode; controls: React.RefObject<OrbitImpl | null> }) {
  const group = useRef<THREE.Group>(null);
  const { camera, invalidate } = useThree();
  useLayoutEffect(() => {
    if (!group.current) return;
    const sphere = new THREE.Box3().setFromObject(group.current).getBoundingSphere(new THREE.Sphere());
    const cam = camera as THREE.PerspectiveCamera;
    const dist = (sphere.radius * 1.35) / Math.sin(THREE.MathUtils.degToRad(cam.fov / 2));
    const dir = new THREE.Vector3(0.5, 0.32, 0.8).normalize();
    cam.position.copy(sphere.center).addScaledVector(dir, dist);
    cam.near = dist / 100; cam.far = dist * 10; cam.updateProjectionMatrix();
    if (controls.current) { controls.current.target.copy(sphere.center); controls.current.minDistance = dist * 0.5; controls.current.maxDistance = dist * 2; controls.current.update(); }
    invalidate();
    // controls may mount after this effect; re-apply the target once they exist
    const id = requestAnimationFrame(() => { if (controls.current) { controls.current.target.copy(sphere.center); controls.current.update(); invalidate(); } });
    return () => cancelAnimationFrame(id);
  }, [camera, controls, invalidate]);
  return <group ref={group}>{children}</group>;
}

export default function ViewerScene({ model, flavour, scale, tier, still, label, onInteract, rotateBy }: {
  model: ModelKey; flavour: string; scale: number; tier: TierSettings; still: boolean; label: string; onInteract: () => void; rotateBy: number;
}) {
  const controls = useRef<OrbitImpl>(null);
  useEffect(() => {
    const c = controls.current; if (!c || !rotateBy) return;
    const az = c.getAzimuthalAngle() + rotateBy;
    const r = c.object.position.clone().sub(c.target); const len = Math.hypot(r.x, r.z);
    c.object.position.set(c.target.x + Math.sin(az) * len, c.object.position.y, c.target.z + Math.cos(az) * len);
    c.update();
  }, [rotateBy]);
  return (
    <Canvas aria-label={label} role="img" dpr={tier.dpr} shadows={tier.shadows} camera={{ fov: 30, position: [2.4, 1.6, 4.2] }}
      gl={{ antialias: tier.antialias, alpha: true }} frameloop={still ? 'demand' : 'always'}
      onCreated={(st) => { st.gl.toneMapping = THREE.ACESFilmicToneMapping; }}>
      <Suspense fallback={null}>
        <Stage tier={tier} />
        <Fit controls={controls}><ProductModel model={model} flavour={flavour} tier={tier} scale={scale} /></Fit>
      </Suspense>
      <OrbitControls ref={controls} makeDefault enablePan={false} minPolarAngle={0.3}
        maxPolarAngle={Math.PI / 2 - 0.05} autoRotate={!still} autoRotateSpeed={0.6} enableDamping onStart={onInteract} />
    </Canvas>
  );
}
