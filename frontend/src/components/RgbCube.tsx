import { Html, OrbitControls } from '@react-three/drei'
import { Canvas } from '@react-three/fiber'
import { useMemo } from 'react'
import * as THREE from 'three'
import type { Cluster } from '../lib/api'

const VERTICES: [string, [number, number, number]][] = [
  ['preto', [0, 0, 0]], ['vermelho', [1, 0, 0]], ['verde', [0, 1, 0]], ['azul', [0, 0, 1]],
  ['ciano', [0, 1, 1]], ['magenta', [1, 0, 1]], ['amarelo', [1, 1, 0]], ['branco', [1, 1, 1]],
]

function cubeEdges(): Float32Array {
  const pts: number[] = []
  for (const [, a] of VERTICES)
    for (const [, b] of VERTICES) {
      const diff = a.reduce((n, v, i) => n + (v !== b[i] ? 1 : 0), 0)
      if (diff === 1 && a.join() < b.join()) pts.push(...a, ...b)
    }
  return new Float32Array(pts)
}

function Points({ pixels }: { pixels: number[][] }) {
  const geometry = useMemo(() => {
    const g = new THREE.BufferGeometry()
    const pos = new Float32Array(pixels.length * 3)
    const col = new Float32Array(pixels.length * 3)
    pixels.forEach((p, i) => {
      for (let k = 0; k < 3; k++) {
        pos[i * 3 + k] = p[k] / 255
        col[i * 3 + k] = p[k] / 255
      }
    })
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3))
    g.setAttribute('color', new THREE.BufferAttribute(col, 3))
    return g
  }, [pixels])
  return (
    <points geometry={geometry}>
      <pointsMaterial size={0.012} vertexColors transparent opacity={0.75} sizeAttenuation />
    </points>
  )
}

/** Cubo RGB interativo: pixels amostrados + centróides do K-means (tamanho ∝ proporção). */
export default function RgbCube({ pixels, clusters }: { pixels: number[][]; clusters: Cluster[] }) {
  const edges = useMemo(cubeEdges, [])
  return (
    <div style={{ height: 420, background: '#0b0b0b', borderRadius: 6 }} aria-label="Cubo RGB 3D: arraste para girar">
      <Canvas camera={{ position: [1.9, 1.5, 2.1], fov: 40 }}>
        <ambientLight intensity={0.8} />
        <directionalLight position={[3, 3, 3]} intensity={0.6} />
        <group position={[-0.5, -0.5, -0.5]}>
          <lineSegments>
            <bufferGeometry>
              <bufferAttribute attach="attributes-position" args={[edges, 3]} />
            </bufferGeometry>
            <lineBasicMaterial color="#555" />
          </lineSegments>
          <Points pixels={pixels} />
          {clusters.map((c) => (
            <mesh key={c.hex} position={c.rgb}>
              <sphereGeometry args={[0.025 + 0.11 * Math.sqrt(c.proportion), 24, 16]} />
              <meshStandardMaterial color={c.hex} />
            </mesh>
          ))}
          {VERTICES.map(([name, p]) => (
            <Html key={name} position={p} style={{ pointerEvents: 'none' }}>
              <span style={{ fontSize: 11, color: '#9c9c9c', whiteSpace: 'nowrap', marginLeft: 6 }}>{name}</span>
            </Html>
          ))}
        </group>
        <OrbitControls enablePan={false} />
      </Canvas>
    </div>
  )
}
