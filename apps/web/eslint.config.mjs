import next from 'eslint-config-next';

const config = [
  ...next,
  { ignores: ['.next/**', '.next-pages/**', 'node_modules/**', 'public/**', 'playwright-report/**', 'test-results/**'] },
  {
    // three.js scene graphs are mutable by design: objects and uniforms are updated inside useFrame.
    files: ['components/three/**'],
    rules: { 'react-hooks/immutability': 'off', 'react-hooks/refs': 'off' },
  },
  // Plain <img> is deliberate: images are pre-optimised WEBP renders and the app runs with images.unoptimized.
  { rules: { '@next/next/no-img-element': 'off' } },
];
export default config;
