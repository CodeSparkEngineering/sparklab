"use client";
import { Suspense, useEffect, useState } from "react";
import { Canvas } from "@react-three/fiber";
import { OrbitControls, Environment, Grid, Center, Bounds } from "@react-three/drei";
import { STLLoader } from "three/examples/jsm/loaders/STLLoader.js";
import * as THREE from "three";
import { Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";

function StlMesh({ url, color }: { url: string; color: string }) {
  const [geometry, setGeometry] = useState<THREE.BufferGeometry | null>(null);

  useEffect(() => {
    if (!url) return;
    const loader = new STLLoader();
    let cancelled = false;
    loader.load(
      url,
      (geom) => {
        if (cancelled) return;
        geom.computeVertexNormals();
        geom.center();
        setGeometry(geom);
      },
      undefined,
      (err) => console.error("STL load error", err),
    );
    return () => {
      cancelled = true;
    };
  }, [url]);

  if (!geometry) return null;

  return (
    <Center>
      <mesh geometry={geometry} castShadow receiveShadow>
        <meshStandardMaterial
          color={color}
          metalness={0.15}
          roughness={0.45}
          flatShading={false}
        />
      </mesh>
    </Center>
  );
}

export function StlViewer({
  url,
  color = "#8b5cf6",
  height = 320,
  className,
  showGrid = true,
}: {
  url: string | null;
  color?: string;
  height?: number;
  className?: string;
  showGrid?: boolean;
}) {
  if (!url) {
    return (
      <div
        className={cn(
          "flex items-center justify-center rounded-2xl border-2 border-dashed border-zinc-200 bg-zinc-50/50 text-zinc-400 dark:border-zinc-800 dark:bg-zinc-900/50",
          className,
        )}
        style={{ height }}
      >
        <div className="text-center">
          <div className="text-4xl mb-2 opacity-40">📐</div>
          <div className="text-sm">Sem modelo carregado</div>
        </div>
      </div>
    );
  }

  return (
    <div
      className={cn(
        "rounded-2xl overflow-hidden border border-zinc-200 bg-gradient-to-br from-zinc-50 to-orange-50/30 dark:border-zinc-800 dark:from-zinc-900 dark:to-orange-950/20",
        className,
      )}
      style={{ height }}
    >
      <Canvas
        shadows
        camera={{ position: [80, 80, 80], fov: 45 }}
        gl={{ antialias: true, preserveDrawingBuffer: false }}
      >
        <ambientLight intensity={0.5} />
        <directionalLight
          position={[50, 80, 50]}
          intensity={1.2}
          castShadow
          shadow-mapSize-width={1024}
          shadow-mapSize-height={1024}
        />
        <directionalLight position={[-50, 30, -50]} intensity={0.4} color="#d946ef" />

        <Suspense fallback={null}>
          <Bounds fit clip observe margin={1.4}>
            <StlMesh url={url} color={color} />
          </Bounds>
          <Environment preset="city" />
        </Suspense>

        {showGrid && (
          <Grid
            args={[400, 400]}
            cellSize={10}
            cellThickness={0.5}
            cellColor="#a78bfa"
            sectionSize={50}
            sectionThickness={1}
            sectionColor="#8b5cf6"
            fadeDistance={300}
            fadeStrength={1}
            position={[0, -30, 0]}
            infiniteGrid
          />
        )}

        <OrbitControls
          makeDefault
          enableDamping
          dampingFactor={0.08}
          minDistance={20}
          maxDistance={500}
        />
      </Canvas>
    </div>
  );
}

export function StlViewerLoading({ height = 320 }: { height?: number }) {
  return (
    <div
      className="flex items-center justify-center rounded-2xl bg-zinc-100 dark:bg-zinc-900"
      style={{ height }}
    >
      <Loader2 className="h-8 w-8 animate-spin text-orange-500" />
    </div>
  );
}
