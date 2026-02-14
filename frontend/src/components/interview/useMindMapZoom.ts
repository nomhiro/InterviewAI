"use client";

import { useState, useRef, useEffect, useCallback } from "react";

interface ViewBox {
  x: number;
  y: number;
  width: number;
  height: number;
}

const DEFAULT_WIDTH = 800;
const DEFAULT_HEIGHT = 600;
const INITIAL_VIEWBOX: ViewBox = { x: 0, y: 0, width: DEFAULT_WIDTH, height: DEFAULT_HEIGHT };

const MIN_ZOOM = 0.5;
const MAX_ZOOM = 3.0;
const WHEEL_ZOOM_FACTOR = 0.001;
const BUTTON_ZOOM_STEP = 0.3;
const SMOOTH_DURATION = 200;

export function useMindMapZoom(svgRef: React.RefObject<SVGSVGElement | null>) {
  const [viewBox, setViewBox] = useState<ViewBox>(INITIAL_VIEWBOX);
  const [isPanning, setIsPanning] = useState(false);

  // Refs to avoid stale closures in event listeners
  const viewBoxRef = useRef(viewBox);
  useEffect(() => {
    viewBoxRef.current = viewBox;
  }, [viewBox]);

  const panStartRef = useRef({ x: 0, y: 0 });
  const viewBoxStartRef = useRef<ViewBox>(INITIAL_VIEWBOX);
  const animFrameRef = useRef<number>(0);

  const zoom = DEFAULT_WIDTH / viewBox.width;
  const viewBoxString = `${viewBox.x} ${viewBox.y} ${viewBox.width} ${viewBox.height}`;

  // Clamp viewBox position to keep map partially visible
  const clampPosition = useCallback((vb: ViewBox): ViewBox => {
    const clamp = (val: number, min: number, max: number) =>
      Math.max(min, Math.min(max, val));
    return {
      ...vb,
      x: clamp(vb.x, -vb.width * 0.5, DEFAULT_WIDTH - vb.width * 0.5),
      y: clamp(vb.y, -vb.height * 0.5, DEFAULT_HEIGHT - vb.height * 0.5),
    };
  }, []);

  // ── Wheel zoom (non-passive for preventDefault) ──
  useEffect(() => {
    const svg = svgRef.current;
    if (!svg) return;

    const handler = (e: WheelEvent) => {
      e.preventDefault();

      const rect = svg.getBoundingClientRect();
      const vb = viewBoxRef.current;

      // Mouse position as fraction of SVG element
      const fracX = (e.clientX - rect.left) / rect.width;
      const fracY = (e.clientY - rect.top) / rect.height;

      // Mouse position in SVG coordinate space
      const svgMouseX = vb.x + fracX * vb.width;
      const svgMouseY = vb.y + fracY * vb.height;

      // Calculate new zoom
      const currentZoom = DEFAULT_WIDTH / vb.width;
      const zoomDelta = -e.deltaY * WHEEL_ZOOM_FACTOR;
      const newZoom = Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, currentZoom + zoomDelta));

      // New viewBox dimensions
      const newWidth = DEFAULT_WIDTH / newZoom;
      const newHeight = DEFAULT_HEIGHT / newZoom;

      // Keep the SVG point under cursor fixed
      const newVb = clampPosition({
        x: svgMouseX - fracX * newWidth,
        y: svgMouseY - fracY * newHeight,
        width: newWidth,
        height: newHeight,
      });

      setViewBox(newVb);
    };

    svg.addEventListener("wheel", handler, { passive: false });
    return () => svg.removeEventListener("wheel", handler);
  }, [svgRef, clampPosition]);

  // ── Drag pan ──
  const onMouseDown = useCallback(
    (e: React.MouseEvent) => {
      if (e.button !== 0) return;
      // Don't pan when clicking on a node
      const target = e.target as Element;
      if (target.closest("[data-mindmap-node]")) return;

      e.preventDefault();
      setIsPanning(true);
      panStartRef.current = { x: e.clientX, y: e.clientY };
      viewBoxStartRef.current = { ...viewBoxRef.current };
    },
    [],
  );

  const onMouseMove = useCallback(
    (e: React.MouseEvent) => {
      if (!isPanning) return;

      const svg = svgRef.current;
      if (!svg) return;
      const rect = svg.getBoundingClientRect();
      const start = viewBoxStartRef.current;

      const dxPixels = e.clientX - panStartRef.current.x;
      const dyPixels = e.clientY - panStartRef.current.y;
      const dxSvg = -(dxPixels / rect.width) * start.width;
      const dySvg = -(dyPixels / rect.height) * start.height;

      setViewBox(
        clampPosition({
          ...start,
          x: start.x + dxSvg,
          y: start.y + dySvg,
        }),
      );
    },
    [isPanning, svgRef, clampPosition],
  );

  const onMouseUp = useCallback(() => setIsPanning(false), []);
  const onMouseLeave = useCallback(() => setIsPanning(false), []);

  // ── Animated zoom (for buttons) ──
  const animateToViewBox = useCallback(
    (target: ViewBox) => {
      cancelAnimationFrame(animFrameRef.current);
      const start = { ...viewBoxRef.current };
      const startTime = performance.now();

      const animate = (now: number) => {
        const elapsed = now - startTime;
        const t = Math.min(elapsed / SMOOTH_DURATION, 1);
        const ease = t * (2 - t); // ease-out quadratic

        const vb: ViewBox = {
          x: start.x + (target.x - start.x) * ease,
          y: start.y + (target.y - start.y) * ease,
          width: start.width + (target.width - start.width) * ease,
          height: start.height + (target.height - start.height) * ease,
        };
        setViewBox(vb);
        if (t < 1) animFrameRef.current = requestAnimationFrame(animate);
      };

      animFrameRef.current = requestAnimationFrame(animate);
    },
    [],
  );

  const zoomToLevel = useCallback(
    (targetZoom: number) => {
      const vb = viewBoxRef.current;
      const newWidth = DEFAULT_WIDTH / targetZoom;
      const newHeight = DEFAULT_HEIGHT / targetZoom;
      const centerX = vb.x + vb.width / 2;
      const centerY = vb.y + vb.height / 2;

      animateToViewBox(
        clampPosition({
          x: centerX - newWidth / 2,
          y: centerY - newHeight / 2,
          width: newWidth,
          height: newHeight,
        }),
      );
    },
    [animateToViewBox, clampPosition],
  );

  const zoomIn = useCallback(() => {
    const current = DEFAULT_WIDTH / viewBoxRef.current.width;
    zoomToLevel(Math.min(MAX_ZOOM, current + BUTTON_ZOOM_STEP));
  }, [zoomToLevel]);

  const zoomOut = useCallback(() => {
    const current = DEFAULT_WIDTH / viewBoxRef.current.width;
    zoomToLevel(Math.max(MIN_ZOOM, current - BUTTON_ZOOM_STEP));
  }, [zoomToLevel]);

  const resetZoom = useCallback(() => {
    animateToViewBox(INITIAL_VIEWBOX);
  }, [animateToViewBox]);

  // Cleanup animation on unmount
  useEffect(() => {
    return () => cancelAnimationFrame(animFrameRef.current);
  }, []);

  return {
    viewBoxString,
    zoom,
    handlers: {
      onMouseDown,
      onMouseMove,
      onMouseUp,
      onMouseLeave,
    },
    zoomIn,
    zoomOut,
    resetZoom,
    isPanning,
  };
}
