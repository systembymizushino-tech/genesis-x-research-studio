"use client";

import { CameraControls } from "@react-three/drei";
import { useFrame, useThree } from "@react-three/fiber";
import { useEffect, useRef } from "react";
import * as THREE from "three";

import { useHolo } from "./store";

/** Commands from the explore toolbar and keyboard to the camera. */
type Command = "in" | "out" | "reset" | "up" | "down" | "left" | "right";
const listeners = new Set<(c: Command) => void>();
export function cameraCommand(command: Command) {
  listeners.forEach((l) => l(command));
}

let captureRequest: ((url: string) => void) | null = null;
/** Resolves with a PNG of the next rendered frame (effects included). */
export function captureFrame() {
  return new Promise<string>((resolve) => {
    captureRequest = resolve;
  });
}


/**
 * Explore mode camera: drag to orbit, wheel or pinch to zoom, right-drag to pan, with smooth
 * fly-to on focus requests and an optional slow auto-orbit.
 */
export function ExploreControls({ stageRef, sceneRoot }: { stageRef: React.RefObject<THREE.Group | null>; sceneRoot: React.RefObject<THREE.Group | null> }) {
  const ref = useRef<CameraControls>(null);
  const home = useRef({ position: new THREE.Vector3(0, 0.8, 11.5), target: new THREE.Vector3(0, 0.2, 0) });
  const focus = useHolo((s) => s.focus);
  const autoRotate = useHolo((s) => s.autoRotate);
  const panelOpen = useHolo((s) => s.selected !== null);
  const { size } = useThree();
  const interacting = useRef(false);

  useEffect(() => {
    const controls = ref.current;
    if (!controls) return;
    controls.minDistance = 1.2;
    controls.maxDistance = 30;
    controls.smoothTime = 0.35;
    controls.draggingSmoothTime = 0.12;
    controls.dollyToCursor = true;
    // Centre the projection: orbit around the specimen, wherever the page layout put it, and
    // frame the whole hologram with room for the toolbar and title.
    const frame = (transition: boolean) => {
      const stage = stageRef.current;
      const root = sceneRoot.current;
      if (stage) {
        const center = stage.localToWorld(new THREE.Vector3(0, 0.2, 0));
        const scale = stage.scale.x;
        home.current = { target: center, position: center.clone().add(new THREE.Vector3(0, 0.9 * scale, 10.5 * scale)) };
      }
      const { position: hp, target: ht } = home.current;
      void controls.setLookAt(hp.x, hp.y, hp.z, ht.x, ht.y, ht.z, transition);
      if (root) {
        const box = new THREE.Box3().setFromObject(root);
        if (!box.isEmpty()) void controls.fitToBox(box, transition, { paddingTop: 0.9, paddingBottom: 1.1, paddingLeft: 0.6, paddingRight: 0.6 });
      }
    };
    frame(true);
    const start = () => (interacting.current = true);
    const end = () => (interacting.current = false);
    controls.addEventListener("controlstart", start);
    controls.addEventListener("controlend", end);
    const onCommand = (c: Command) => {
      if (c === "in") void controls.dolly(2, true);
      else if (c === "out") void controls.dolly(-2, true);
      else if (c === "reset") {
        void controls.setFocalOffset(0, 0, 0, true);
        frame(true);
      }
      else if (c === "left") void controls.rotate(-Math.PI / 8, 0, true);
      else if (c === "right") void controls.rotate(Math.PI / 8, 0, true);
      else if (c === "up") void controls.rotate(0, -Math.PI / 12, true);
      else if (c === "down") void controls.rotate(0, Math.PI / 12, true);
    };
    listeners.add(onCommand);
    return () => {
      listeners.delete(onCommand);
      controls.removeEventListener("controlstart", start);
      controls.removeEventListener("controlend", end);
    };
  }, [stageRef, sceneRoot]);

  useEffect(() => {
    const controls = ref.current;
    if (!controls || !focus) return;
    // Fly in so the object fills a comfortable part of the view.
    void controls.fitToSphere(new THREE.Sphere(new THREE.Vector3(...focus.position), focus.radius * 1.6), true);
  }, [focus]);

  useEffect(() => {
    const controls = ref.current;
    if (!controls) return;
    // Keep the focused object clear of the information panel: it sits on the right on wide
    // screens and at the bottom on phones.
    const r = (focus?.radius ?? 1) * 1.6;
    if (!panelOpen) void controls.setFocalOffset(0, 0, 0, true);
    else if (size.width >= 760) void controls.setFocalOffset(r * 0.8, 0, 0, true);
    else void controls.setFocalOffset(0, -r * 0.7, 0, true);
  }, [panelOpen, focus, size.width]);

  useFrame((_, dt) => {
    if (autoRotate && ref.current && !interacting.current) void ref.current.rotate(dt * 0.25, 0, false);
  });

  return <CameraControls ref={ref} makeDefault />;
}

/** Hands the next frame to captureFrame(); runs after the effect composer has drawn. */
export function Capture({ afterComposer }: { afterComposer: boolean }) {
  const { gl, scene, camera } = useThree();
  useFrame(
    () => {
      if (!captureRequest) return;
      if (!afterComposer) gl.render(scene, camera);
      const resolve = captureRequest;
      captureRequest = null;
      resolve(gl.domElement.toDataURL("image/png"));
    },
    afterComposer ? 2 : 0,
  );
  return null;
}
